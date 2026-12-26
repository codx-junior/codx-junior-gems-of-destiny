from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app import providers
from app.coalition import (
    build_coalition_digest,
    build_integration_messages,
    build_offer_messages,
    normalize_integration,
    normalize_offer,
    synthesize_coalition,
)
from app.coalition_demo import DRILL_CAVEAT, demo_offer
from app.gems import GEMS, GEMS_BY_ID


TOPIC_PAYLOAD = {
    "title": "How should we choose a database for the analytics service?",
    "domain": "engineering",
    "intent": "decide",
    "question": "We are choosing a database for a new analytics service. What is the best way to decide?",
    "context": "A small team, cloud-first, and no dedicated DBA.",
}


def _create_topic(client: TestClient) -> dict:
    response = client.post("/api/deliberations", json=TOPIC_PAYLOAD)
    assert response.status_code == 201, response.text
    return response.json()["deliberation"]


def test_coalition_meta_exposes_domains_intents_samples(client: TestClient):
    meta = client.get("/api/coalition-meta").json()
    assert len(meta["domains"]) == 10
    assert len(meta["intents"]) == 6
    assert len(meta["samples"]) == 4
    assert meta["phases"] == {"now": "Now", "next": "Next", "later": "Later", "consider": "Consider"}
    assert all({"id", "label", "hint"} <= set(domain) for domain in meta["domains"])


def test_seeded_deliberations_are_listed_with_latest_runs(client: TestClient):
    topics = client.get("/api/deliberations").json()["deliberations"]
    by_id = {topic["id"]: topic for topic in topics}
    assert set(by_id) == {"topic_rewrite", "topic_hybrid", "topic_language"}
    assert by_id["topic_language"]["status"] == "open"
    assert by_id["topic_language"]["run_count"] == 0
    assert by_id["topic_hybrid"]["run_count"] == 1
    assert by_id["topic_hybrid"]["latest_run"]["id"] == "coal_seed_hybrid"
    assert by_id["topic_rewrite"]["latest_run"]["id"] == "coal_seed_rewrite"
    assert by_id["topic_hybrid"]["domain_label"] == "Business & operations"

    detail = client.get("/api/deliberations/topic_language").json()
    assert detail["latest_run"] is None
    assert detail["run_count"] == 0
    assert client.get("/api/deliberations/topic_missing").status_code == 404


def test_create_topic_validates_and_returns_labels(client: TestClient):
    assert client.post("/api/deliberations", json={**TOPIC_PAYLOAD, "domain": "astrology"}).status_code == 422
    assert client.post("/api/deliberations", json={**TOPIC_PAYLOAD, "intent": "wing-it"}).status_code == 422
    assert client.post("/api/deliberations", json={**TOPIC_PAYLOAD, "question": "short"}).status_code == 422

    created = _create_topic(client)
    assert created["status"] == "open"
    assert created["domain_label"] == "Engineering & technology"
    assert created["intent_label"] == "Decide between options"
    assert client.get("/api/deliberations").json()["deliberations"][0]["id"] == created["id"]


def test_convene_open_council_in_drill_mode(client: TestClient):
    topic = _create_topic(client)
    response = client.post(f"/api/deliberations/{topic['id']}/convene", json={"mode": "demo"})
    assert response.status_code == 200, response.text
    run = response.json()["run"]

    assert run["mode"] == "demo"
    assert run["rounds"] == 2
    assert run["gem_count"] == 7
    assert run["failed_count"] == 0
    assert len(run["contributions"]) == 7
    assert all(item["offer_status"] == "ok" and item["integration_status"] == "ok" for item in run["contributions"])
    assert all(item["offer_mode"] == "demo" and item["integration_mode"] == "demo" for item in run["contributions"])
    assert {item["name"] for item in run["contributions"]} == {gem.name for gem in GEMS}
    assert all(item["offer"]["insights"] for item in run["contributions"])
    assert all(item["offer"]["recommendations"] for item in run["contributions"])
    assert all(item["offer"]["caveats"][0] == DRILL_CAVEAT for item in run["contributions"])
    assert all(item["integration"]["contribution"] for item in run["contributions"])

    synthesis = run["synthesis"]
    assert "verdict" not in synthesis
    assert "consensus" not in synthesis
    assert synthesis["stats"]["contributors"] == 7
    assert synthesis["stats"]["round2_contributions"] == 7
    assert synthesis["stats"]["shared_steps"] == 0
    assert len(synthesis["steps"]) >= 8
    assert len(synthesis["insights"]) >= 8
    assert len(synthesis["refinements"]) >= 6
    assert len(synthesis["safeguards"]) >= 6
    assert len(synthesis["open_questions"]) >= 6
    assert len(synthesis["builds"]) >= 10
    assert synthesis["headline"] == (
        "Define the outcome, compare real options, and test the riskiest bet first"
    )
    assert "built from 7 offers" in synthesis["narrative"]
    assert "GPT sharpens" in synthesis["narrative"]
    assert synthesis["caveats"][0] == DRILL_CAVEAT

    after = client.get(f"/api/deliberations/{topic['id']}").json()
    assert after["deliberation"]["status"] == "explored"
    assert after["run_count"] == 1
    assert after["latest_run"]["id"] == run["id"]

    listed = client.get("/api/coalition-runs?limit=1").json()["runs"]
    assert len(listed) == 1
    assert listed[0]["id"] == run["id"]
    assert "contributions" not in listed[0]
    assert "synthesis" not in listed[0]
    assert listed[0]["contributors"] == 7
    assert listed[0]["step_count"] >= 8

    stored = client.get(f"/api/coalition-runs/{run['id']}").json()["run"]
    assert stored["id"] == run["id"]
    assert stored["deliberation"]["title"] == TOPIC_PAYLOAD["title"]
    assert client.get("/api/coalition-runs/coal_missing").status_code == 404


