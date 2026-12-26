"""Infinity: dynamic AI model experts working as a defensive security council,
an open-topic coalition, and a tester."""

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
from .model_registry import ModelRegistry, ModelRegistryError, public_model_definition
from .migrations import migrate_legacy_records
from .provider_registry import (
    PROVIDER_ICON_OPTIONS,
    ProviderRegistry,
    ProviderRegistryError,
)
from .provider_routes import (
    ProviderKeyError,
    ProviderKeyPayload,
    ProviderKeyStore,
    ProviderRouter,
    live_ready_count,
)
from .routing import KINDS
from .schemas import (
    AnalyzeRequest,
    DeliberationCreate,
    IncidentCreate,
    IncidentUpdate,
    LoginRequest,
    ModelCreate,
    ModelUpdate,
    ProviderCreate,
    ProviderUpdate,
    TesterTargetCreate,
)
from .seed import DELIBERATION_SAMPLES, SAMPLES, seed_deliberations_if_empty, seed_if_empty
from .storage import Store
from .tester import (
    TESTER_KINDS,
    TESTER_SAMPLES,
    TESTER_SCOPES,
    TesterEngine,
    TesterError,
    review_run_summary,
)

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
    migrate_legacy_records(store)
    provider_registry = ProviderRegistry(store)
    registry = ModelRegistry(store, provider_registry)
    provider_keys = ProviderKeyStore(settings.data_dir, provider_registry)
    provider_router = ProviderRouter(provider_keys, provider_registry, registry)
    engine = CouncilEngine(store, settings, provider_router, registry)
    coalition_engine = CoalitionEngine(store, settings, provider_router, registry)
    tester_engine = TesterEngine(store, settings, provider_router, registry)
    seed_if_empty(store, engine)
    seed_deliberations_if_empty(store, coalition_engine)

    try:
        accounts = accounts_from_settings(settings)
    except AuthError as exc:  # pragma: no cover - configuration error at boot
        raise RuntimeError(str(exc)) from exc
    auth = SessionManager(settings.auth_secret, accounts, settings.session_ttl_s)

    app = FastAPI(
        title="Infinity",
        version=settings.app_version,
        description="A dynamic mixture of AI model experts: defensive incident verdicts, open-topic plans, and tester reviews.",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.store = store
    app.state.provider_registry = provider_registry
    app.state.registry = registry
    app.state.engine = engine
    app.state.coalition_engine = coalition_engine
    app.state.tester_engine = tester_engine
    app.state.provider_keys = provider_keys
    app.state.provider_router = provider_router
    app.state.auth = auth

    public_paths = {
        "/login",
        "/login.js",
        "/theme.js",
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
        if path in public_paths or path.startswith("/fonts/"):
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
            return _admin_providers_payload()
        except ProviderKeyError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.put("/api/admin/providers/{provider_id}")
    def save_provider_key(
        provider_id: str,
        payload: ProviderKeyPayload,
        request: Request,
    ) -> dict[str, Any]:
        _require_admin(request)
        if not provider_registry.get(provider_id):
            raise HTTPException(status_code=404, detail="Provider not found")
        if provider_keys.environment_key(provider_id):
            raise HTTPException(
                status_code=409,
                detail="An environment variable already supplies this provider key and takes precedence.",
            )
        try:
            provider_keys.set_key(provider_id, payload.key)
            return {**provider_router.providers_status(models=registry.all()), "saved": provider_id}
        except ProviderKeyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/admin/providers/{provider_id}")
    def clear_provider_key(provider_id: str, request: Request) -> dict[str, Any]:
        _require_admin(request)
        if not provider_registry.get(provider_id):
            raise HTTPException(status_code=404, detail="Provider not found")
        try:
            removed = provider_keys.clear_key(provider_id)
            return {**provider_router.providers_status(models=registry.all()), "removed": removed}
        except ProviderKeyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    def _admin_providers_payload() -> dict[str, Any]:
        return {
            **provider_router.providers_status(models=registry.all()),
            "protocols": ["openai", "anthropic", "gemini"],
            "icons": list(PROVIDER_ICON_OPTIONS),
        }

    @app.post("/api/admin/providers", status_code=201)
    def create_provider(payload: ProviderCreate, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            provider = provider_registry.add(payload)
        except ProviderRegistryError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {**_admin_providers_payload(), "created": provider["id"]}

    @app.put("/api/admin/providers/{provider_id}/config")
    def update_provider(provider_id: str, payload: ProviderUpdate, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            provider = provider_registry.update(provider_id, payload)
        except ProviderRegistryError as exc:
            status = 404 if "not found" in str(exc).lower() else 400
            raise HTTPException(status_code=status, detail=str(exc)) from exc
        return {**_admin_providers_payload(), "updated": provider["id"]}

    @app.delete("/api/admin/providers/{provider_id}/config")
    def delete_provider(provider_id: str, request: Request) -> dict[str, Any]:
        _require_admin(request)
        if provider_registry.is_builtin(provider_id):
            raise HTTPException(status_code=400, detail="Built-in providers cannot be removed.")
        used_by = [gem.id for gem in registry.all() if gem.provider == provider_id]
        if used_by:
            raise HTTPException(
                status_code=409,
                detail=f"Provider is used by models: {', '.join(used_by)}. Remove or move them first.",
            )
        try:
            removed = provider_registry.delete(provider_id)
        except ProviderRegistryError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not removed:
            raise HTTPException(status_code=404, detail="Provider not found")
        with provider_keys._lock:  # remove any saved secret for the removed provider
            keys = provider_keys._read()
            if keys.pop(provider_id, None) is not None:
                provider_keys._write(keys)
        return {**_admin_providers_payload(), "removed": provider_id}

    # ── administrator-managed council models ───────────────────────────────
    def _admin_models_payload() -> dict[str, Any]:
        models = registry.all()
        return {
            "models": [
                {
                    **public_model_definition(gem),
                    "provider_icon": provider_router.public_gem(gem).get("provider_icon", gem.provider),
                    "live_ready": provider_router.public_gem(gem)["live_ready"],
                    "official_configured": provider_router.public_gem(gem)["official_configured"],
                }
                for gem in models
            ],
            "providers": [
                {"id": meta["id"], "label": meta["label"]} for meta in provider_registry.all()
            ],
            "builtin_count": sum(1 for gem in models if gem.builtin),
            "custom_count": sum(1 for gem in models if not gem.builtin),
        }

    @app.get("/api/admin/models")
    def admin_models(request: Request) -> dict[str, Any]:
        _require_admin(request)
        return _admin_models_payload()

    @app.post("/api/admin/models", status_code=201)
    def create_model(payload: ModelCreate, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            gem = registry.add(payload)
        except ModelRegistryError as exc:
            status = 422 if "unknown provider" in str(exc).lower() else 409
            raise HTTPException(status_code=status, detail=str(exc)) from exc
        return {**_admin_models_payload(), "created": gem.id}

    @app.put("/api/admin/models/{model_id}")
    def update_model(model_id: str, payload: ModelUpdate, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            gem = registry.update(model_id, payload)
        except ModelRegistryError as exc:
            message = str(exc).lower()
            status = 404 if "not found" in message else 422 if "unknown provider" in message else 400
            raise HTTPException(status_code=status, detail=str(exc)) from exc
        return {**_admin_models_payload(), "updated": gem.id}

    @app.delete("/api/admin/models/{model_id}")
    def delete_model(model_id: str, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            removed = registry.delete(model_id)
        except ModelRegistryError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not removed:
            raise HTTPException(status_code=404, detail="Model not found")
        return {**_admin_models_payload(), "removed": model_id}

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
        models = registry.all()
        official = sum(1 for gem in models if provider_router.public_gem(gem)["official_configured"])
        return {
            "status": "ok",
            "time": utc_now(),
            "version": settings.app_version,
            "gem_count": len(models),
            "model_count": len(models),
            "configured_models": live_ready_count(provider_router, models=models),
            "configured_gems": live_ready_count(provider_router, models=models),
            "official_models": official,
            "official_gems": official,
            "fallback_ready": bool(provider_router.fallback_info()["configured"]),
        }

    @app.get("/api/models")
    def models() -> dict[str, Any]:
        roster = registry.all()
        public = [provider_router.public_gem(gem) for gem in roster]
        return {
            "models": public,
            "gems": public,
            "capability_labels": CAPABILITY_LABELS,
            "live_ready": all(item["live_ready"] for item in public),
            "fallback": provider_router.fallback_info(),
        }

    @app.get("/api/gems")
    def gems() -> dict[str, Any]:
        return models()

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
        tester_runs = store.list_tester_runs()
        active = [item for item in incidents if item.get("status") in {"open", "triaging"}]
        active.sort(key=lambda item: (SEVERITY_RANK.get(item.get("severity", "medium"), 2), item.get("created_at", "")), reverse=True)
        consensus_values = [
            float(run["fusion"]["consensus"])
            for run in runs
            if (run.get("fusion") or {}).get("consensus") is not None
        ]
        avg_consensus = round(sum(consensus_values) / len(consensus_values), 3) if consensus_values else None
        models = registry.all()
        gem_views = [provider_router.public_gem(gem) for gem in models]
        configured = live_ready_count(provider_router, models=models)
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
                "tester_runs": len(tester_runs),
                "live_models": configured,
                "live_gems": configured,
                "official_models": official,
                "official_gems": official,
                "total_models": len(models),
                "total_gems": len(models),
            },
            "models": gem_views,
            "gems": gem_views,
            "active_incidents": [_incident_view(item) for item in active[:5]],
            "recent_runs": [summary_for_run(run) for run in runs[:5]],
            "recent_deliberations": [coalition_run_summary(run) for run in coalition_runs[:5]],
            "latest_verdict": runs[0]["fusion"].get("verdict_label") if runs else None,
            "latest_plan": coalition_runs[0]["synthesis"].get("headline") if coalition_runs else None,
            "live_ready": configured == len(models),
            "official_ready": official == len(models),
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

    # ── tester: repos, websites, and apps reviewed by the council ──────────
    @app.get("/api/tester/meta")
    def tester_meta() -> dict[str, Any]:
        return {
            "kinds": [{"id": key, **value} for key, value in TESTER_KINDS.items()],
            "scopes": [{"id": key, **value} for key, value in TESTER_SCOPES.items()],
            "samples": TESTER_SAMPLES,
        }

    @app.get("/api/tester/targets")
    def list_tester_targets() -> dict[str, Any]:
        targets = []
        for target in store.list_tester_targets():
            runs = store.tester_runs_for_target(target["id"])
            targets.append(
                {
                    **target,
                    "latest_run": review_run_summary(runs[0]) if runs else None,
                    "run_count": len(runs),
                }
            )
        return {"targets": targets}

    @app.post("/api/tester/targets", status_code=201)
    def create_tester_target(payload: TesterTargetCreate) -> dict[str, Any]:
        now = utc_now()
        record = {
            "id": f"target_{secrets.token_hex(6)}",
            **payload.model_dump(),
            "status": "open",
            "created_at": now,
            "updated_at": now,
        }
        saved = store.add_tester_target(record)
        return {"target": saved}

    @app.get("/api/tester/targets/{target_id}")
    def get_tester_target(target_id: str) -> dict[str, Any]:
        target = store.get_tester_target(target_id)
        if not target:
            raise HTTPException(status_code=404, detail="Tester target not found")
        runs = store.tester_runs_for_target(target_id)
        return {
            "target": target,
            "latest_run": review_run_summary(runs[0]) if runs else None,
            "run_count": len(runs),
        }

    @app.post("/api/tester/targets/{target_id}/review")
    async def review_tester_target(target_id: str, payload: AnalyzeRequest | None = None) -> dict[str, Any]:
        target = store.get_tester_target(target_id)
        if not target:
            raise HTTPException(status_code=404, detail="Tester target not found")
        request = payload or AnalyzeRequest()
        try:
            run = await tester_engine.review(target, mode=request.mode)
        except TesterError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        store.update_tester_target(target_id, {"status": "reviewed", "updated_at": utc_now()})
        return {"run": run}

    @app.get("/api/tester/runs")
    def list_tester_runs(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        return {"runs": [review_run_summary(run) for run in store.list_tester_runs()[:limit]]}

    @app.get("/api/tester/runs/{run_id}")
    def get_tester_run(run_id: str) -> dict[str, Any]:
        run = store.get_tester_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Tester run not found")
        return {"run": run}

    # ── static SPA ─────────────────────────────────────────────────────────
    if WEB_DIR.exists():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    @app.exception_handler(500)
    async def internal_error(_request, _exc):  # pragma: no cover - defensive
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


app = create_app()
