from __future__ import annotations

import pytest

from app.gems import GEMS
from app.routing import route_incident


def _weights(incident: dict) -> dict[str, float]:
    routing = route_incident(incident)
    return {item["gem_id"]: item["weight"] for item in routing["weights"]}


def test_soft_mixture_keeps_every_gem_in_the_council():
    routing = route_incident({"kind": "phishing", "severity": "high", "sensitivity": "high"})
    weights = routing["weights"]
    assert {item["gem_id"] for item in weights} == {gem.id for gem in GEMS}
    assert all(item["weight"] > 0 for item in weights)
    assert sum(item["weight"] for item in weights) == pytest.approx(1.0, abs=0.002)
    assert [item["weight"] for item in weights] == sorted((item["weight"] for item in weights), reverse=True)
    assert routing["mixture"].startswith("Soft mixture")
    assert len(routing["profile"]) == 7


@pytest.mark.parametrize(
    ("kind", "leader"),
    [
        ("phishing", "emerald"),
        ("ransomware", "sapphire"),
        ("vulnerability", "ruby"),
        ("supply-chain", "emerald"),
        ("insider", "opal"),
        ("ddos", "topaz"),
    ],
)
def test_the_owning_lens_leads_its_signal(kind: str, leader: str):
    weights = _weights({"kind": kind, "severity": "high", "sensitivity": "high"})
    assert max(weights, key=weights.get) == leader


def test_sensitive_data_lifts_the_privacy_lens():
    low = _weights({"kind": "data-exfiltration", "severity": "high", "sensitivity": "low"})
    high = _weights({"kind": "data-exfiltration", "severity": "high", "sensitivity": "high"})
    assert high["opal"] > low["opal"]


def test_critical_incidents_lift_the_response_lens():
    low = _weights({"kind": "ransomware", "severity": "low", "sensitivity": "medium"})
    critical = _weights({"kind": "ransomware", "severity": "critical", "sensitivity": "medium"})
    assert critical["sapphire"] > low["sapphire"]


def test_routing_explains_the_match_for_each_gem():
    routing = route_incident({"kind": "ddos", "severity": "critical", "sensitivity": "low"})
    topaz = next(item for item in routing["weights"] if item["gem_id"] == "topaz")
    assert topaz["matched_capability"] == "network"
    assert topaz["matched_capability_label"] == "Network forensics"
    assert "Mistral" in topaz["reason"]
    assert topaz["fit"] >= 0.85
    assert topaz["color"].startswith("#")
