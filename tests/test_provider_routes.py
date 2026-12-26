from __future__ import annotations

import json
import stat

import pytest
from fastapi.testclient import TestClient

from app import providers
from app.gems import GEMS, GEMS_BY_ID
from app.provider_routes import (
    ProviderKeyStore,
    ProviderRouter,
    active_fallback_provider,
    live_ready_count,
)


def test_router_prefers_official_provider_then_groq_fallback(tmp_path):
    keys = ProviderKeyStore(tmp_path)
    router = ProviderRouter(keys)
    diamond = GEMS_BY_ID["diamond"]

    routes = router.routes_for(diamond, {"GROQ_API_KEY": "gfixture-openai-test-12345678"})
    assert [(route.mode, route.provider, route.provider_label, route.model, route.fallback) for route in routes] == [
        ("fallback", "groq", "Groq", "llama-3.3-70b-versatile", True)
    ]
    public = router.public_gem(diamond, {"GROQ_API_KEY": "gfixture-openai-test-12345678"})
    assert public["configured"] is False
    assert public["fallback_configured"] is True
    assert public["live_ready"] is True
    assert public["live_route"] == "fallback"

    routes = router.routes_for(
        diamond,
        {"OPENAI_API_KEY": "fixture-openai-test-12345678", "GROQ_API_KEY": "gfixture-openai-test-12345678"},
    )
    assert [route.mode for route in routes] == ["official", "fallback"]
    assert routes[0].provider_label == "OpenAI"
    assert routes[0].model == "gpt-5"
    assert routes[1].provider_label == "Groq"
    assert routes[1].fallback is True

    official_only = router.public_gem(diamond, {"OPENAI_API_KEY": "fixture-openai-test-12345678"})
    assert official_only["official_configured"] is True
    assert official_only["live_route"] == "official"

    assert router.routes_for(GEMS_BY_ID["opal"], {"GROQ_API_KEY": "gfixture-openai-test-12345678"})[0].mode == "official"
    assert router.routes_for(GEMS_BY_ID["opal"], {}) == []


def test_fallback_target_can_be_grok_or_disabled(tmp_path):
    router = ProviderRouter(ProviderKeyStore(tmp_path))
    assert active_fallback_provider({}) == "groq"
    assert active_fallback_provider({"GEMS_FALLBACK_PROVIDER": "grok"}) == "xai"
    assert active_fallback_provider({"GEMS_FALLBACK_PROVIDER": "none"}) is None

    routes = router.routes_for(
        GEMS_BY_ID["diamond"],
        {"GEMS_FALLBACK_PROVIDER": "xai", "XAI_API_KEY": "fixture-xai-test-12345678"},
    )
    assert len(routes) == 1
    assert routes[0].mode == "fallback"
    assert routes[0].provider_label == "xAI"
    assert routes[0].model == "grok-4"
    # Grok already owns xAI, so fallback is not offered for it.
    assert [route.mode for route in router.routes_for(GEMS_BY_ID["amethyst"], {"XAI_API_KEY": "fixture-xai-test-12345678"})] == [
        "official"
    ]
    # Llama can use xAI as its fallback if its Groq key is absent.
    assert router.routes_for(
        GEMS_BY_ID["opal"],
        {"GEMS_FALLBACK_PROVIDER": "xai", "XAI_API_KEY": "fixture-xai-test-12345678"},
    )[0].fallback is True
    assert router.routes_for(
        GEMS_BY_ID["diamond"],
        {"GEMS_FALLBACK_PROVIDER": "none", "GROQ_API_KEY": "gfixture-openai-test-12345678"},
    ) == []


def test_environment_key_wins_over_stored_key(tmp_path):
    keys = ProviderKeyStore(tmp_path)
    keys.set_key("openai", "stored-key-1234")
    router = ProviderRouter(keys)
    routes = router.routes_for(GEMS_BY_ID["diamond"], {})
    assert routes[0].mode == "official"
    assert routes[0].key_source == "stored"
    assert routes[0].api_key == "stored-key-1234"
    routes = router.routes_for(GEMS_BY_ID["diamond"], {"OPENAI_API_KEY": "environment-key-5678"})
    assert routes[0].key_source == "environment"
    assert routes[0].api_key == "environment-key-5678"


def test_stored_keys_are_private_and_removable(tmp_path):
    keys = ProviderKeyStore(tmp_path)
    keys.set_key("groq", "fixture-stored-secret-9999")
    path = tmp_path / "provider_keys.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert keys.resolve("groq", {}) == ("fixture-stored-secret-9999", "stored")
    assert keys.clear_key("groq") is True
    assert keys.resolve("groq", {}) == ("", "none")
    assert keys.clear_key("groq") is False


