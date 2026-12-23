"""Gems of Destiny: seven frontier AI models, working as a defensive security
council and as an open-topic coalition."""

from __future__ import annotations

import copy
import secrets
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .auth import COOKIE_NAME, AuthError, SessionManager, accounts_from_settings
from .coalition import CoalitionEngine, CoalitionError, coalition_run_summary
from .coalition_constants import DOMAINS, INTENTS, PHASES
from .config import PROJECT_ROOT, Settings
from .council import CouncilEngine, CouncilError, utc_now
from .fusion import summary_for_run
from .gems import CAPABILITY_LABELS, GEMS
from .provider_routes import (
    PROVIDERS,
    ProviderKeyError,
    ProviderKeyPayload,
    ProviderKeyStore,
    ProviderRouter,
    live_ready_count,
)
from .routing import KINDS
from .schemas import AnalyzeRequest, DeliberationCreate, IncidentCreate, IncidentUpdate, LoginRequest
from .seed import DELIBERATION_SAMPLES, SAMPLES, seed_deliberations_if_empty, seed_if_empty
from .storage import Store

WEB_DIR = PROJECT_ROOT / "web"
SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def _incident_view(incident: dict[str, Any]) -> dict[str, Any]:
    view = copy.deepcopy(incident)
    view["kind_label"] = KINDS.get(view.get("kind", "other"), KINDS["other"])["label"]
    return view