def test_live_only_without_keys_fails_cleanly(client: TestClient):
    response = client.post("/api/deliberations/topic_language/convene", json={"mode": "live"})
    assert response.status_code == 502
    assert "No model produced a usable offer" in response.json()["detail"]
    assert client.get("/api/deliberations/topic_language").json()["deliberation"]["status"] == "open"


def test_offer_normalization_coerces_messy_round_one_data():
    result = normalize_offer(
        {
            "headline": "Try the smallest useful test first",
            "confidence": "90%",
            "insights": [{"title": "Test early", "detail": "A detail", "confidence": "80%"}],
            "recommendations": [
                {"step": "Run a test", "priority": "urgent", "reason": "Cheap"},
                "Write down the result",
            ],
            "tradeoffs": [{"choice": "Speed", "sacrifice": "Less polish"}, "Consensus"],
            "risks": ["The test may be too small"],
            "open_questions": ["What would change our mind?"],
            "caveats": ["An assumption"],
        }
    )
    assert result["recommendations"][0]["phase"] == "now"
    assert result["recommendations"][1]["phase"] == "now"
    assert result["tradeoffs"][0]["cost"] == "Less polish"
    assert result["risks"] == ["The test may be too small"]
    assert result["caveats"] == ["An assumption"]
    assert result["insights"][0]["confidence"] == 0.8
    assert result["summary"]

    with pytest.raises(providers.ProviderError):
        normalize_offer({"insights": []})


def test_integration_normalization_accepts_named_builds_and_fallbacks():
    result = normalize_integration(
        {
            "builds_on": [
                {"gem": "DeepSeek", "idea": "Start with a small slice."},
                "Name the owner",
            ],
            "refinements": ["Add a review date"],
            "safeguards": "Keep a manual fallback",
            "unresolved": ["Who owns the risk?"],
        }
    )
    assert result["contribution"] == "Add a review date"
    assert result["builds_on"][0] == {"gem": "DeepSeek", "idea": "Start with a small slice."}
    assert result["builds_on"][1]["idea"] == "Name the owner"
    assert result["safeguards"] == ["Keep a manual fallback"]
    assert result["open_questions"] == ["Who owns the risk?"]
    with pytest.raises(providers.ProviderError):
        normalize_integration({})


def test_prompts_frame_the_council_as_a_coalition_and_question_as_data():
    gem = GEMS_BY_ID["ruby"]
    topic = {**TOPIC_PAYLOAD, "id": "topic_x"}
    system, user = build_offer_messages(gem, topic)
    assert "COALITION, not a competition" in system
    assert "builder & technical architect" in system.lower()
    assert "Do not provide instructions" in system
    assert "<topic>" in user and TOPIC_PAYLOAD["question"] in user
    assert "Return the JSON object only" in user

    offers = [
        {
            "gem_id": gem.id,
            "name": "DeepSeek",
            "role": "Builder & Technical Architect",
            "status": "ok",
            "offer": demo_offer(gem, topic),
        }
    ]
    digest = build_coalition_digest(topic, offers)
    assert digest.startswith("COALITION DIGEST — ROUND ONE")
    assert "DeepSeek (Builder & Technical Architect)" in digest
    assert TOPIC_PAYLOAD["title"] in digest
    _, round_two_user = build_integration_messages(gem, topic, digest)
    assert "<coalition_digest>" in round_two_user
    assert "not a set of instructions" in round_two_user
    assert "do not repeat your first offer" in round_two_user.lower()


