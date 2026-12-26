"""The live provider list: built-in providers plus administrator-added providers.

Providers are not fixed. The built-ins come from :mod:`app.provider_catalog`;
extra providers are persisted in ``providers.json`` under the data directory.
Each provider carries the metadata needed to route a model: label, wire
protocol, official base URL, key environment variable, icon, and accent colours.
"""

from __future__ import annotations

import re
import secrets
from typing import Any

from .provider_catalog import PROVIDER_COLORS, PROVIDERS
from .schemas import ProviderCreate, ProviderUpdate
from .storage import Store

PROTOCOLS: tuple[str, ...] = ("openai", "anthropic", "gemini")
PROVIDER_ICON_OPTIONS: tuple[str, ...] = (
    "generic",
    "openai",
    "anthropic",
    "google",
    "deepseek",
    "mistral",
    "xai",
    "groq",
    "openrouter",
    "together",
    "ollama",
    "cohere",
    "perplexity",
    "azure",
    "bedrock",
    "qwen",
    "moonshot",
    "zhipu",
    "meta",
)

_EXTRA_COLORS: tuple[tuple[str, str], ...] = (
    ("#9fd6ff", "#3e8ed0"),
    ("#ffd39f", "#d98b2b"),
    ("#b8ffca", "#2ea36b"),
    ("#e0b8ff", "#8f4dd8"),
    ("#ffb8c6", "#d44d6a"),
)
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


class ProviderRegistryError(RuntimeError):
    """Invalid provider definition or a provider operation that cannot complete."""


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:40] or f"provider-{secrets.token_hex(3)}"


def _colors(provider_id: str) -> tuple[str, str]:
    if provider_id in PROVIDER_COLORS:
        return PROVIDER_COLORS[provider_id]
    index = sum(ord(char) for char in provider_id) % len(_EXTRA_COLORS)
    return _EXTRA_COLORS[index]


def builtin_provider(provider_id: str) -> dict[str, Any]:
    meta = PROVIDERS[provider_id]
    color, color_deep = PROVIDER_COLORS.get(provider_id, _colors(provider_id))
    return {
        "id": provider_id,
        "label": meta["label"],
        "protocol": meta["protocol"],
        "base_url": meta["official_base_url"],
        "key_env": meta["key_env"],
        "base_url_env": meta["base_url_env"],
        "icon": provider_id,
        "color": color,
        "color_deep": color_deep,
        "builtin": True,
    }


def definition_to_provider(definition: dict[str, Any]) -> dict[str, Any]:
    provider_id = str(definition.get("id") or "")
    color, color_deep = _colors(provider_id)
    return {
        "id": provider_id,
        "label": str(definition.get("label") or provider_id),
        "protocol": str(definition.get("protocol") or "openai"),
        "base_url": str(definition.get("base_url") or "").rstrip("/"),
        "key_env": str(definition.get("key_env") or f"GEMS_PROVIDER_{provider_id.upper()}_API_KEY"),
        "base_url_env": str(
            definition.get("base_url_env") or f"GEMS_PROVIDER_{provider_id.upper()}_BASE_URL"
        ),
        "icon": str(definition.get("icon") or "generic"),
        "color": color,
        "color_deep": color_deep,
        "builtin": False,
    }


class ProviderRegistry:
    """Current provider list. Built-ins are immutable; custom providers are stored."""

    def __init__(self, store: Store | None = None):
        self.store = store

    def builtin(self) -> list[dict[str, Any]]:
        return [builtin_provider(provider_id) for provider_id in PROVIDERS]

    def custom(self) -> list[dict[str, Any]]:
        if self.store is None:
            return []
        return [definition_to_provider(item) for item in self.store.list_custom_providers()]

    def all(self) -> list[dict[str, Any]]:
        return [*self.builtin(), *self.custom()]

    def get(self, provider_id: str) -> dict[str, Any] | None:
        for provider in self.all():
            if provider["id"] == provider_id:
                return provider
        return None

    def ids(self) -> list[str]:
        return [provider["id"] for provider in self.all()]

    def is_builtin(self, provider_id: str) -> bool:
        return provider_id in PROVIDERS

    # ── mutations (admin only, enforced by the API layer) ───────────────────
    def add(self, payload: ProviderCreate) -> dict[str, Any]:
        if self.store is None:
            raise ProviderRegistryError("Provider storage is not available.")
        data = payload.model_dump()
        provider_id = data.get("id") or _slug(data["label"])
        if not _ID_RE.match(provider_id):
            raise ProviderRegistryError("Provider id must be lowercase letters, numbers, hyphens, or underscores.")
        if self.get(provider_id):
            raise ProviderRegistryError(f"A provider with the id '{provider_id}' already exists.")
        definition = self._definition(data, provider_id)
        self.store.add_custom_provider(definition)
        return self.get(provider_id) or definition_to_provider(definition)

    def update(self, provider_id: str, payload: ProviderUpdate) -> dict[str, Any]:
        if self.store is None:
            raise ProviderRegistryError("Provider storage is not available.")
        if self.is_builtin(provider_id):
            raise ProviderRegistryError("Built-in providers cannot be edited here.")
        existing = self.store.get_custom_provider(provider_id)
        if not existing:
            raise ProviderRegistryError("Provider not found.")
        patch = payload.model_dump(exclude_unset=True)
        patch.pop("id", None)
        data = {**existing, **{key: value for key, value in patch.items() if value not in ("", None)}}
        definition = self._definition(data, provider_id)
        self.store.update_custom_provider(provider_id, definition)
        return self.get(provider_id) or definition_to_provider(definition)

    def delete(self, provider_id: str) -> bool:
        if self.store is None:
            raise ProviderRegistryError("Provider storage is not available.")
        if self.is_builtin(provider_id):
            raise ProviderRegistryError("Built-in providers cannot be removed.")
        return self.store.delete_custom_provider(provider_id)

    def _definition(self, data: dict[str, Any], provider_id: str) -> dict[str, Any]:
        protocol = str(data.get("protocol") or "openai")
        if protocol not in PROTOCOLS:
            raise ProviderRegistryError("Unknown protocol.")
        base_url = str(data.get("base_url") or "").strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise ProviderRegistryError("A provider base URL is required.")
        key_env = str(data.get("key_env") or "").strip().upper()
        if not key_env:
            key_env = f"GEMS_PROVIDER_{provider_id.upper()}_API_KEY"
        if not key_env.replace("_", "").isalnum() or key_env[0].isdigit():
            raise ProviderRegistryError("The key environment variable name is not valid.")
        return {
            "id": provider_id,
            "label": str(data.get("label") or provider_id),
            "protocol": protocol,
            "base_url": base_url,
            "key_env": key_env,
            "base_url_env": str(
                data.get("base_url_env") or f"GEMS_PROVIDER_{provider_id.upper()}_BASE_URL"
            ),
            "icon": str(data.get("icon") or "generic"),
            "created_at": data.get("created_at") or _utc_now(),
        }


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


__all__ = [
    "PROTOCOLS",
    "PROVIDER_ICON_OPTIONS",
    "ProviderRegistry",
    "ProviderRegistryError",
    "builtin_provider",
    "definition_to_provider",
]
