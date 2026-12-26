from __future__ import annotations

from fastapi.testclient import TestClient


def _add_provider(admin_client: TestClient, **overrides):
    payload = {
        "label": "My Router",
        "id": "myrouter",
        "protocol": "openai",
        "base_url": "https://router.example.com/v1",
        "key_env": "",
        "icon": "openrouter",
    }
    payload.update(overrides)
    return admin_client.post("/api/admin/providers", json=payload)


def test_admin_can_add_a_provider_manage_its_key_and_model(admin_client: TestClient):
    created = _add_provider(admin_client)
    assert created.status_code == 201, created.text
    provider = next(item for item in created.json()["providers"] if item["id"] == "myrouter")
    assert provider["label"] == "My Router"
    assert provider["protocol"] == "openai"
    assert provider["official_base_url"] == "https://router.example.com/v1"
    assert provider["key_env"] == "GEMS_PROVIDER_MYROUTER_API_KEY"
    assert provider["icon"] == "openrouter"
    assert provider["builtin"] is False
    assert provider["can_edit"] is True

    model = admin_client.post(
        "/api/admin/models",
        json={"name": "Router One", "provider": "myrouter", "model": "router-model-1", "lens": "code"},
    )
    assert model.status_code == 201, model.text
    roster = admin_client.get("/api/models").json()["models"]
    added = next(item for item in roster if item["id"] == "router-one")
    assert added["provider"] == "myrouter"
    assert added["provider_label"] == "My Router"
    assert added["provider_icon"] == "openrouter"
    assert added["live_ready"] is False

    saved = admin_client.put("/api/admin/providers/myrouter", json={"key": "router-secret-12345678"})
    assert saved.status_code == 200, saved.text
    roster = admin_client.get("/api/models").json()["models"]
    added = next(item for item in roster if item["id"] == "router-one")
    assert added["live_ready"] is True
    assert added["official_key_source"] == "stored"

    blocked = admin_client.delete("/api/admin/providers/myrouter/config")
    assert blocked.status_code == 409

    assert admin_client.delete("/api/admin/models/router-one").status_code == 200
    removed = admin_client.delete("/api/admin/providers/myrouter/config")
    assert removed.status_code == 200
    assert all(item["id"] != "myrouter" for item in removed.json()["providers"])


def test_provider_update_changes_routing_metadata(admin_client: TestClient):
    _add_provider(admin_client)
    updated = admin_client.put(
        "/api/admin/providers/myrouter/config",
        json={
            "label": "My Router v2",
            "protocol": "anthropic",
            "base_url": "https://router2.example.com",
            "icon": "meta",
        },
    )
    assert updated.status_code == 200, updated.text
    provider = next(item for item in updated.json()["providers"] if item["id"] == "myrouter")
    assert provider["label"] == "My Router v2"
    assert provider["protocol"] == "anthropic"
    assert provider["official_base_url"] == "https://router2.example.com"
    assert provider["icon"] == "meta"


def test_builtin_providers_are_protected(admin_client: TestClient):
    assert _add_provider(admin_client, id="openai", label="Fake OpenAI").status_code == 409
    assert admin_client.put(
        "/api/admin/providers/openai/config",
        json={"label": "Changed", "base_url": "https://example.com"},
    ).status_code == 400
    assert admin_client.delete("/api/admin/providers/openai/config").status_code == 400


def test_provider_admin_endpoints_are_admin_only(client: TestClient):
    assert client.post(
        "/api/admin/providers",
        json={"label": "Nope", "base_url": "https://example.com"},
    ).status_code == 403
    assert client.put("/api/admin/providers/openai/config", json={"label": "Nope"}).status_code == 403
    assert client.delete("/api/admin/providers/openai/config").status_code == 403


def test_provider_model_falls_back_to_groq_like_builtin_models(admin_client: TestClient, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gfixture-openai-test-12345678")
    _add_provider(admin_client)
    admin_client.post(
        "/api/admin/models",
        json={"name": "Router One", "provider": "myrouter", "model": "router-model-1"},
    )
    roster = admin_client.get("/api/models").json()["models"]
    added = next(item for item in roster if item["id"] == "router-one")
    assert added["live_ready"] is True
    assert added["live_route"] == "fallback"
    assert added["fallback"]["provider"] == "groq"
