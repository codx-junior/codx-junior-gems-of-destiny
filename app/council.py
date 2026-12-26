"""The council engine: run every model, then hand the opinions to fusion."""

from __future__ import annotations

import asyncio
import secrets
import time
from datetime import datetime, timezone
from typing import Any

from . import providers
from .config import Settings
from .demo import demo_analysis
from .fusion import fuse
from .model_registry import ModelRegistry
from .provider_routes import ProviderKeyStore, ProviderRoute, ProviderRouter
from .routing import route_incident
from .storage import Store


class CouncilError(RuntimeError):
    """No usable expert analysis was produced."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class CouncilEngine:
    def __init__(
        self,
        store: Store,
        settings: Settings,
        provider_router: ProviderRouter | None = None,
        registry: ModelRegistry | None = None,
    ):
        self.store = store
        self.settings = settings
        self.provider_router = provider_router or ProviderRouter(ProviderKeyStore(settings.data_dir))
        self.registry = registry or ModelRegistry(store)

    # ── public API ─────────────────────────────────────────────────────────
    async def analyze(self, incident: dict[str, Any], mode: str = "auto") -> dict[str, Any]:
        models = self.registry.all()
        routing = route_incident(incident, models)
        weights = {item["gem_id"]: item["weight"] for item in routing["weights"]}
        started = time.perf_counter()
        tasks = [
            self._run_expert(gem, incident, weights.get(gem.id, 0.0), mode, index)
            for index, gem in enumerate(models)
        ]
        experts = list(await asyncio.gather(*tasks))
        duration_ms = int((time.perf_counter() - started) * 1000)
        return self._finish(incident, routing, experts, mode, duration_ms=duration_ms)

    def seed_demo_run(
        self,
        incident: dict[str, Any],
        *,
        run_id: str | None = None,
        created_at: str | None = None,
        duration_ms: int = 840,
    ) -> dict[str, Any]:
        """Build a drill-mode run synchronously for the seeded history."""
        models = self.registry.all()
        routing = route_incident(incident, models)
        weights = {item["gem_id"]: item["weight"] for item in routing["weights"]}
        experts: list[dict[str, Any]] = []
        for index, gem in enumerate(models):
            weight = weights.get(gem.id, 0.0)
            analysis = demo_analysis(incident, gem, weight)
            experts.append(self._expert_record(gem, analysis, "demo", index, weight, 320 + index * 45, {"input_tokens": 0, "output_tokens": 0}))
        return self._finish(
            incident,
            routing,
            experts,
            "demo",
            duration_ms=duration_ms,
            run_id=run_id,
            created_at=created_at,
        )

    # ── one expert ─────────────────────────────────────────────────────────
    async def _run_expert(
        self,
        gem,
        incident: dict[str, Any],
        weight: float,
        requested_mode: str,
        index: int,
    ) -> dict[str, Any]:
        started = time.perf_counter()

        # Drill-only requests never touch the network.
        if requested_mode == "demo":
            if self.settings.demo_delay_ms:
                await asyncio.sleep((self.settings.demo_delay_ms + index * 90) / 1000.0)
            analysis = demo_analysis(incident, gem, weight)
            latency_ms = int((time.perf_counter() - started) * 1000)
            return self._expert_record(gem, analysis, "demo", index, weight, latency_ms, {"input_tokens": 0, "output_tokens": 0})

        routes = self.provider_router.routes_for(gem)
        if not routes:
            fallback = self.provider_router.fallback_info()
            if requested_mode == "live":
                return self._error_record(
                    gem,
                    f"No key configured for {gem.provider_label} ({gem.api_key_env}) and no usable fallback "
                    f"({fallback['key_env'] or 'fallback disabled'}); this model cannot run in live-only mode.",
                    index=index,
                    weight=weight,
                )
            analysis = demo_analysis(incident, gem, weight)
            latency_ms = int((time.perf_counter() - started) * 1000)
            return self._expert_record(
                gem,
                analysis,
                "demo",
                index,
                weight,
                latency_ms,
                {"input_tokens": 0, "output_tokens": 0},
                note=f"No official or fallback key configured for this model — drill mode used.",
            )

        system_prompt, user_prompt = providers.build_messages(gem, incident)
        failures: list[str] = []
        for route in routes:
            try:
                response = await providers.call_provider(
                    route.call_gem,
                    route.model,
                    system_prompt,
                    user_prompt,
                    self.settings,
                    route.api_key,
                    route.base_url,
                )
                analysis = providers.parse_analysis(
                    response.get("text", ""),
                    fallback_severity=incident.get("severity", "medium"),
                )
                latency_ms = int((time.perf_counter() - started) * 1000)
                return self._expert_record(
                    gem,
                    analysis,
                    "live",
                    index,
                    weight,
                    latency_ms,
                    response.get("usage") or {"input_tokens": 0, "output_tokens": 0},
                    note=self._route_note(gem, route, failures),
                    route=route,
                )
            except Exception as exc:  # noqa: BLE001 - a failed provider must not sink the council
                failures.append(f"{route.provider_label} {route.model}: {providers.truncate(str(exc), 200, type(exc).__name__)}")

        detail = "; ".join(failures)
        if requested_mode == "live":
            return self._error_record(
                gem,
                providers.truncate(detail, 300, "Live provider call failed."),
                index=index,
                weight=weight,
            )
        # Auto mode degrades gracefully, and labels the opinion as drill mode.
        analysis = demo_analysis(incident, gem, weight)
        analysis = dict(analysis)
        analysis["caveats"] = [
            f"Live calls failed ({providers.truncate(detail, 240)}); this opinion fell back to the drill engine.",
            *analysis.get("caveats", []),
        ][:6]
        latency_ms = int((time.perf_counter() - started) * 1000)
        return self._expert_record(
            gem,
            analysis,
            "demo",
            index,
            weight,
            latency_ms,
            {"input_tokens": 0, "output_tokens": 0},
            note=f"Live calls failed — drill mode used. {providers.truncate(detail, 240)}",
        )

    @staticmethod
    def _route_note(gem, route: ProviderRoute, failures: list[str]) -> str:
        if not route.fallback:
            return ""
        if failures:
            return (
                f"Official {gem.provider_label} route failed — answered via "
                f"{route.provider_label} fallback. {providers.truncate(failures[0], 200)}"
            )
        return (
            f"Official {gem.provider_label} key is not configured — answered via "
            f"{route.provider_label} fallback."
        )

    def _expert_record(
        self,
        gem,
        analysis: dict[str, Any],
        source_mode: str,
        index: int,
        weight: float,
        latency_ms: int,
        usage: dict[str, Any],
        *,
        note: str = "",
        route: ProviderRoute | None = None,
    ) -> dict[str, Any]:
        if route is not None:
            provider = route.provider_label
            model = route.model
            protocol = route.call_gem.protocol
            provider_id = route.provider
            route_name = route.mode
            fallback = route.fallback
        else:
            provider = gem.provider_label
            model = gem.model()
            protocol = gem.protocol
            provider_id = gem.provider
            route_name = "drill"
            fallback = False
        return {
            "gem_id": gem.id,
            "name": gem.name,
            "role": gem.role,
            "provider": provider,
            "provider_id": provider_id,
            "icon_provider": gem.provider,
            "official_provider": gem.provider_label,
            "model": model,
            "protocol": protocol,
            "route": route_name,
            "fallback": fallback,
            "color": gem.color,
            "color_deep": gem.color_deep,
            "weight": round(weight, 4),
            "mode": source_mode,
            "status": "ok",
            "error": None,
            "note": note,
            "latency_ms": latency_ms,
            "usage": {
                "input_tokens": int(usage.get("input_tokens") or 0),
                "output_tokens": int(usage.get("output_tokens") or 0),
            },
            "analysis": analysis,
        }

    def _error_record(self, gem, error: str, *, index: int, weight: float) -> dict[str, Any]:
        return {
            "gem_id": gem.id,
            "name": gem.name,
            "role": gem.role,
            "provider": gem.provider_label,
            "provider_id": gem.provider,
            "icon_provider": gem.provider,
            "official_provider": gem.provider_label,
            "model": gem.model(),
            "protocol": gem.protocol,
            "route": "unavailable",
            "fallback": False,
            "color": gem.color,
            "color_deep": gem.color_deep,
            "weight": round(weight, 4),
            "mode": "live",
            "status": "error",
            "error": error,
            "note": "",
            "latency_ms": 0,
            "usage": {"input_tokens": 0, "output_tokens": 0},
            "analysis": None,
        }

    # ── finish and persist ─────────────────────────────────────────────────
    def _finish(
        self,
        incident: dict[str, Any],
        routing: dict[str, Any],
        experts: list[dict[str, Any]],
        requested_mode: str,
        *,
        duration_ms: int,
        run_id: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        fusion = fuse(incident, routing, experts)
        usable = [e for e in experts if e["status"] == "ok"]
        if fusion is None or not usable:
            errors = "; ".join(f"{e['name']}: {e.get('error')}" for e in experts if e.get("error"))
            raise CouncilError(
                "No model produced a usable analysis. "
                + (providers.truncate(errors, 300) if errors else "Check provider configuration.")
            )

        live_count = sum(1 for e in usable if e["mode"] == "live")
        demo_count = sum(1 for e in usable if e["mode"] == "demo")
        if live_count and demo_count:
            run_mode = "hybrid"
        elif live_count:
            run_mode = "live"
        else:
            run_mode = "demo"

        usage = {
            "input_tokens": sum(e["usage"]["input_tokens"] for e in experts),
            "output_tokens": sum(e["usage"]["output_tokens"] for e in experts),
        }
        snapshot = {
            "id": incident.get("id"),
            "title": incident.get("title", ""),
            "kind": incident.get("kind", "other"),
            "severity": incident.get("severity", "medium"),
            "sensitivity": incident.get("sensitivity", "medium"),
            "asset": incident.get("asset", ""),
            "description": incident.get("description", ""),
            "indicators": list(incident.get("indicators", [])),
            "created_at": incident.get("created_at"),
        }
        run = {
            "id": run_id or f"run_{secrets.token_hex(6)}",
            "incident_id": incident.get("id"),
            "incident": snapshot,
            "created_at": created_at or utc_now(),
            "duration_ms": duration_ms,
            "requested_mode": requested_mode,
            "mode": run_mode,
            "status": "complete",
            "gem_count": len(experts),
            "failed_count": len(experts) - len(usable),
            "routing": routing,
            "experts": experts,
            "fusion": fusion,
            "usage": usage,
        }
        self.store.add_run(run)

        current = self.store.get_incident(incident.get("id", ""))
        if current and current.get("status") == "open":
            self.store.update_incident(incident["id"], {"status": "triaging", "updated_at": utc_now()})
        return run
