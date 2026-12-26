"""The live council roster: built-in models plus administrator-added models.

The built-in seven live in :mod:`app.gems`; extra models are persisted in
``models.json`` under the data directory. Every engine asks the registry for
the current roster, so adding a model takes effect on the next run without a
restart.
"""

from __future__ import annotations

import re
import secrets
from typing import Any, Iterable

from .gems import CAPABILITIES, GEMS, LENS_PRESETS, Gem
from .provider_registry import ProviderRegistry
from .schemas import ModelCreate, ModelUpdate
from .storage import Store

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


class ModelRegistryError(RuntimeError):
    """Invalid model definition or a model operation that cannot be completed."""


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:40] or f"model-{secrets.token_hex(3)}"


def _pick(payload: dict[str, Any], key: str, preset: dict[str, Any]) -> str:
    value = str(payload.get(key) or "").strip()
    return value or str(preset.get(key) or "")


def definition_to_model(definition: dict[str, Any], providers: ProviderRegistry) -> Gem:
    """Build a model definition from a stored custom-model record."""
    provider_id = str(definition.get("provider") or "")
    provider = providers.get(provider_id)
    if not provider:
        raise ModelRegistryError("Unknown provider.")
    lens = str(definition.get("lens") or "strategy")
    if lens not in CAPABILITIES:
        lens = "strategy"
    preset = LENS_PRESETS.get(lens, {})
    color = str(provider.get("color") or "#c8dcff")
    color_deep = str(provider.get("color_deep") or color)
    model_id = str(definition.get("id") or "")
    return Gem(
        id=model_id,
        name=str(definition.get("name") or model_id),
        provider=provider_id,
        provider_label=provider["label"],
        protocol=provider["protocol"],
        model_default=str(definition.get("model") or ""),
        api_key_env=provider["key_env"],
        base_url=provider["base_url"],
        base_url_env=provider["base_url_env"],
        role=_pick(definition, "role", preset),
        lens=lens,
        specialty=_pick(definition, "specialty", preset),
        tagline=_pick(definition, "tagline", preset),
        general_role=_pick(definition, "general_role", preset),
        general_specialty=_pick(definition, "general_specialty", preset),
        general_tagline=_pick(definition, "general_tagline", preset),
        color=color,
        color_deep=color_deep,
        capabilities=dict(preset.get("capabilities") or {capability: 0.5 for capability in CAPABILITIES}),
        builtin=False,
    )


class ModelRegistry:
    """Current council roster. Built-ins are immutable; custom models are stored."""

    def __init__(self, store: Store, providers: ProviderRegistry | None = None):
        self.store = store
        self.providers = providers or ProviderRegistry(store)

    def builtin(self) -> list[Gem]:
        return list(GEMS)

    def custom(self) -> list[Gem]:
        models: list[Gem] = []
        for definition in self.store.list_custom_models():
            try:
                models.append(definition_to_model(definition, self.providers))
            except ModelRegistryError:
                continue
        return models

    def all(self) -> list[Gem]:
        return [*self.builtin(), *self.custom()]

    def get(self, model_id: str) -> Gem | None:
        for model in self.all():
            if model.id == model_id:
                return model
        return None

    def is_builtin(self, model_id: str) -> bool:
        return any(gem.id == model_id for gem in GEMS)

    # ── mutations (admin only, enforced by the API layer) ─────────────────
    def add(self, payload: ModelCreate) -> Gem:
        data = payload.model_dump()
        model_id = data.get("id") or _slug(data["name"])
        if not _ID_RE.match(model_id):
            raise ModelRegistryError("Model id must be lowercase letters, numbers, hyphens, or underscores.")
        if any(gem.id == model_id for gem in self.all()):
            raise ModelRegistryError(f"A model with the id '{model_id}' already exists.")
        definition = self._definition(data, model_id)
        self.store.add_custom_model(definition)
        return definition_to_model(definition, self.providers)

    def update(self, model_id: str, payload: ModelUpdate) -> Gem:
        if self.is_builtin(model_id):
            raise ModelRegistryError(
                "Built-in models are configured through their environment variables and cannot be edited here."
            )
        existing = self.store.get_custom_model(model_id)
        if not existing:
            raise ModelRegistryError("Model not found.")
        patch = payload.model_dump(exclude_unset=True)
        patch.pop("id", None)
        data = {**existing, **{key: value for key, value in patch.items() if value not in ("", None)}}
        definition = self._definition(data, model_id)
        self.store.update_custom_model(model_id, definition)
        return definition_to_model(definition, self.providers)

    def delete(self, model_id: str) -> bool:
        if self.is_builtin(model_id):
            raise ModelRegistryError("Built-in models cannot be removed.")
        return self.store.delete_custom_model(model_id)

    def _definition(self, data: dict[str, Any], model_id: str) -> dict[str, Any]:
        if not self.providers.get(str(data.get("provider") or "")):
            raise ModelRegistryError("Unknown provider.")
        if not str(data.get("model") or "").strip():
            raise ModelRegistryError("A model id is required.")
        if data.get("lens", "strategy") not in CAPABILITIES:
            raise ModelRegistryError("Unknown lens.")
        return {
            "id": model_id,
            "name": data.get("name", ""),
            "provider": data.get("provider", ""),
            "model": data.get("model", ""),
            "lens": data.get("lens", "strategy"),
            "role": data.get("role", ""),
            "specialty": data.get("specialty", ""),
            "tagline": data.get("tagline", ""),
            "general_role": data.get("general_role", ""),
            "general_specialty": data.get("general_specialty", ""),
            "general_tagline": data.get("general_tagline", ""),
            "created_at": data.get("created_at") or _utc_now(),
        }


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def public_model_definition(gem: Gem) -> dict[str, Any]:
    """Editable definition used by the administration page."""
    return {
        "id": gem.id,
        "name": gem.name,
        "provider": gem.provider,
        "provider_label": gem.provider_label,
        "model": gem.model(),
        "lens": gem.lens,
        "role": gem.role,
        "specialty": gem.specialty,
        "tagline": gem.tagline,
        "general_role": gem.general_role,
        "general_specialty": gem.general_specialty,
        "general_tagline": gem.general_tagline,
        "builtin": gem.builtin,
    }


__all__ = [
    "ModelRegistry",
    "ModelRegistryError",
    "definition_to_model",
    "public_model_definition",
]
