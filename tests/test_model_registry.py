from __future__ import annotations

from fastapi.testclient import TestClient

from app.gems import GEMS
from app.model_registry import ModelRegistry
from app.storage import Store


def test_admin_can_add_edit_and_remove_a_model(admin_client: TestClient, settings):
    builtins = admin_client.get("/api/admin/models")
    assert builtins.status_code == 200
    body = builtins.json()
    assert body["builtin_count"] == len(GEMS)
    assert body["custom_count"] == 0
    assert len(body["providers"]) == 7

    created = admin_client.post(
        "/api/admin/models",
        json={
            "name": "Nova",
            "provider": "openai",
            "model": "gpt-5-mini",
            "lens": "strategy",
            "role": "Planning Lead",
        },
    )
    assert created.status_code == 201, created.text
    payload = created.json()
    assert payload["created"] == "nova"
    assert payload["custom_count"] == 1
    nova = next(item for item in payload["models"] if item["id"] == "nova")
    assert nova["builtin"] is False
    assert nova["provider_label"] == "OpenAI"
    assert nova["role"] == "Planning Lead"

    models = admin_client.get("/api/models").json()
    assert {item["id"] for item in models["models"]} == {gem.id for gem in GEMS} | {"nova"}
    assert admin_client.get("/api/health").json()["model_count"] == len(GEMS) + 1

    updated = admin_client.put(
        "/api/admin/models/nova",
        json={"name": "Nova Prime", "provider": "openai", "model": "gpt-5-nano", "lens": "code"},
    )
    assert updated.status_code == 200, updated.text
    assert next(item for item in updated.json()["models"] if item["id"] == "nova")["model"] == "gpt-5-nano"

    removed = admin_client.delete("/api/admin/models/nova")
    assert removed.status_code == 200
    assert removed.json()["custom_count"] == 0
    assert admin_client.delete("/api/admin/models/nova").status_code == 404


def test_model_admin_is_admin_only_and_builtins_are_protected(client: TestClient):
    assert client.get("/api/admin/models").status_code == 403
    assert client.post("/api/admin/models", json={"name": "Nope", "provider": "openai", "model": "x"}).status_code == 403
    assert client.delete("/api/admin/models/nova").status_code == 403


def test_builtin_models_cannot_be_removed_or_edited(admin_client: TestClient):
    assert admin_client.delete("/api/admin/models/diamond").status_code == 400
    response = admin_client.put(
        "/api/admin/models/diamond",
        json={"name": "Changed", "provider": "openai", "model": "gpt-5"},
    )
    assert response.status_code == 400


def test_duplicate_and_unknown_models_are_rejected(admin_client: TestClient):
    duplicate = admin_client.post(
        "/api/admin/models",
            json={"name": "Diamond", "provider": "openai", "model": "gpt-5"},
    )
    assert duplicate.status_code == 409

    unknown_provider = admin_client.post(
        "/api/admin/models",
        json={"name": "Mystery", "provider": "not-a-provider", "model": "x"},
    )
    assert unknown_provider.status_code == 422

    unknown_lens = admin_client.post(
        "/api/admin/models",
        json={"name": "Mystery", "provider": "openai", "model": "x", "lens": "astrology"},
    )
    assert unknown_lens.status_code == 422


def test_new_model_joins_the_demo_council(admin_client: TestClient):
    created = admin_client.post(
        "/api/admin/models",
        json={"name": "Nova", "provider": "openai", "model": "gpt-5-mini", "lens": "code"},
    )
    assert created.status_code == 201
    incident = admin_client.post(
        "/api/incidents",
        json={
            "title": "Dependency alert",
            "kind": "supply-chain",
            "severity": "high",
            "description": "A package in the build pipeline has an unexpected post-install script.",
        },
    ).json()["incident"]
    run = admin_client.post(f"/api/incidents/{incident['id']}/analyze", json={"mode": "demo"}).json()["run"]
    assert run["gem_count"] == len(GEMS) + 1
    assert {expert["name"] for expert in run["experts"]} >= {"Nova", "GPT"}
    assert any(item["gem_id"] == "nova" for item in run["routing"]["weights"])


def test_registry_is_persisted_across_instances(settings, admin_client: TestClient):
    admin_client.post(
        "/api/admin/models",
        json={"name": "Saved Model", "provider": "groq", "model": "llama-3.3-70b-versatile"},
    )
    registry = ModelRegistry(Store(settings.data_dir))
    assert any(gem.id == "saved-model" and not gem.builtin for gem in registry.all())
