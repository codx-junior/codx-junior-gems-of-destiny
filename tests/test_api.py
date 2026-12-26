from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.gems import GEMS


def test_health_and_gems(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["gem_count"] == 7

    gems = client.get("/api/gems")
    assert gems.status_code == 200
    body = gems.json()
    assert len(body["gems"]) == 7
    assert {gem["id"] for gem in body["gems"]} == {gem.id for gem in GEMS}
    assert all(gem["general_role"] and gem["general_specialty"] for gem in body["gems"])
    assert not any(gem["configured"] for gem in body["gems"])
    assert body["live_ready"] is False
    assert "api_key_env" in body["gems"][0]


def test_seeded_overview_and_history(client: TestClient):
    overview = client.get("/api/overview").json()
    stats = overview["stats"]
    assert stats["total_incidents"] == 6
    assert stats["active_incidents"] == 5
    assert stats["critical_incidents"] == 1
    assert stats["council_runs"] == 3
    assert stats["deliberation_topics"] == 3
    assert stats["open_deliberations"] == 1
    assert stats["coalition_runs"] == 2
    assert 0.7 < stats["avg_consensus"] < 1.0
    assert stats["live_gems"] == 0
    assert len(overview["recent_runs"]) == 3
    assert overview["recent_runs"][0]["id"] == "run_seed_exfil"
    assert overview["live_ready"] is False
    assert len(overview["active_incidents"]) == 5
    assert overview["active_incidents"][0]["severity"] == "critical"
    assert [item["id"] for item in overview["recent_deliberations"]] == ["coal_seed_hybrid", "coal_seed_rewrite"]
    assert overview["latest_plan"]


def test_incident_list_detail_and_latest_run(client: TestClient):
    incidents = client.get("/api/incidents").json()["incidents"]
    assert len(incidents) == 6
    assert {item["status"] for item in incidents} >= {"open", "triaging", "contained"}

    detail = client.get("/api/incidents/inc_seed_phish").json()
    assert detail["incident"]["title"] == "Finance mailbox steering fraud"
    assert detail["run_count"] == 1
    assert detail["latest_run"]["id"] == "run_seed_phish"

    missing = client.get("/api/incidents/inc_missing")
    assert missing.status_code == 404


def test_create_incident_validates_and_normalises(client: TestClient):
    invalid = client.post(
        "/api/incidents",
        json={"title": "Hi", "kind": "phishing", "description": "too short"},
    )
    assert invalid.status_code == 422

    bad_kind = client.post(
        "/api/incidents",
        json={"title": "Aliens", "kind": "alien", "description": "A long enough description."},
    )
    assert bad_kind.status_code == 422

    too_many = client.post(
        "/api/incidents",
        json={
            "title": "Many indicators",
            "kind": "other",
            "description": "A long enough description.",
            "indicators": [f"198.51.100.{index}" for index in range(31)],
        },
    )
    assert too_many.status_code == 422

    created = client.post(
        "/api/incidents",
        json={
            "title": "  New suspicious sign-in  ",
            "kind": "intrusion",
            "severity": "high",
            "sensitivity": "high",
            "asset": "  idp-01  ",
            "description": "  A user signed in from an unusual location and a new MFA method was added.  ",
            "indicators": [" 198.51.100.20 ", "198.51.100.20", "", "evil.example"],
        },
    )
    assert created.status_code == 201, created.text
    incident = created.json()["incident"]
    assert incident["title"] == "New suspicious sign-in"
    assert incident["asset"] == "idp-01"
    assert incident["status"] == "open"
    assert incident["indicators"] == ["198.51.100.20", "evil.example"]
    assert incident["kind_label"] == "Network intrusion"

    assert client.get("/api/incidents").json()["incidents"][0]["id"] == incident["id"]
    assert client.get("/api/overview").json()["stats"]["active_incidents"] == 6


def test_update_incident_status(client: TestClient):
    updated = client.patch("/api/incidents/inc_seed_ransomware", json={"status": "contained"})
    assert updated.status_code == 200
    assert updated.json()["incident"]["status"] == "contained"
    assert client.get("/api/incidents/inc_seed_ransomware").json()["incident"]["status"] == "contained"

    bad = client.patch("/api/incidents/inc_seed_ransomware", json={"status": "exploded"})
    assert bad.status_code == 422
    assert client.patch("/api/incidents/inc_missing", json={"status": "closed"}).status_code == 404


def test_convene_council_in_drill_mode(client: TestClient):
    before = client.get("/api/incidents/inc_seed_ransomware").json()["incident"]
    assert before["status"] == "open"

    response = client.post("/api/incidents/inc_seed_ransomware/analyze", json={"mode": "demo"})
    assert response.status_code == 200, response.text
    run = response.json()["run"]

    assert run["mode"] == "demo"
    assert run["status"] == "complete"
    assert run["failed_count"] == 0
    assert run["gem_count"] == 7
    assert len(run["experts"]) == 7
    assert all(expert["status"] == "ok" and expert["mode"] == "demo" for expert in run["experts"])
    assert all(expert["analysis"]["findings"] for expert in run["experts"])
    assert all("Drill-mode output" in expert["analysis"]["caveats"][0] for expert in run["experts"])

    fusion = run["fusion"]
    assert fusion["verdict"] == "ransomware_staging"
    assert fusion["verdict_label"] == "Ransomware staging and encryption"
    assert fusion["severity"] == "critical"
    assert fusion["analyst_count"] == 7
    assert fusion["aligned_count"] == 6
    assert fusion["consensus"] > 0.7
    assert 0 < fusion["confidence"] < 1
    assert len(fusion["disagreements"]) == 1
    assert fusion["disagreements"][0]["gem_id"] == "amethyst"
    assert len(fusion["recommended_actions"]) >= 4
    assert len(fusion["findings"]) >= 5
    assert "the council assesses this as" in fusion["narrative"].lower()

    assert run["routing"]["kind"] == "ransomware"
    assert len(run["routing"]["weights"]) == 7
    assert sum(item["weight"] for item in run["routing"]["weights"]) == pytest.approx(1.0, abs=0.002)

    after = client.get("/api/incidents/inc_seed_ransomware").json()["incident"]
    assert after["status"] == "triaging"
    assert client.get("/api/incidents/inc_seed_ransomware").json()["run_count"] == 1
    assert client.get(f"/api/runs/{run['id']}").json()["run"]["id"] == run["id"]
    assert client.get("/api/runs").json()["runs"][0]["id"] == run["id"]


def test_live_only_without_keys_fails_cleanly(client: TestClient):
    response = client.post("/api/incidents/inc_seed_phish/analyze", json={"mode": "live"})
    assert response.status_code == 502
    assert "No model produced a usable analysis" in response.json()["detail"]
    assert client.get("/api/incidents/inc_seed_phish").json()["incident"]["status"] == "triaging"


def test_analyze_missing_incident(client: TestClient):
    assert client.post("/api/incidents/inc_missing/analyze", json={"mode": "demo"}).status_code == 404


def test_runs_are_listed_without_expert_payloads(client: TestClient):
    runs = client.get("/api/runs?limit=2").json()["runs"]
    assert len(runs) == 2
    assert runs[0]["id"] == "run_seed_exfil"
    assert "experts" not in runs[0]
    assert "fusion" not in runs[0]
    assert runs[0]["verdict_label"] == "Data exfiltration"
    assert runs[0]["mode"] == "demo"
    assert client.get("/api/runs/run_missing").status_code == 404


def test_samples_are_available(client: TestClient):
    samples = client.get("/api/samples").json()["samples"]
    assert len(samples) == 4
    assert all({"title", "kind", "description", "indicators", "label"} <= set(sample) for sample in samples)


def test_gems_endpoint_never_returns_key_material(client: TestClient, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "super-secret-test-value")
    response = client.get("/api/gems")
    assert response.status_code == 200
    body = response.json()
    assert "super-secret-test-value" not in response.text
    sapphire = next(gem for gem in body["gems"] if gem["id"] == "sapphire")
    assert sapphire["configured"] is True
    assert sum(1 for gem in body["gems"] if gem["configured"]) == 1


def test_static_app_and_security_headers(client: TestClient):
    page = client.get("/")
    assert page.status_code == 200
    assert "Infinity" in page.text
    assert "codx-junior" in page.text
    assert 'data-theme-toggle' in page.text
    assert 'src="theme.js"' in page.text
    csp = page.headers["content-security-policy"]
    assert "script-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert page.headers["x-content-type-options"] == "nosniff"
    assert page.headers["referrer-policy"] == "no-referrer"

    script = client.get("/app.js")
    assert script.status_code == 200
    assert "Convene the council" in script.text
    assert client.get("/favicon.svg").status_code == 200
    theme = client.get("/theme.js")
    assert theme.status_code == 200
    assert "infinity-theme" in theme.text
    assert "prefers-color-scheme" in theme.text
    assert client.get("/fonts/inter-latin.woff2").status_code == 200
    api_headers = client.get("/api/health").headers
    assert api_headers["cache-control"] == "no-store"
