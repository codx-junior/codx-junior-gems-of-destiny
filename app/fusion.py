"""The fusion core: weighted voting, evidence merging, and disagreement capture.

This layer is deterministic. It never calls a model, so the way the council
reaches its verdict can be inspected and tested.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .gems import GEMS_BY_ID
from .text import clamp, humanize, normal_key, truncate

SEVERITY_SCALE = {"low": 1, "medium": 2, "high": 3, "critical": 4}
SEVERITY_FROM_SCALE = {1: "low", 2: "medium", 3: "high", 4: "critical"}
PRIORITY_ORDER = {"immediate": 0, "high": 1, "medium": 2, "low": 3}
INDICATOR_RANK = {"benign": 0, "unknown": 1, "suspicious": 2, "malicious": 3}


def _severity_from_average(value: float) -> str:
    if value < 1.5:
        return "low"
    if value < 2.5:
        return "medium"
    if value < 3.5:
        return "high"
    return "critical"


def fuse(
    incident: dict[str, Any],
    routing: dict[str, Any],
    experts: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Fuse the successful expert opinions into one council assessment."""
    weights = {item["gem_id"]: float(item["weight"]) for item in routing.get("weights", [])}
    successful = [e for e in experts if e.get("status") == "ok" and isinstance(e.get("analysis"), dict)]
    if not successful:
        return None
    total_weight = sum(weights.get(e["gem_id"], 0.0) for e in successful)
    if total_weight <= 0:
        return None

    votes: dict[str, float] = defaultdict(float)
    labels: dict[str, str] = {}
    for expert in successful:
        analysis = expert["analysis"]
        verdict = str(analysis.get("verdict") or "needs_investigation")
        votes[verdict] += weights.get(expert["gem_id"], 0.0)
        labels.setdefault(verdict, str(analysis.get("verdict_label") or humanize(verdict)))
    top_verdict = max(votes, key=lambda verdict: (votes[verdict], labels.get(verdict, "")))
    consensus = votes[top_verdict] / total_weight
    aligned = [e for e in successful if e["analysis"].get("verdict") == top_verdict]
    top_label = str(aligned[0]["analysis"].get("verdict_label") or humanize(top_verdict)) if aligned else humanize(top_verdict)

    weighted_confidence = sum(
        weights.get(e["gem_id"], 0.0) * clamp(e["analysis"].get("confidence"), default=0.5) for e in successful
    ) / total_weight
    confidence = clamp(weighted_confidence * (0.72 + 0.28 * consensus), default=0.5)

    weighted_severity = sum(
        weights.get(e["gem_id"], 0.0) * SEVERITY_SCALE.get(str(e["analysis"].get("severity", "medium")), 2)
        for e in successful
    ) / total_weight
    severity = _severity_from_average(weighted_severity)

    stage_weight: dict[str, float] = defaultdict(float)
    for expert in successful:
        stage = str(expert["analysis"].get("attack_stage") or "Unknown").strip() or "Unknown"
        stage_weight[stage] += weights.get(expert["gem_id"], 0.0)
    top_stage, top_stage_weight = max(stage_weight.items(), key=lambda item: item[1])
    attack_stage = top_stage if top_stage_weight / total_weight >= 0.4 else "Unclear"

    root_cause = ""
    for expert in sorted(successful, key=lambda e: weights.get(e["gem_id"], 0.0), reverse=True):
        candidate = str(expert["analysis"].get("root_cause") or "").strip()
        if candidate:
            root_cause = truncate(candidate, 1000)
            break
    if not root_cause:
        root_cause = "Not established from the supplied evidence."

    findings = _merge_findings(successful, weights)
    actions = _merge_actions(successful, weights)
    indicators = _merge_indicators(successful)
    disagreements = [
        {
            "gem_id": e["gem_id"],
            "name": e["name"],
            "color": e.get("color", "#ffffff"),
            "verdict": e["analysis"].get("verdict"),
            "verdict_label": e["analysis"].get("verdict_label") or humanize(e["analysis"].get("verdict")),
            "confidence": clamp(e["analysis"].get("confidence"), default=0.5),
            "summary": truncate(e["analysis"].get("summary"), 700),
            "weight": round(weights.get(e["gem_id"], 0.0), 4),
        }
        for e in successful
        if e["analysis"].get("verdict") != top_verdict
    ]
    disagreements.sort(key=lambda item: item["weight"], reverse=True)

    caveats: list[str] = []
    seen_caveats: set[str] = set()
    for expert in successful:
        for caveat in expert["analysis"].get("caveats") or []:
            key = normal_key(caveat)
            if key and key not in seen_caveats:
                seen_caveats.add(key)
                caveats.append(truncate(caveat, 500))
            if len(caveats) >= 8:
                break
        if len(caveats) >= 8:
            break

    agreement = [
        {
            "gem_id": e["gem_id"],
            "name": e["name"],
            "verdict": e["analysis"].get("verdict"),
            "verdict_label": e["analysis"].get("verdict_label") or humanize(e["analysis"].get("verdict")),
            "weight": round(weights.get(e["gem_id"], 0.0), 4),
            "confidence": clamp(e["analysis"].get("confidence"), default=0.5),
            "aligned": e["analysis"].get("verdict") == top_verdict,
        }
        for e in successful
    ]
    agreement.sort(key=lambda item: item["weight"], reverse=True)

    top_finding = truncate(findings[0]["detail"], 380) if findings else ""
    aligned_count = len(aligned)
    narrative_parts = [
        f"The council assesses this as {top_label.lower()} with {confidence:.0%} confidence. "
        f"{aligned_count} of {len(successful)} models align behind this verdict, representing "
        f"{consensus:.0%} of the successful routing weight."
    ]
    if top_finding:
        narrative_parts.append(top_finding)

    return {
        "verdict": top_verdict,
        "verdict_label": top_label,
        "confidence": round(confidence, 3),
        "weighted_confidence": round(weighted_confidence, 3),
        "severity": severity,
        "attack_stage": attack_stage,
        "narrative": " ".join(narrative_parts),
        "root_cause": root_cause,
        "consensus": round(consensus, 3),
        "contested": consensus < 0.6,
        "analyst_count": len(successful),
        "aligned_count": aligned_count,
        "supporting_weight": round(votes[top_verdict], 4),
        "findings": findings,
        "recommended_actions": actions,
        "indicators": indicators,
        "disagreements": disagreements,
        "agreement": agreement,
        "caveats": caveats,
    }