def test_provider_admin_endpoints_are_admin_only_and_never_return_raw_keys(client: TestClient):
    assert client.get("/api/admin/providers").status_code == 403
    assert client.put("/api/admin/providers/openai", json={"key": "fixture-user-should-fail"}).status_code == 403
    assert client.delete("/api/admin/providers/openai").status_code == 403


def test_admin_can_save_replace_and_remove_provider_keys(admin_client: TestClient, settings):
    initial = admin_client.get("/api/admin/providers")
    assert initial.status_code == 200
    body = initial.json()
    assert len(body["providers"]) == 7
    assert body["fallback"]["enabled"] is True
    assert body["fallback"]["provider"] == "groq"
    assert body["fallback"]["configured"] is False
    assert body["official_configured"] == 0

    secret = "fixture-admin-test-secret-1234"
    saved = admin_client.put("/api/admin/providers/openai", json={"key": secret})
    assert saved.status_code == 200, saved.text
    assert secret not in saved.text
    openai = next(item for item in saved.json()["providers"] if item["id"] == "openai")
    assert openai["configured"] is True
    assert openai["source"] == "stored"
    assert openai["last4"] == "1234"

    path = settings.data_dir / "provider_keys.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600

    gems = admin_client.get("/api/gems").json()["gems"]
    diamond = next(gem for gem in gems if gem["id"] == "diamond")
    assert diamond["official_configured"] is True
    assert diamond["live_route"] == "official"
    assert secret not in admin_client.get("/api/gems").text

    assert admin_client.put("/api/admin/providers/openai", json={"key": "short"}).status_code == 422
    assert admin_client.put("/api/admin/providers/openai", json={"key": "has spaces 12345"}).status_code == 422
    assert admin_client.put("/api/admin/providers/unknown", json={"key": "fixture-openai-test-12345678"}).status_code == 404

    removed = admin_client.delete("/api/admin/providers/openai")
    assert removed.status_code == 200
    assert removed.json()["removed"] is True
    assert all(not item["configured"] for item in removed.json()["providers"])


def test_environment_key_blocks_ui_override_and_is_never_returned(
    admin_client: TestClient, monkeypatch
):
    secret = "fixture-environment-secret-5678"
    monkeypatch.setenv("GROQ_API_KEY", secret)
    status = admin_client.get("/api/admin/providers")
    assert status.status_code == 200
    assert secret not in status.text
    groq = next(item for item in status.json()["providers"] if item["id"] == "groq")
    assert groq["source"] == "environment"
    assert groq["can_save"] is False
    assert groq["last4"] == "5678"

    conflict = admin_client.put("/api/admin/providers/groq", json={"key": "fixture-override-12345678"})
    assert conflict.status_code == 409
    assert "environment variable" in conflict.json()["detail"].lower()


