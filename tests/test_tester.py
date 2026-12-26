from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from app.config import Settings
from app.gems import GEMS
from app.tester import TESTER_SAMPLES, _deterministic_checks, _PageParser, collect_evidence, synthesize_review


def _create_target(client: TestClient, **overrides):
    payload = {
        "title": "Customer portal review",
        "kind": "app",
        "target": "",
        "scope": "all",
        "description": "Review the customer portal for defensive security, quality, and improvement opportunities.",
        "source": "Paste of a small login flow.",
        "fetch": False,
    }
    payload.update(overrides)
    return client.post("/api/tester/targets", json=payload)


def test_tester_meta_lists_kinds_scopes_and_samples(client: TestClient):
    body = client.get("/api/tester/meta").json()
    assert {item["id"] for item in body["kinds"]} == {"repo", "website", "app", "other"}
    assert {item["id"] for item in body["scopes"]} == {"security", "quality", "improvements", "all"}
    assert len(body["samples"]) == len(TESTER_SAMPLES)


def test_tester_review_in_drill_mode_returns_merged_report(client: TestClient):
    created = _create_target(client)
    assert created.status_code == 201, created.text
    target = created.json()["target"]

    reviewed = client.post(f"/api/tester/targets/{target['id']}/review", json={"mode": "demo"})
    assert reviewed.status_code == 200, reviewed.text
    run = reviewed.json()["run"]
    assert run["mode"] == "demo"
    assert run["model_count"] == len(GEMS)
    assert len(run["contributions"]) == len(GEMS)
    assert run["evidence"]["fetched"] is False
    synthesis = run["synthesis"]
    assert synthesis["headline"]
    assert synthesis["stats"]["reviewers"] == len(GEMS)
    assert synthesis["stats"]["findings"] >= 1
    first = synthesis["findings"][0]
    assert first["supporters"]
    assert first["support_count"] == len(first["supporters"])
    assert synthesis["tests"]

    listed = client.get("/api/tester/targets").json()["targets"]
    assert listed[0]["run_count"] == 1
    assert listed[0]["latest_run"]["id"] == run["id"]
    assert listed[0]["status"] == "reviewed"

    fetched = client.get(f"/api/tester/runs/{run['id']}").json()["run"]
    assert fetched["target"]["title"] == "Customer portal review"
    assert client.get("/api/tester/runs").json()["runs"][0]["id"] == run["id"]


def test_tester_target_validation_and_missing_records(client: TestClient):
    assert client.post("/api/tester/targets", json={"title": "x", "description": "short"}).status_code == 422
    assert client.post("/api/tester/targets", json={
        "title": "Bad kind", "kind": "spaceship", "description": "A long enough description.",
    }).status_code == 422
    assert client.get("/api/tester/targets/target_missing").status_code == 404
    assert client.get("/api/tester/runs/test_missing").status_code == 404
    assert client.post("/api/tester/targets/target_missing/review", json={"mode": "demo"}).status_code == 404


def test_tester_refuses_to_fetch_loopback_and_private_addresses(tmp_path):
    settings = Settings(data_dir=tmp_path, demo_delay_ms=0)
    target = {
        "title": "Local",
        "kind": "website",
        "target": "http://127.0.0.1:8080/admin",
        "description": "A long enough description.",
        "source": "",
        "fetch": True,
    }
    evidence = asyncio.run(collect_evidence(target, settings))
    assert evidence["fetched"] is False
    assert "public" in evidence["error"].lower() or "private" in evidence["error"].lower()

    private = {**target, "target": "http://10.0.0.5/"}
    evidence = asyncio.run(collect_evidence(private, settings))
    assert evidence["fetched"] is False


def test_deterministic_checks_find_headers_and_accessibility_gaps():
    parser = _PageParser()
    parser.feed('<html><head><title>Demo</title></head><body><img src="/a.png"><form><input /></form></body></html>')
    checks = _deterministic_checks("https://example.com", {"x-content-type-options": "nosniff"}, parser)
    assert "Content-Security-Policy" in checks["missing_security_headers"]
    assert "X-Content-Type-Options" not in checks["missing_security_headers"]
    assert checks["images"] == 1
    assert checks["images_without_alt"] == 1
    assert checks["forms"] == 1
    assert checks["form_inputs"] == 1


def test_new_custom_model_is_included_in_tester_reviews(admin_client: TestClient):
    admin_client.post(
        "/api/admin/models",
        json={"name": "Nova", "provider": "deepseek", "model": "deepseek-chat", "lens": "code"},
    )
    target = _create_target(admin_client).json()["target"]
    run = admin_client.post(f"/api/tester/targets/{target['id']}/review", json={"mode": "demo"}).json()["run"]
    assert run["model_count"] == len(GEMS) + 1
    assert any(item["name"] == "Nova" for item in run["contributions"])


def test_synthesis_merges_duplicate_findings_and_keeps_supporters():
    contributions = [
        {
            "gem_id": "a",
            "name": "Alpha",
            "status": "ok",
            "review": {
                "findings": [
                    {"category": "security", "title": "Missing CSP", "detail": "No policy", "severity": "medium"},
                ],
                "tests": [],
                "improvements": [],
                "caveats": [],
            },
        },
        {
            "gem_id": "b",
            "name": "Beta",
            "status": "ok",
            "review": {
                "findings": [
                    {"category": "security", "title": "missing csp", "detail": "No policy", "severity": "high"},
                ],
                "tests": [],
                "improvements": [],
                "caveats": [],
            },
        },
    ]
    synthesis = synthesize_review({"kind": "app", "scope": "all"}, contributions, {"fetched": False})
    assert len(synthesis["findings"]) == 1
    finding = synthesis["findings"][0]
    assert finding["severity"] == "high"
    assert {item["gem_id"] for item in finding["supporters"]} == {"a", "b"}
