"""Gems of Destiny: seven frontier AI models, working as a defensive security
council and as an open-topic coalition."""

from __future__ import annotations

import copy
import secrets
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .coalition import CoalitionEngine, CoalitionError, coalition_run_summary
from .coalition_constants import DOMAINS, INTENTS, PHASES
from .config import PROJECT_ROOT, Settings
from .council import CouncilEngine, CouncilError, utc_now
from .fusion import summary_for_run
from .gems import CAPABILITY_LABELS, GEMS, configured_count
from .routing import KINDS
from .schemas import AnalyzeRequest, DeliberationCreate, IncidentCreate, IncidentUpdate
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
    engine = CouncilEngine(store, settings)
    coalition_engine = CoalitionEngine(store, settings)
    seed_if_empty(store, engine)
    seed_deliberations_if_empty(store, coalition_engine)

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

    # ── meta ───────────────────────────────────────────────────────────────
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "time": utc_now(),
            "version": settings.app_version,
            "gem_count": len(GEMS),
            "configured_gems": configured_count(),
        }

    @app.get("/api/gems")
    def gems() -> dict[str, Any]:
        return {
            "gems": [gem.public() for gem in GEMS],
            "capability_labels": CAPABILITY_LABELS,
            "live_ready": all(gem.configured() for gem in GEMS),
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
        configured = configured_count()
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
                "total_gems": len(GEMS),
            },
            "gems": [gem.public() for gem in GEMS],
            "active_incidents": [_incident_view(item) for item in active[:5]],
            "recent_runs": [summary_for_run(run) for run in runs[:5]],
            "recent_deliberations": [coalition_run_summary(run) for run in coalition_runs[:5]],
            "latest_verdict": runs[0]["fusion"].get("verdict_label") if runs else None,
            "latest_plan": coalition_runs[0]["synthesis"].get("headline") if coalition_runs else None,
            "live_ready": configured == len(GEMS),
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