def test_only_groq_stored_key_fallback_makes_all_gems_live(
    admin_client: TestClient,
    monkeypatch,
):
    saved = admin_client.put("/api/admin/providers/groq", json={"key": "fixture-stored-fallback-5678"})
    assert saved.status_code == 200
    calls: list[dict] = []

    async def fake_call(gem, model, system_prompt, user_prompt, settings, api_key, base_url):
        calls.append({"gem_id": gem.id, "model": model, "api_key": api_key, "base_url": base_url})
        return {
            "text": json.dumps(
                {
                    "verdict": "credential_phishing",
                    "verdict_label": "Credential phishing",
                    "confidence": 0.8,
                    "severity": "high",
                    "attack_stage": "Initial Access",
                    "summary": "Live fallback answer",
                    "root_cause": "Test",
                    "findings": [{"title": "Finding", "detail": "Detail"}],
                    "indicators": [],
                    "recommended_actions": [{"action": "Act", "priority": "high", "rationale": "Why"}],
                    "reasoning": "Reasoning",
                    "caveats": [],
                }
            ),
            "usage": {"input_tokens": 10, "output_tokens": 5},
        }

    monkeypatch.setattr(providers, "call_provider", fake_call)
    response = admin_client.post("/api/incidents/inc_seed_phish/analyze", json={"mode": "live"})
    assert response.status_code == 200, response.text
    run = response.json()["run"]
    assert run["mode"] == "live"
    assert run["failed_count"] == 0
    assert len(calls) == 7
    assert all(call["api_key"] == "fixture-stored-fallback-5678" for call in calls)
    diamond = next(expert for expert in run["experts"] if expert["gem_id"] == "diamond")
    assert diamond["fallback"] is True
    assert diamond["route"] == "fallback"
    assert diamond["provider"] == "Groq"
    assert diamond["official_provider"] == "OpenAI"
    assert diamond["model"] == "llama-3.3-70b-versatile"
    assert "Official OpenAI key is not configured" in diamond["note"]
    opal = next(expert for expert in run["experts"] if expert["gem_id"] == "opal")
    assert opal["fallback"] is False
    assert opal["route"] == "official"

    # The stored Groq key also powers both coalition rounds.
    offer_calls = 0
    integration_calls = 0

    async def fake_coalition_call(gem, model, system_prompt, user_prompt, settings, api_key, base_url):
        nonlocal offer_calls, integration_calls
        if "COALITION DIGEST" in user_prompt:
            integration_calls += 1
            payload = {
                "contribution": "A second-round addition",
                "builds_on": [{"gem": "GPT", "idea": "Build on the frame"}],
                "refinements": ["Refine"],
                "safeguards": ["Guardrail"],
                "open_questions": ["Question"],
            }
        else:
            offer_calls += 1
            payload = {
                "headline": "An offer",
                "summary": "Summary",
                "insights": [{"title": "Insight", "detail": "Detail"}],
                "recommendations": [{"step": "Step", "phase": "now", "rationale": "Why"}],
                "tradeoffs": [{"choice": "Speed", "cost": "Certainty"}],
                "risks": ["Risk"],
                "open_questions": ["Question"],
                "reasoning": "Reasoning",
                "caveats": [],
            }
        return {"text": json.dumps(payload), "usage": {"input_tokens": 10, "output_tokens": 5}}

    monkeypatch.setattr(providers, "call_provider", fake_coalition_call)
    coalition = admin_client.post("/api/deliberations/topic_language/convene", json={"mode": "live"})
    assert coalition.status_code == 200, coalition.text
    coalition_run = coalition.json()["run"]
    assert coalition_run["mode"] == "live"
    assert offer_calls == 7
    assert integration_calls == 7
    assert sum(1 for item in coalition_run["contributions"] if item["offer_fallback"]) == 6
    opal_contrib = next(item for item in coalition_run["contributions"] if item["gem_id"] == "opal")
    assert opal_contrib["offer_fallback"] is False
    assert opal_contrib["integration_fallback"] is False


def test_auto_mode_falls_back_to_groq_when_the_official_call_fails(client: TestClient, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-official-test-1234")
    monkeypatch.setenv("GROQ_API_KEY", "fixture-fallback-test-5678")
    calls: list[str] = []

    async def fake_call(gem, model, system_prompt, user_prompt, settings, api_key, base_url):
        calls.append(model)
        if model == "gpt-5":
            raise providers.ProviderError("Simulated official outage")
        return {
            "text": json.dumps(
                {
                    "verdict": "credential_phishing",
                    "verdict_label": "Credential phishing",
                    "confidence": 0.8,
                    "severity": "high",
                    "attack_stage": "Initial Access",
                    "summary": "Fallback answer",
                    "findings": [{"title": "Finding", "detail": "Detail"}],
                    "recommended_actions": [{"action": "Act", "priority": "high", "rationale": "Why"}],
                    "reasoning": "Reasoning",
                }
            ),
            "usage": {"input_tokens": 10, "output_tokens": 5},
        }

    monkeypatch.setattr(providers, "call_provider", fake_call)
    response = client.post("/api/incidents/inc_seed_phish/analyze", json={"mode": "auto"})
    assert response.status_code == 200, response.text
    run = response.json()["run"]
    assert run["mode"] == "live"
    assert run["failed_count"] == 0
    assert len(calls) == 8
    diamond = next(expert for expert in run["experts"] if expert["gem_id"] == "diamond")
    assert diamond["status"] == "ok"
    assert diamond["mode"] == "live"
    assert diamond["fallback"] is True
    assert diamond["provider"] == "Groq"
    assert "Official OpenAI route failed" in diamond["note"]
    assert "Simulated official outage" in diamond["note"]
    assert run["experts"][0]["usage"] == {"input_tokens": 10, "output_tokens": 5}


def test_live_ready_count_and_provider_status_are_consistent(tmp_path):
    keys = ProviderKeyStore(tmp_path)
    router = ProviderRouter(keys)
    assert live_ready_count(router, {}) == 0
    keys.set_key("groq", "fixture-stored-test-1234")
    assert live_ready_count(router, {}) == len(GEMS)
    status = router.providers_status({})
    assert status["official_configured"] == 1  # Groq is Llama's official provider
    assert status["fallback"]["configured"] is True
    assert [item["id"] for item in status["providers"]] == [
        "openai",
        "anthropic",
        "google",
        "deepseek",
        "mistral",
        "xai",
        "groq",
    ]