def _deliberation_view(topic: dict[str, Any]) -> dict[str, Any]:
    view = copy.deepcopy(topic)
    view["domain_label"] = DOMAINS.get(view.get("domain", "other"), DOMAINS["other"])["label"]
    view["intent_label"] = INTENTS.get(view.get("intent", "decide"), INTENTS["decide"])["label"]
    return view


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = Store(settings.data_dir)
    provider_keys = ProviderKeyStore(settings.data_dir)
    provider_router = ProviderRouter(provider_keys)
    engine = CouncilEngine(store, settings, provider_router)
    coalition_engine = CoalitionEngine(store, settings, provider_router)
    seed_if_empty(store, engine)
    seed_deliberations_if_empty(store, coalition_engine)

    try:
        accounts = accounts_from_settings(settings)
    except AuthError as exc:  # pragma: no cover - configuration error at boot
        raise RuntimeError(str(exc)) from exc
    auth = SessionManager(settings.auth_secret, accounts, settings.session_ttl_s)

    app = FastAPI(
        title="Gems of Destiny",
        version=settings.app_version,
        description="A council of seven AI models: defensive incident verdicts and open-topic coalition plans.",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.store = store
    app.state.engine = engine
    app.state.coalition_engine = coalition_engine
    app.state.provider_keys = provider_keys
    app.state.provider_router = provider_router
    app.state.auth = auth

    public_paths = {
        "/login",
        "/login.js",
        "/styles.css",
        "/favicon.svg",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/health",
    }

    def _cookie_secure(request: Request) -> bool:
        if settings.cookie_secure in {"1", "true", "yes", "always"}:
            return True
        if settings.cookie_secure in {"0", "false", "no", "never"}:
            return False
        forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return request.url.scheme == "https" or forwarded == "https"

    async def _session_from_request(request: Request) -> dict[str, Any] | None:
        if settings.auth_disabled:
            return {"username": "local", "role": "admin", "expires_at": None, "disabled": True}
        return auth.verify(request.cookies.get(COOKIE_NAME))

    @app.middleware("http")
    async def auth_gate(request: Request, call_next):
        path = request.url.path
        if path in public_paths:
            return await call_next(request)
        session = await _session_from_request(request)
        if session is None:
            if path.startswith("/api/"):
                return JSONResponse(status_code=401, content={"detail": "Authentication required."})
            next_url = path + (f"?{request.url.query}" if request.url.query else "")
            return RedirectResponse(url=f"login?next={quote(next_url, safe='')}", status_code=303)
        request.state.session = session
        if (path == "/admin" or path == "/admin.js" or path.startswith("/api/admin")) and session["role"] != "admin":
            if path.startswith("/api/"):
                return JSONResponse(status_code=403, content={"detail": "Admin access required."})
            return JSONResponse(status_code=403, content={"detail": "Admin access required."})
        return await call_next(request)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'",
        )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # ── authentication ─────────────────────────────────────────────────────
    @app.post("/api/auth/login")
    def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
        client = request.client.host if request.client else "unknown"
        retry_after = auth.retry_after(client, payload.username)
        if retry_after:
            raise HTTPException(
                status_code=429,
                detail="Too many failed sign-in attempts. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        try:
            account = auth.authenticate(payload.username, payload.password, client=client)
        except AuthError as exc:
            if "Too many" in str(exc):
                retry = auth.retry_after(client, payload.username) or 1
                raise HTTPException(
                    status_code=429, detail=str(exc), headers={"Retry-After": str(retry)}
                ) from exc
            raise HTTPException(status_code=401, detail="Invalid username or password.") from exc
        token = auth.issue(account)
        response.set_cookie(
            COOKIE_NAME,
            token,
            max_age=settings.session_ttl_s,
            httponly=True,
            samesite="lax",
            secure=_cookie_secure(request),
            path="/",
        )
        session = auth.verify(token) or {}
        return {"user": account.public(), "expires_at": session.get("expires_at")}

    @app.post("/api/auth/logout")
    def logout(response: Response) -> dict[str, Any]:
        response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(request: Request) -> dict[str, Any]:
        session = getattr(request.state, "session", None)
        if not session:
            raise HTTPException(status_code=401, detail="Authentication required.")
        return {
            "user": {"username": session["username"], "role": session["role"]},
            "expires_at": session.get("expires_at"),
            "auth_disabled": settings.auth_disabled,
        }

    @app.get("/api/admin/accounts")
    def admin_accounts(request: Request) -> dict[str, Any]:
        session = getattr(request.state, "session", None)
        if not session or session.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin access required.")
        return {
            "accounts": [account.public() for account in auth.accounts],
            "session": {"username": session["username"], "role": session["role"]},
            "session_ttl_hours": round(settings.session_ttl_s / 3600, 1),
            "auth_disabled": settings.auth_disabled,
        }

    def _require_admin(request: Request) -> None:
        session = getattr(request.state, "session", None)
        if not session or session.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin access required.")

    @app.get("/api/admin/providers")
    def admin_providers(request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            return provider_router.providers_status()
        except ProviderKeyError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.put("/api/admin/providers/{provider_id}")
    def save_provider_key(
        provider_id: str,
        payload: ProviderKeyPayload,
        request: Request,
    ) -> dict[str, Any]:
        _require_admin(request)
        if provider_id not in PROVIDERS:
            raise HTTPException(status_code=404, detail="Provider not found")
        if ProviderKeyStore.environment_key(provider_id):
            raise HTTPException(
                status_code=409,
                detail="An environment variable already supplies this provider key and takes precedence.",
            )
        try:
            provider_keys.set_key(provider_id, payload.key)
            return {**provider_router.providers_status(), "saved": provider_id}
        except ProviderKeyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/admin/providers/{provider_id}")
    def clear_provider_key(provider_id: str, request: Request) -> dict[str, Any]:
        _require_admin(request)
        if provider_id not in PROVIDERS:
            raise HTTPException(status_code=404, detail="Provider not found")
        try:
            removed = provider_keys.clear_key(provider_id)
            return {**provider_router.providers_status(), "removed": removed}
        except ProviderKeyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ── login / admin pages ────────────────────────────────────────────────
    login_page = WEB_DIR / "login.html"
    admin_page = WEB_DIR / "admin.html"

    @app.get("/login", include_in_schema=False)
    def login_page_route():
        if login_page.exists():
            return FileResponse(login_page)
        return JSONResponse(status_code=404, content={"detail": "Login page not found."})

    @app.get("/admin", include_in_schema=False)
    def admin_page_route():
        if admin_page.exists():
            return FileResponse(admin_page)
        return JSONResponse(status_code=404, content={"detail": "Admin page not found."})

    # ── meta ───────────────────────────────────────────────────────────────
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        official = sum(1 for gem in GEMS if provider_router.public_gem(gem)["official_configured"])
        return {
            "status": "ok",
            "time": utc_now(),
            "version": settings.app_version,
            "gem_count": len(GEMS),
            "configured_gems": live_ready_count(provider_router),
            "official_gems": official,
            "fallback_ready": bool(provider_router.fallback_info()["configured"]),
        }

    @app.get("/api/gems")
    def gems() -> dict[str, Any]:
        return {
            "gems": [provider_router.public_gem(gem) for gem in GEMS],
            "capability_labels": CAPABILITY_LABELS,
            "live_ready": all(provider_router.public_gem(gem)["live_ready"] for gem in GEMS),
            "fallback": provider_router.fallback_info(),
        }

    @app.get("/api/samples")
    def samples() -> dict[str, Any]:
        return {"samples": SAMPLES}

    @app.get("/api/coalition-meta")
    def coalition_meta() -> dict[str, Any]:
        return {
            "domains": [{"id": key, **value} for key, value in DOMAINS.items()],
            "intents": [{"id": key, **value} for key, value in INTENTS.items()],
            "phases": PHASES,
            "samples": DELIBERATION_SAMPLES,
        }

    @app.get("/api/overview")
    def overview() -> dict[str, Any]:
        incidents = store.list_incidents()
        runs = store.list_runs()
        topics = store.list_deliberations()
        coalition_runs = store.list_coalition_runs()
        active = [item for item in incidents if item.get("status") in {"open", "triaging"}]
        active.sort(key=lambda item: (SEVERITY_RANK.get(item.get("severity", "medium"), 2), item.get("created_at", "")), reverse=True)
        consensus_values = [
            float(run["fusion"]["consensus"])
            for run in runs
            if (run.get("fusion") or {}).get("consensus") is not None
        ]
        avg_consensus = round(sum(consensus_values) / len(consensus_values), 3) if consensus_values else None
        gem_views = [provider_router.public_gem(gem) for gem in GEMS]
        configured = live_ready_count(provider_router)
        official = sum(1 for view in gem_views if view["official_configured"])
        return {
            "stats": {
                "active_incidents": len(active),
                "critical_incidents": sum(1 for item in active if item.get("severity") == "critical"),
                "total_incidents": len(incidents),
                "council_runs": len(runs),
                "avg_consensus": avg_consensus,
                "deliberation_topics": len(topics),
                "open_deliberations": sum(1 for item in topics if item.get("status") == "open"),
                "coalition_runs": len(coalition_runs),
                "live_gems": configured,
                "official_gems": official,
                "total_gems": len(GEMS),
            },
            "gems": gem_views,
            "active_incidents": [_incident_view(item) for item in active[:5]],
            "recent_runs": [summary_for_run(run) for run in runs[:5]],
            "recent_deliberations": [coalition_run_summary(run) for run in coalition_runs[:5]],
            "latest_verdict": runs[0]["fusion"].get("verdict_label") if runs else None,
            "latest_plan": coalition_runs[0]["synthesis"].get("headline") if coalition_runs else None,
            "live_ready": configured == len(GEMS),
            "official_ready": official == len(GEMS),
            "fallback": provider_router.fallback_info(),
        }

    # ── incidents ──────────────────────────────────────────────────────────
    @app.get("/api/incidents")
    def list_incidents() -> dict[str, Any]:
        return {"incidents": [_incident_view(item) for item in store.list_incidents()]}

    @app.post("/api/incidents", status_code=201)
    def create_incident(payload: IncidentCreate) -> dict[str, Any]:
        now = utc_now()
        record = {
            "id": f"inc_{secrets.token_hex(6)}",
            **payload.model_dump(),
            "status": "open",
            "created_at": now,
            "updated_at": now,
        }
        saved = store.add_incident(record)
        return {"incident": _incident_view(saved)}

    @app.get("/api/incidents/{incident_id}")
    def get_incident(incident_id: str) -> dict[str, Any]:
        incident = store.get_incident(incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        runs = store.runs_for_incident(incident_id)
        return {
            "incident": _incident_view(incident),
            "latest_run": summary_for_run(runs[0]) if runs else None,
            "run_count": len(runs),
        }

    @app.patch("/api/incidents/{incident_id}")
    def update_incident(incident_id: str, payload: IncidentUpdate) -> dict[str, Any]:
        updated = store.update_incident(incident_id, {"status": payload.status, "updated_at": utc_now()})
        if not updated:
            raise HTTPException(status_code=404, detail="Incident not found")
        return {"incident": _incident_view(updated)}

    @app.post("/api/incidents/{incident_id}/analyze")
    async def analyze_incident(incident_id: str, payload: AnalyzeRequest | None = None) -> dict[str, Any]:
        incident = store.get_incident(incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        request = payload or AnalyzeRequest()
        try:
            return {"run": await engine.analyze(incident, mode=request.mode)}
        except CouncilError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    # ── council runs ───────────────────────────────────────────────────────
    @app.get("/api/runs")
    def list_runs(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        return {"runs": [summary_for_run(run) for run in store.list_runs()[:limit]]}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        run = store.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Council run not found")
        return {"run": run}

    # ── open-council topics and coalition runs ─────────────────────────────
    @app.get("/api/deliberations")
    def list_deliberations() -> dict[str, Any]:
        topics = []
        for topic in store.list_deliberations():
            runs = store.coalition_runs_for_deliberation(topic["id"])
            topics.append(
                {
                    **_deliberation_view(topic),
                    "latest_run": coalition_run_summary(runs[0]) if runs else None,
                    "run_count": len(runs),
                }
            )
        return {"deliberations": topics}

    @app.post("/api/deliberations", status_code=201)
    def create_deliberation(payload: DeliberationCreate) -> dict[str, Any]:
        now = utc_now()
        record = {
            "id": f"topic_{secrets.token_hex(6)}",
            **payload.model_dump(),
            "status": "open",
            "created_at": now,
            "updated_at": now,
        }
        saved = store.add_deliberation(record)
        return {"deliberation": _deliberation_view(saved)}

    @app.get("/api/deliberations/{deliberation_id}")
    def get_deliberation(deliberation_id: str) -> dict[str, Any]:
        topic = store.get_deliberation(deliberation_id)
        if not topic:
            raise HTTPException(status_code=404, detail="Open topic not found")
        runs = store.coalition_runs_for_deliberation(deliberation_id)
        return {
            "deliberation": _deliberation_view(topic),
            "latest_run": coalition_run_summary(runs[0]) if runs else None,
            "run_count": len(runs),
        }

    @app.post("/api/deliberations/{deliberation_id}/convene")
    async def convene_open_council(deliberation_id: str, payload: AnalyzeRequest | None = None) -> dict[str, Any]:
        topic = store.get_deliberation(deliberation_id)
        if not topic:
            raise HTTPException(status_code=404, detail="Open topic not found")
        request = payload or AnalyzeRequest()
        try:
            return {"run": await coalition_engine.convene(_deliberation_view(topic), mode=request.mode)}
        except CoalitionError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.get("/api/coalition-runs")
    def list_coalition_runs(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        return {"runs": [coalition_run_summary(run) for run in store.list_coalition_runs()[:limit]]}

    @app.get("/api/coalition-runs/{run_id}")
    def get_coalition_run(run_id: str) -> dict[str, Any]:
        run = store.get_coalition_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Coalition run not found")
        return {"run": run}

    # ── static SPA ─────────────────────────────────────────────────────────
    if WEB_DIR.exists():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    @app.exception_handler(500)
    async def internal_error(_request, _exc):  # pragma: no cover - defensive
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


app = create_app()
