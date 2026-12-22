from __future__ import annotations

import pytest

from app.demo import demo_analysis
from app.fusion import fuse
from app.gems import GEMS
from app.routing import KINDS, route_incident


@pytest.mark.parametrize("kind", list(KINDS))
def test_every_kind_can_convene_a_complete_demo_council(kind: str):
    incident = {
        "id": "inc_test",
        "title": f"A {kind} signal",
        "kind": kind,
        "severity": "critical" if kind == "ransomware" else "high",
        "sensitivity": "high",
        "asset": "test-asset",
        "description": "Enough evidence to reason about.",
        "indicators": ["evil.example", "198.51.100.10"],
    }
    routing = route_incident(incident)
    weights = {item["gem_id"]: item["weight"] for item in routing["weights"]}
    experts = []
    for gem in GEMS:
        analysis = demo_analysis(incident, gem, weights[gem.id])
        assert analysis["findings"], gem.id
        assert analysis["recommended_actions"], gem.id
        assert analysis["indicators"], gem.id
        assert "Drill-mode output" in analysis["caveats"][0]
        experts.append(
            {
                "gem_id": gem.id,
                "name": gem.name,
                "color": gem.color,
                "color_deep": gem.color_deep,
                "weight": weights[gem.id],
                "mode": "demo",
                "status": "ok",
                "error": None,
                "note": "",
                "latency_ms": 100,
                "usage": {"input_tokens": 0, "output_tokens": 0},
                "analysis": analysis,
            }
        )
    fusion = fuse(incident, routing, experts)
    assert fusion is not None
    assert fusion["analyst_count"] == 7
    assert fusion["verdict"]
    assert 0 < fusion["consensus"] <= 1
    assert 0 < fusion["confidence"] <= 1
    assert len(fusion["disagreements"]) >= 1, "the drill engine preserves at least one dissenting view"
    assert fusion["recommended_actions"]
    assert fusion["findings"]
    assert fusion["narrative"]

