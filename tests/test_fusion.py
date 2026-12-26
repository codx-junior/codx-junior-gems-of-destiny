from __future__ import annotations

import pytest

from app.fusion import fuse
from app.gems import GEMS_BY_ID

INCIDENT = {"id": "inc_test", "kind": "intrusion", "severity": "high", "sensitivity": "medium", "title": "Test"}


def _expert(
    gem_id: str,
    weight: float,
    verdict: str,
    confidence: float,
    *,
    severity: str = "high",
    stage: str = "Initial Access",
    findings: list | None = None,
    actions: list | None = None,
    indicators: list | None = None,
    caveats: list | None = None,
    summary: str = "Test summary",
    root_cause: str = "Test root cause",
) -> dict:
    gem = GEMS_BY_ID[gem_id]
    return {
        "gem_id": gem.id,
        "name": gem.name,
        "color": gem.color,
        "color_deep": gem.color_deep,
        "weight": weight,
        "mode": "demo",
        "status": "ok",
        "error": None,
        "note": "",
        "latency_ms": 100,
        "usage": {"input_tokens": 0, "output_tokens": 0},
        "analysis": {
            "verdict": verdict,
            "verdict_label": verdict.replace("_", " ").title(),
            "confidence": confidence,
            "severity": severity,
            "attack_stage": stage,
            "summary": summary,
            "root_cause": root_cause,
            "findings": findings or [{"title": f"{gem.name} finding", "detail": f"Detail from {gem.name}", "confidence": 0.8}],
            "indicators": indicators or [],
            "recommended_actions": actions or [{"action": f"Action from {gem.name}", "priority": "medium", "rationale": "Because"}],
            "reasoning": "Reasoning",
            "caveats": caveats or [],
        },
    }


def _routing(weights: dict[str, float]) -> dict:
    return {
        "weights": [
            {"gem_id": gem_id, "weight": weight, "fit": 0.9, "name": GEMS_BY_ID[gem_id].name, "color": GEMS_BY_ID[gem_id].color}
            for gem_id, weight in weights.items()
        ]
    }


def test_weighted_voting_beats_a_simple_headcount():
    weights = {"diamond": 0.4, "sapphire": 0.3, "ruby": 0.2, "topaz": 0.1}
    experts = [
        _expert("diamond", 0.4, "credential_phishing", 0.9, findings=[{"title": "Shared signal", "detail": "The main evidence", "confidence": 0.9}]),
        _expert("sapphire", 0.3, "credential_phishing", 0.8, findings=[{"title": "Shared signal", "detail": "A weaker supporter", "confidence": 0.7}]),
        _expert("ruby", 0.2, "malware_execution", 0.95, stage="Execution"),
        _expert("topaz", 0.1, "malware_execution", 0.6, stage="Execution"),
    ]
    result = fuse(INCIDENT, _routing(weights), experts)
    assert result is not None
    assert result["verdict"] == "credential_phishing"
    assert result["analyst_count"] == 4
    assert result["aligned_count"] == 2
    assert result["consensus"] == pytest.approx(0.7)
    weighted_confidence = 0.4 * 0.9 + 0.3 * 0.8 + 0.2 * 0.95 + 0.1 * 0.6
    assert result["weighted_confidence"] == pytest.approx(weighted_confidence, abs=0.002)
    assert result["confidence"] == pytest.approx(weighted_confidence * (0.72 + 0.28 * 0.7), abs=0.002)
    assert len(result["disagreements"]) == 2
    assert {item["gem_id"] for item in result["disagreements"]} == {"ruby", "topaz"}

    # The duplicate finding was merged and kept the strongest supporter's words.
    shared = next(item for item in result["findings"] if item["title"] == "Shared signal")
    assert shared["detail"] == "The main evidence"
    assert [supporter["gem_id"] for supporter in shared["supporters"]] == ["diamond", "sapphire"]
    assert shared["support_weight"] == pytest.approx(0.7)

    # Stage requires at least 40% of weight; two groups at 0.7 / 0.3 mean the
    # top stage still wins here because the 30% group is below the threshold.
    assert result["attack_stage"] == "Initial Access"


def test_failed_experts_are_excluded_from_denominator():
    weights = {"diamond": 0.5, "sapphire": 0.5}
    failed = _expert("sapphire", 0.5, "x", 0.5)
    failed.update({"status": "error", "analysis": None, "error": "provider unavailable"})
    result = fuse(INCIDENT, _routing(weights), [_expert("diamond", 0.5, "verdict_a", 0.8), failed])
    assert result is not None
    assert result["analyst_count"] == 1
    assert result["consensus"] == 1.0
    assert result["confidence"] == pytest.approx(0.8)
    assert result["disagreements"] == []


def test_weighted_severity_and_root_cause():
    weights = {"diamond": 0.6, "ruby": 0.4}
    result = fuse(
        INCIDENT,
        _routing(weights),
        [
            _expert("diamond", 0.6, "one", 0.8, severity="critical", root_cause="The highest-weight cause", stage="Impact"),
            _expert("ruby", 0.4, "one", 0.7, severity="high", root_cause="A lower-weight cause", stage="Impact"),
        ],
    )
    assert result is not None
    assert result["severity"] == "critical"
    assert result["attack_stage"] == "Impact"
    assert result["root_cause"] == "The highest-weight cause"
    assert result["disagreements"] == []
    assert "2 of 2 models" in result["narrative"]


def test_stage_goes_unclear_when_no_stage_has_enough_weight():
    experts = [
        _expert("diamond", 0.3, "one", 0.8, stage="Execution"),
        _expert("ruby", 0.25, "one", 0.8, stage="Impact"),
        _expert("topaz", 0.25, "one", 0.8, stage="Exfiltration"),
        _expert("sapphire", 0.2, "one", 0.8, stage="Initial Access"),
    ]
    result = fuse(INCIDENT, _routing({"diamond": 0.3, "ruby": 0.25, "topaz": 0.25, "sapphire": 0.2}), experts)
    assert result is not None
    assert result["attack_stage"] == "Unclear"


def test_no_successful_experts_means_no_fusion():
    failed = _expert("diamond", 1.0, "x", 0.5)
    failed.update({"status": "error", "analysis": None})
    assert fuse(INCIDENT, _routing({"diamond": 1.0}), [failed]) is None