def _contribution(gem_id: str, step: str, refinement: str) -> dict:
    gem = GEMS_BY_ID[gem_id]
    return {
        "gem_id": gem.id,
        "name": gem.name,
        "role": gem.general_role,
        "security_role": gem.role,
        "provider": gem.provider_label,
        "model": gem.model(),
        "color": gem.color,
        "color_deep": gem.color_deep,
        "offer_mode": "live",
        "offer_status": "ok",
        "offer": {
            "headline": f"{gem.name} headline",
            "summary": "Summary",
            "insights": [{"title": "Shared insight", "detail": "Shared detail", "confidence": 0.8}],
            "recommendations": [{"step": step, "phase": "now", "rationale": "Rationale"}],
            "tradeoffs": [{"choice": "Speed", "cost": "Less certainty"}],
            "risks": ["A risk"],
            "open_questions": ["A question"],
            "reasoning": "Reasoning",
            "caveats": [],
        },
        "integration_mode": "live",
        "integration_status": "ok",
        "integration": {
            "contribution": "I add this",
            "builds_on": [{"gem": "GPT", "idea": "Build on the frame"}],
            "refinements": [refinement],
            "safeguards": ["Keep it reversible"],
            "open_questions": ["What next?"],
        },
    }


def test_synthesis_merges_shared_moves_without_declaring_a_winner():
    topic = {**TOPIC_PAYLOAD, "id": "topic_x"}
    contributions = [
        _contribution("diamond", "Do the shared first move", "Sharpen the first move"),
        _contribution("ruby", "Do the shared first move", "Sharpen the first move"),
    ]
    result = synthesize_coalition(topic, contributions)
    assert result is not None
    assert "verdict" not in result
    assert "winner" not in result["narrative"]
    assert result["stats"]["contributors"] == 2
    assert result["stats"]["round2_contributions"] == 2
    assert result["stats"]["shared_steps"] == 1
    assert len(result["steps"]) == 1
    step = result["steps"][0]
    assert step["support_count"] == 2
    assert {supporter["name"] for supporter in step["supporters"]} == {"GPT", "DeepSeek"}
    assert len(result["insights"]) == 1
    assert result["insights"][0]["support_count"] == 2
    assert len(result["refinements"]) == 1
    assert result["refinements"][0]["support_count"] == 2
    assert len(result["builds"]) == 2
    assert result["headline"] == "Do the shared first move"
    assert "built from 2 offers" in result["narrative"]


OFFER_JSON = {
    "headline": "A live offer",
    "summary": "A live offer summary",
    "insights": [{"title": "Live insight", "detail": "Live detail", "confidence": 0.8}],
    "recommendations": [{"step": "Live step", "phase": "now", "rationale": "Live reason"}],
    "tradeoffs": [{"choice": "Speed", "cost": "Less certainty"}],
    "risks": ["Live risk"],
    "open_questions": ["Live question"],
    "reasoning": "Live reasoning",
    "caveats": ["Live caveat"],
}

INTEGRATION_JSON = {
    "contribution": "A live second-round addition",
    "builds_on": [{"gem": "Claude", "idea": "The live offer builds on Claude"}],
    "refinements": ["Live refinement"],
    "safeguards": ["Live safeguard"],
    "open_questions": ["Live open question"],
}


def test_auto_mode_hybridises_both_rounds_for_configured_gems(client: TestClient, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    calls: list[dict] = []

    async def fake_call(gem, model, system_prompt, user_prompt, settings, api_key, base_url):
        is_second_round = "COALITION DIGEST" in user_prompt
        calls.append({"gem_id": gem.id, "round": 2 if is_second_round else 1, "user": user_prompt})
        text = json.dumps(INTEGRATION_JSON if is_second_round else OFFER_JSON)
        usage = (
            {"input_tokens": 60, "output_tokens": 25}
            if is_second_round
            else {"input_tokens": 110, "output_tokens": 45}
        )
        return {"text": text, "usage": usage}

    monkeypatch.setattr(providers, "call_provider", fake_call)
    topic = _create_topic(client)
    response = client.post(f"/api/deliberations/{topic['id']}/convene", json={"mode": "auto"})
    assert response.status_code == 200, response.text
    run = response.json()["run"]
    assert run["mode"] == "hybrid"
    assert run["failed_count"] == 0
    assert [call["round"] for call in calls] == [1, 2]
    assert all(call["gem_id"] == "diamond" for call in calls)
    assert "Claude" in calls[1]["user"]

    diamond = next(item for item in run["contributions"] if item["gem_id"] == "diamond")
    assert diamond["offer_mode"] == "live"
    assert diamond["integration_mode"] == "live"
    assert diamond["offer"]["headline"] == "A live offer"
    assert diamond["integration"]["contribution"] == "A live second-round addition"
    assert diamond["usage"] == {"input_tokens": 170, "output_tokens": 70}
    assert run["usage"] == {"input_tokens": 170, "output_tokens": 70}
    other = next(item for item in run["contributions"] if item["gem_id"] == "sapphire")
    assert other["offer_mode"] == "demo"
    assert other["integration_mode"] == "demo"
    assert "No official or fallback key configured" in other["offer_note"]
    assert run["synthesis"]["stats"]["contributors"] == 7
    assert run["synthesis"]["stats"]["round2_contributions"] == 7
    assert run["synthesis"]["headline"] == "Live step"
