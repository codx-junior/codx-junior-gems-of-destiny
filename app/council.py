"""The council engine: run every gem, then hand the opinions to fusion."""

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
from .gems import GEMS
from .routing import route_incident
from .storage import Store


class CouncilError(RuntimeError):
    """No usable expert analysis was produced."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class CouncilEngine:
    def __init__(self, store: Store, settings: Settings):
        self.store = store
        self.settings = settings

    # ── public API ─────────────────────────────────────────────────────────
    async def analyze(self, incident: dict[str, Any], mode: str = "auto") -> dict[str, Any]:
        routing = route_incident(incident)
        weights = {item["gem_id"]: item["weight"] for item in routing["weights"]}
        started = time.perf_counter()
        tasks = [
            self._run_expert(gem, incident, weights.get(gem.id, 0.0), mode, index)
            for index, gem in enumerate(GEMS)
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
        routing = route_incident(incident)
        weights = {item["gem_id"]: item["weight"] for item in routing["weights"]}
        experts: list[dict[str, Any]] = []
        for index, gem in enumerate(GEMS):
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
        model = gem.model()
        api_key = gem.api_key()
        base_url = gem.base()

        # Drill-only requests never touch the network.
        if requested_mode == "demo":
            if self.settings.demo_delay_ms:
                await asyncio.sleep((self.settings.demo_delay_ms + index * 90) / 1000.0)
            analysis = demo_analysis(incident, gem, weight)
            latency_ms = int((time.perf_counter() - started) * 1000)
            return self._expert_record(gem, analysis, "demo", index, weight, latency_ms, {"input_tokens": 0, "output_tokens": 0})

        if not api_key:
            if requested_mode == "live":
                return self._error_record(
                    gem,
                    f"No API key configured ({gem.api_key_env}); this gem cannot run in live-only mode.",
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
                note=f"No {gem.api_key_env} configured — drill mode used.",
            )

        system_prompt, user_prompt = providers.build_messages(gem, incident)
        try:
            response = await providers.call_provider(
                gem,
                model,
                system_prompt,
                user_prompt,
                self.settings,
                api_key,
                base_url,
            )
            analysis = providers.parse_analysis(response.get("text", ""), fallback_severity=incident.get("severity", "medium"))
            latency_ms = int((time.perf_counter() - started) * 1000)
            return self._expert_record(
                gem,
                analysis,
                "live",
                index,
                weight,
                latency_ms,
                response.get("usage") or {"input_tokens": 0, "output_tokens": 0},
            )
        except Exception as exc:  # noqa: BLE001 - a failed provider must not sink the council
            detail = providers.truncate(str(exc), 240, type(exc).__name__)
            if requested_mode == "live":
                return self._error_record(gem, detail, index=index, weight=weight)
            # Auto mode degrades gracefully, and labels the opinion as drill mode.
            analysis = demo_analysis(incident, gem, weight)
            analysis = dict(analysis)
            analysis["caveats"] = [
                f"Live call failed ({detail}); this opinion fell back to the drill engine.",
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
                note=f"Live call failed — drill mode used. {detail}",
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
    ) -> dict[str, Any]:
        return {
            "gem_id": gem.id,
            "name": gem.name,
            "role": gem.role,
            "provider": gem.provider_label,
            "model": gem.model(),
            "protocol": gem.protocol,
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
            "model": gem.model(),
            "protocol": gem.protocol,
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
                "No gem produced a usable analysis. "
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
            "gem_count": len(GEMS),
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

