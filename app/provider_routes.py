"""Provider credentials and live-route selection.

Every gem first tries its official provider API with that provider's own key.
If the official key is missing (or, during an auto run, the official call
fails), the gem can use a configurable fallback provider. The default fallback
is Groq; ``GEMS_FALLBACK_PROVIDER=xai`` switches it to xAI Grok, and ``none``
disables fallback entirely.

Provider keys can come from the environment or from an admin-managed secrets
file. Environment keys always win. Raw keys are never returned by the API.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from pydantic import BaseModel, Field, field_validator

from .gems import GEMS, GEMS_BY_ID, Gem

PROVIDERS: dict[str, dict[str, str]] = {
    "openai": {
        "label": "OpenAI",
        "key_env": "OPENAI_API_KEY",
        "official_base_url": "https://api.openai.com/v1",
    },
    "anthropic": {
        "label": "Anthropic",
        "key_env": "ANTHROPIC_API_KEY",
        "official_base_url": "https://api.anthropic.com",
    },
    "google": {
        "label": "Google Gemini",
        "key_env": "GEMINI_API_KEY",
        "official_base_url": "https://generativelanguage.googleapis.com",
    },
    "deepseek": {
        "label": "DeepSeek",
        "key_env": "DEEPSEEK_API_KEY",
        "official_base_url": "https://api.deepseek.com/v1",
    },
    "mistral": {
        "label": "Mistral AI",
        "key_env": "MISTRAL_API_KEY",
        "official_base_url": "https://api.mistral.ai/v1",
    },
    "xai": {
        "label": "xAI",
        "key_env": "XAI_API_KEY",
        "official_base_url": "https://api.x.ai/v1",
    },
    "groq": {
        "label": "Groq",
        "key_env": "GROQ_API_KEY",
        "official_base_url": "https://api.groq.com/openai/v1",
    },
}

PROVIDER_ORDER: tuple[str, ...] = tuple(PROVIDERS)
FALLBACK_TARGETS: dict[str, dict[str, str]] = {
    "groq": {"carrier_gem": "opal", "model_env": "GEMS_GROQ_FALLBACK_MODEL"},
    "xai": {"carrier_gem": "amethyst", "model_env": "GEMS_XAI_FALLBACK_MODEL"},
}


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

    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / self.FILENAME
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
            if provider in PROVIDERS and isinstance(value, str) and value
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
    @staticmethod
    def environment_key(provider: str, env: Mapping[str, str] | None = None) -> str:
        env = os.environ if env is None else env
        meta = PROVIDERS.get(provider)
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
        if provider not in PROVIDERS:
            raise ProviderKeyError("Unknown provider.")
        normalized = normalize_provider_key(key)
        with self._lock:
            keys = self._read()
            keys[provider] = normalized
            self._write(keys)

    def clear_key(self, provider: str) -> bool:
        if provider not in PROVIDERS:
            raise ProviderKeyError("Unknown provider.")
        with self._lock:
            keys = self._read()
            removed = keys.pop(provider, None) is not None
            if removed:
                self._write(keys)
            return removed


def active_fallback_provider(env: Mapping[str, str] | None = None) -> str | None:
    """Return the configured fallback provider id, or ``None`` if disabled."""
    env = os.environ if env is None else env
    raw = str(env.get("GEMS_FALLBACK_PROVIDER", "groq")).strip().lower()
    if raw in {"", "none", "off", "disabled", "false", "0"}:
        return None
    if raw in {"grok", "grok-4"}:
        return "xai"
    if raw in FALLBACK_TARGETS:
        return raw
    # A typo in an operational toggle should not silently remove the fallback.
    return "groq"


def fallback_model(provider: str, env: Mapping[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    target = FALLBACK_TARGETS[provider]
    carrier = GEMS_BY_ID[target["carrier_gem"]]
    override = (env.get(target["model_env"]) or "").strip()
    if override:
        return override
    # If the operator has already pointed the carrier gem at another model,
    # use that model for fallback calls too.
    return carrier.model(env)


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
    def __init__(self, keys: ProviderKeyStore):
        self.keys = keys

    # ── fallback metadata ──────────────────────────────────────────────────
    def fallback_info(self, env: Mapping[str, str] | None = None) -> dict[str, Any]:
        env = os.environ if env is None else env
        provider = active_fallback_provider(env)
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
        key, source = self.keys.resolve(provider, env)
        return {
            "enabled": True,
            "provider": provider,
            "provider_label": PROVIDERS[provider]["label"],
            "model": fallback_model(provider, env),
            "key_env": PROVIDERS[provider]["key_env"],
            "configured": bool(key),
            "source": source,
            "route": "fallback",
        }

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
        if fallback["enabled"] and fallback["provider"] != gem.provider:
            target = FALLBACK_TARGETS[fallback["provider"]]
            carrier = GEMS_BY_ID[target["carrier_gem"]]
            fallback_key, fallback_source = self.keys.resolve(fallback["provider"], env)
            if fallback_key:
                routes.append(
                    ProviderRoute(
                        mode="fallback",
                        provider=fallback["provider"],
                        provider_label=PROVIDERS[fallback["provider"]]["label"],
                        model=fallback["model"],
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
        data = gem.public(env)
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

    def providers_status(self, env: Mapping[str, str] | None = None) -> dict[str, Any]:
        env = os.environ if env is None else env
        fallback = self.fallback_info(env)
        providers: list[dict[str, Any]] = []
        for provider_id, meta in PROVIDERS.items():
            key, source = self.keys.resolve(provider_id, env)
            used_by = [gem for gem in GEMS if gem.provider == provider_id]
            providers.append(
                {
                    "id": provider_id,
                    "label": meta["label"],
                    "key_env": meta["key_env"],
                    "official_base_url": meta["official_base_url"],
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
                }
            )
        return {
            "providers": providers,
            "fallback": fallback,
            "official_configured": sum(1 for item in providers if item["configured"]),
            "official_total": len(providers),
        }


def live_ready_count(router: ProviderRouter, env: Mapping[str, str] | None = None) -> int:
    env = os.environ if env is None else env
    return sum(1 for gem in GEMS if router.routes_for(gem, env))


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