def _merge_findings(successful: list[dict[str, Any]], weights: dict[str, float]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for expert in successful:
        gem_id = expert["gem_id"]
        weight = weights.get(gem_id, 0.0)
        for finding in expert["analysis"].get("findings") or []:
            title = truncate(finding.get("title") or "Finding", 160, "Finding")
            detail = truncate(finding.get("detail"), 2000)
            if not detail:
                continue
            key = normal_key(title) or detail.casefold()[:80]
            confidence = clamp(finding.get("confidence"), default=0.6)
            if key not in merged:
                merged[key] = {
                    "title": title,
                    "detail": detail,
                    "confidence": confidence,
                    "supporters": [],
                    "_ids": set(),
                    "support_weight": 0.0,
                    "_best_weight": -1.0,
                }
            record = merged[key]
            if gem_id not in record["_ids"]:
                record["_ids"].add(gem_id)
                record["supporters"].append(
                    {
                        "gem_id": gem_id,
                        "name": expert["name"],
                        "color": expert.get("color", "#ffffff"),
                    }
                )
                record["support_weight"] += weight
            record["confidence"] = max(record["confidence"], confidence)
            # Keep the strongest supporter's wording for the merged finding.
            if weight > record["_best_weight"]:
                record["detail"] = detail
                record["title"] = title
                record["_best_weight"] = weight
    result = list(merged.values())
    result.sort(key=lambda item: item["support_weight"] * item["confidence"], reverse=True)
    for item in result:
        item.pop("_ids", None)
        item.pop("_best_weight", None)
        item["support_weight"] = round(item["support_weight"], 4)
        item["confidence"] = round(item["confidence"], 3)
    return result[:10]


def _merge_actions(successful: list[dict[str, Any]], weights: dict[str, float]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for expert in successful:
        gem_id = expert["gem_id"]
        weight = weights.get(gem_id, 0.0)
        for action in expert["analysis"].get("recommended_actions") or []:
            text = truncate(action.get("action"), 300)
            if not text:
                continue
            key = normal_key(text) or text.casefold()[:80]
            priority = str(action.get("priority") or "medium").lower()
            if priority not in PRIORITY_ORDER:
                priority = "medium"
            if key not in merged:
                merged[key] = {
                    "action": text,
                    "priority": priority,
                    "rationale": truncate(action.get("rationale"), 600),
                    "supporters": [],
                    "_ids": set(),
                    "support_weight": 0.0,
                    "_best_weight": -1.0,
                }
            record = merged[key]
            if PRIORITY_ORDER[priority] < PRIORITY_ORDER[record["priority"]]:
                record["priority"] = priority
            if gem_id not in record["_ids"]:
                record["_ids"].add(gem_id)
                record["supporters"].append(
                    {
                        "gem_id": gem_id,
                        "name": expert["name"],
                        "color": expert.get("color", "#ffffff"),
                    }
                )
                record["support_weight"] += weight
            if weight > record["_best_weight"] and truncate(action.get("rationale"), 600):
                record["rationale"] = truncate(action.get("rationale"), 600)
                record["_best_weight"] = weight
    result = list(merged.values())
    result.sort(key=lambda item: (PRIORITY_ORDER[item["priority"]], -item["support_weight"]))
    for item in result:
        item.pop("_ids", None)
        item.pop("_best_weight", None)
        item["support_weight"] = round(item["support_weight"], 4)
    return result[:10]


def _merge_indicators(successful: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for expert in successful:
        for indicator in expert["analysis"].get("indicators") or []:
            value = truncate(indicator.get("value"), 300)
            if not value:
                continue
            ind_type = str(indicator.get("type") or "other")
            key = f"{ind_type}:{value.casefold()}"
            verdict = str(indicator.get("verdict") or "unknown").lower()
            if verdict not in INDICATOR_RANK:
                verdict = "unknown"
            if key not in merged:
                merged[key] = {
                    "type": ind_type,
                    "value": value,
                    "verdict": verdict,
                    "supporters": [],
                    "_ids": set(),
                }
            record = merged[key]
            if INDICATOR_RANK[verdict] > INDICATOR_RANK[record["verdict"]]:
                record["verdict"] = verdict
            gem_id = expert["gem_id"]
            if gem_id not in record["_ids"]:
                record["_ids"].add(gem_id)
                record["supporters"].append(expert["name"])
    result = list(merged.values())
    for item in result:
        item.pop("_ids", None)
    return result[:30]


def summary_for_run(run: dict[str, Any]) -> dict[str, Any]:
    """Compact run representation for list endpoints."""
    fusion = run.get("fusion") or {}
    return {
        "id": run.get("id"),
        "incident_id": run.get("incident_id"),
        "incident_title": (run.get("incident") or {}).get("title"),
        "incident_kind": (run.get("incident") or {}).get("kind"),
        "kind_label": (run.get("routing") or {}).get("kind_label"),
        "severity": fusion.get("severity"),
        "mode": run.get("mode"),
        "status": run.get("status"),
        "created_at": run.get("created_at"),
        "duration_ms": run.get("duration_ms"),
        "verdict": fusion.get("verdict"),
        "verdict_label": fusion.get("verdict_label"),
        "confidence": fusion.get("confidence"),
        "consensus": fusion.get("consensus"),
        "analyst_count": fusion.get("analyst_count"),
        "action_count": len(fusion.get("recommended_actions") or []),
    }


def gem_meta(gem_id: str) -> dict[str, Any]:
    gem = GEMS_BY_ID[gem_id]
    return {"id": gem.id, "name": gem.name, "role": gem.role, "color": gem.color}
