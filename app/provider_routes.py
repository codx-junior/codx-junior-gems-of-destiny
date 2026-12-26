"""Provider credentials and live-route selection.

Every model first tries its official provider API with that provider's own key.
If the official key is missing (or, during an auto run, the official call
fails), the model can use a configurable fallback provider. The default fallback
is Groq; ``GEMS_FALLBACK_PROVIDER=xai`` switches it to xAI Grok, and ``none``
disables fallback entirely.

Providers are dynamic: the built-ins come from ``provider_catalog.py`` and an
administrator can add more through the admin API/UI. Provider keys can come from
the environment or from an admin-managed secrets file. Environment keys always
win. Raw keys are never returned by the API.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from pydantic import BaseModel, Field, field_validator

from .gems import GEMS, GEMS_BY_ID, Gem
from .provider_catalog import FALLBACK_TARGETS, PROVIDER_ORDER, PROVIDERS
from .provider_registry import ProviderRegistry


class ProviderKeyError(RuntimeError):
    """Invalid saved-key data or key operation."""


def normalize_provider_key(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("API key must be text.")
    key = value.strip()
    if len(key) < 8:
        raise ValueError("API key must be at least 8 characters.")
    if len(key) > 500:
        raise ValueError("API key must be 500 characters or fewer.")
    if any(character.isspace() or ord(character) < 32 for character in key):
        raise ValueError("API key must not contain whitespace or control characters.")
    return key


class ProviderKeyPayload(BaseModel):
    key: str = Field(min_length=8, max_length=500)

    @field_validator("key")
    @classmethod
    def valid_key(cls, value: str) -> str:
        return normalize_provider_key(value)


class ProviderKeyStore:
    """Admin-managed provider keys, stored separately from incident data."""

    FILENAME = "provider_keys.json"

    def __init__(self, data_dir: Path | str, providers: ProviderRegistry | None = None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / self.FILENAME
        self.providers = providers or ProviderRegistry()
        self._lock = threading.RLock()

    # ── file I/O ───────────────────────────────────────────────────────────
    def _read(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProviderKeyError("Could not read the saved provider keys.") from exc
        raw = payload.get("provider_keys", {}) if isinstance(payload, dict) else {}
        if not isinstance(raw, dict):
            raise ProviderKeyError("The saved provider key file is not valid.")
        return {
            str(provider): str(value)
            for provider, value in raw.items()
            if isinstance(value, str) and value
        }

    def _write(self, keys: Mapping[str, str]) -> None:
        payload = {"version": 1, "provider_keys": dict(keys)}
        fd, temp_name = tempfile.mkstemp(prefix=".provider_keys.", suffix=".tmp", dir=str(self.data_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp_name, 0o600)
            os.replace(temp_name, self.path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    # ── key operations ─────────────────────────────────────────────────────
    def environment_key(self, provider: str, env: Mapping[str, str] | None = None) -> str:
        env = os.environ if env is None else env
        meta = self.providers.get(provider)
        return (env.get(meta["key_env"]) or "").strip() if meta else ""

    def stored_key(self, provider: str) -> str:
        with self._lock:
            return self._read().get(provider, "")

    def resolve(self, provider: str, env: Mapping[str, str] | None = None) -> tuple[str, str]:
        """Return ``(key, source)`` with environment keys taking precedence."""
        env_key = self.environment_key(provider, env)
        if env_key:
            return env_key, "environment"
        stored = self.stored_key(provider)
        if stored:
            return stored, "stored"
        return "", "none"

    def set_key(self, provider: str, key: str) -> None:
        if not self.providers.get(provider):
            raise ProviderKeyError("Unknown provider.")
        normalized = normalize_provider_key(key)
        with self._lock:
            keys = self._read()
            keys[provider] = normalized
            self._write(keys)

    def clear_key(self, provider: str) -> bool:
        if not self.providers.get(provider):
            raise ProviderKeyError("Unknown provider.")
        with self._lock:
            keys = self._read()
            removed = keys.pop(provider, None) is not None
            if removed:
                self._write(keys)
            return removed


def active_fallback_provider(
    env: Mapping[str, str] | None = None,
    available: list[str] | tuple[str, ...] | None = None,
) -> str | None:
    """Return the configured fallback provider id, or ``None`` if disabled."""
    env = os.environ if env is None else env
    raw = str(env.get("GEMS_FALLBACK_PROVIDER", "groq")).strip().lower()
    if raw in {"", "none", "off", "disabled", "false", "0"}:
        return None
    candidate = "xai" if raw in {"grok", "grok-4"} else raw
    ids = list(available) if available is not None else None
    if ids is not None:
        if candidate in ids:
            return candidate
        # A typo in an operational toggle should not silently remove the
        # fallback when the default provider is still available.
        return "groq" if "groq" in ids else None
    if candidate in PROVIDERS:
        return candidate
    return "groq"


def _provider_env_slug(provider: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", provider).strip("_").upper()


def fallback_model(
    provider: str,
    env: Mapping[str, str] | None = None,
    models: list[Gem] | tuple[Gem, ...] | None = None,
) -> str:
    env = os.environ if env is None else env
    if provider in FALLBACK_TARGETS:
        target = FALLBACK_TARGETS[provider]
        carrier = GEMS_BY_ID[target["carrier_gem"]]
        override = (env.get(target["model_env"]) or "").strip()
        if override:
            return override
        # If the operator has already pointed the carrier model at another
        # model, use that model for fallback calls too.
        return carrier.model(env)
    override = (env.get(f"GEMS_PROVIDER_{_provider_env_slug(provider)}_FALLBACK_MODEL") or "").strip()
    if override:
        return override
    for model in models or []:
        if model.provider == provider:
            return model.model(env)
    return ""


@dataclass(frozen=True)
class ProviderRoute:
    mode: str  # "official" | "fallback"
    provider: str
    provider_label: str
    model: str
    api_key: str
    base_url: str
    call_gem: Gem
    fallback: bool
    key_source: str


class ProviderRouter:
    def __init__(
        self,
        keys: ProviderKeyStore,
        providers: ProviderRegistry | None = None,
        models: Any | None = None,
    ):
        self.keys = keys
        self.providers = providers or keys.providers
        self.models = models  # ModelRegistry-like object with an all() method

    def _models(self) -> list[Gem]:
        if self.models is None:
            return list(GEMS)
        try:
            return list(self.models.all())
        except Exception:  # noqa: BLE001 - a missing model list must not break routing
            return list(GEMS)

    # ── fallback metadata ──────────────────────────────────────────────────
    def fallback_info(self, env: Mapping[str, str] | None = None) -> dict[str, Any]:
        env = os.environ if env is None else env
        provider = active_fallback_provider(env, self.providers.ids())
        if provider is None:
            return {
                "enabled": False,
                "provider": None,
                "provider_label": None,
                "model": None,
                "key_env": None,
                "configured": False,
                "source": "none",
                "route": "fallback",
            }
        meta = self.providers.get(provider) or {}
        key, source = self.keys.resolve(provider, env)
        return {
            "enabled": True,
            "provider": provider,
            "provider_label": meta.get("label", provider),
            "model": fallback_model(provider, env, self._models()),
            "key_env": meta.get("key_env"),
            "configured": bool(key),
            "source": source,
            "route": "fallback",
        }

    def _fallback_carrier(self, provider: str, env: Mapping[str, str]) -> Gem | None:
        if provider in FALLBACK_TARGETS:
            return GEMS_BY_ID[FALLBACK_TARGETS[provider]["carrier_gem"]]
        for model in self._models():
            if model.provider == provider:
                return model
        return None

    def routes_for(self, gem: Gem, env: Mapping[str, str] | None = None) -> list[ProviderRoute]:
        """Ordered live routes: official provider first, fallback second."""
        env = os.environ if env is None else env
        routes: list[ProviderRoute] = []
        key, source = self.keys.resolve(gem.provider, env)
        if key:
            routes.append(
                ProviderRoute(
                    mode="official",
                    provider=gem.provider,
                    provider_label=gem.provider_label,
                    model=gem.model(env),
                    api_key=key,
                    base_url=gem.base(env),
                    call_gem=gem,
                    fallback=False,
                    key_source=source,
                )
            )
        fallback = self.fallback_info(env)
        if fallback["enabled"] and fallback["provider"] != gem.provider and fallback["model"]:
            carrier = self._fallback_carrier(str(fallback["provider"]), env)
            fallback_key, fallback_source = self.keys.resolve(str(fallback["provider"]), env)
            if carrier and fallback_key:
                routes.append(
                    ProviderRoute(
                        mode="fallback",
                        provider=str(fallback["provider"]),
                        provider_label=str(fallback["provider_label"]),
                        model=str(fallback["model"]),
                        api_key=fallback_key,
                        base_url=carrier.base(env),
                        call_gem=carrier,
                        fallback=True,
                        key_source=fallback_source,
                    )
                )
        return routes

    # ── public views (never include raw keys) ──────────────────────────────
    def public_gem(self, gem: Gem, env: Mapping[str, str] | None = None) -> dict[str, Any]:
        env = os.environ if env is None else env
        provider_meta = self.providers.get(gem.provider) or {}
        data = gem.public(env)
        data["provider_icon"] = provider_meta.get("icon", gem.provider)
        data["provider_protocol"] = provider_meta.get("protocol", gem.protocol)
        routes = self.routes_for(gem, env)
        official = next((route for route in routes if not route.fallback), None)
        fallback_route = next((route for route in routes if route.fallback), None)
        fallback = self.fallback_info(env)
        data.update(
            {
                "configured": bool(official),
                "official_configured": bool(official),
                "official_key_source": official.key_source if official else "none",
                "fallback_configured": bool(fallback_route),
                "fallback_available": bool(fallback["enabled"] and fallback["provider"] != gem.provider),
                "fallback": {
                    "enabled": fallback["enabled"],
                    "provider": fallback["provider"],
                    "provider_label": fallback["provider_label"],
                    "model": fallback["model"],
                    "key_env": fallback["key_env"],
                    "configured": bool(fallback_route),
                    "available_for_gem": bool(fallback["enabled"] and fallback["provider"] != gem.provider),
                    "source": fallback_route.key_source if fallback_route else fallback["source"],
                },
                "live_ready": bool(routes),
                "live_route": "official" if official else ("fallback" if fallback_route else "drill"),
            }
        )
        return data

    def providers_status(
        self,
        env: Mapping[str, str] | None = None,
        models: list[Gem] | tuple[Gem, ...] | None = None,
    ) -> dict[str, Any]:
        env = os.environ if env is None else env
        models = list(GEMS) if models is None else list(models)
        fallback = self.fallback_info(env)
        providers: list[dict[str, Any]] = []
        for meta in self.providers.all():
            provider_id = meta["id"]
            key, source = self.keys.resolve(provider_id, env)
            used_by = [gem for gem in models if gem.provider == provider_id]
            providers.append(
                {
                    "id": provider_id,
                    "label": meta["label"],
                    "protocol": meta.get("protocol", "openai"),
                    "icon": meta.get("icon", provider_id),
                    "builtin": bool(meta.get("builtin")),
                    "key_env": meta["key_env"],
                    "official_base_url": meta["base_url"],
                    "configured": bool(key),
                    "source": source,
                    "last4": key[-4:] if key else "",
                    "used_by": [
                        {
                            "id": gem.id,
                            "name": gem.name,
                            "role": gem.general_role,
                            "color": gem.color,
                            "color_deep": gem.color_deep,
                        }
                        for gem in used_by
                    ],
                    "fallback_target": bool(fallback["enabled"] and fallback["provider"] == provider_id),
                    "can_save": source != "environment",
                    "can_clear": source == "stored",
                    "can_edit": not bool(meta.get("builtin")),
                    "can_delete": not bool(meta.get("builtin")) and not used_by,
                }
            )
        return {
            "providers": providers,
            "fallback": fallback,
            "official_configured": sum(1 for item in providers if item["configured"]),
            "official_total": len(providers),
        }


def live_ready_count(
    router: ProviderRouter,
    env: Mapping[str, str] | None = None,
    models: list[Gem] | tuple[Gem, ...] | None = None,
) -> int:
    env = os.environ if env is None else env
    models = list(GEMS) if models is None else list(models)
    return sum(1 for gem in models if router.routes_for(gem, env))


__all__ = [
    "FALLBACK_TARGETS",
    "PROVIDERS",
    "PROVIDER_ORDER",
    "ProviderKeyError",
    "ProviderKeyPayload",
    "ProviderKeyStore",
    "ProviderRoute",
    "ProviderRouter",
    "active_fallback_provider",
    "fallback_model",
    "live_ready_count",
    "normalize_provider_key",
]
