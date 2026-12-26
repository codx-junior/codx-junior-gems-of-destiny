"""The MoE gate: route an incident profile across the security lenses.

The gate never removes an expert. It computes a soft mixture: every model keeps a
baseline voice, while the lenses the signal needs most carry more weight.
"""

from __future__ import annotations

from typing import Any

from .gems import CAPABILITIES, CAPABILITY_LABELS, GEMS, Gem

KINDS: dict[str, dict[str, Any]] = {
    "phishing": {
        "label": "Phishing / BEC",
        "profile": {
            "strategy": 0.9,
            "ir": 0.85,
            "osint": 0.95,
            "code": 0.4,
            "network": 0.55,
            "adversary": 0.75,
            "privacy": 0.5,
        },
    },
    "malware": {
        "label": "Malware",
        "profile": {
            "strategy": 0.8,
            "ir": 0.9,
            "osint": 0.5,
            "code": 1.0,
            "network": 0.7,
            "adversary": 0.85,
            "privacy": 0.5,
        },
    },
    "ransomware": {
        "label": "Ransomware",
        "profile": {
            "strategy": 0.85,
            "ir": 1.0,
            "osint": 0.45,
            "code": 0.65,
            "network": 0.8,
            "adversary": 0.7,
            "privacy": 0.55,
        },
    },
    "intrusion": {
        "label": "Network intrusion",
        "profile": {
            "strategy": 0.8,
            "ir": 1.0,
            "osint": 0.5,
            "code": 0.6,
            "network": 1.0,
            "adversary": 0.95,
            "privacy": 0.4,
        },
    },
    "data-exfiltration": {
        "label": "Data exfiltration",
        "profile": {
            "strategy": 0.8,
            "ir": 0.9,
            "osint": 0.6,
            "code": 0.5,
            "network": 0.95,
            "adversary": 0.7,
            "privacy": 1.0,
        },
    },
    "vulnerability": {
        "label": "Critical vulnerability",
        "profile": {
            "strategy": 0.75,
            "ir": 0.7,
            "osint": 0.75,
            "code": 1.0,
            "network": 0.5,
            "adversary": 0.9,
            "privacy": 0.35,
        },
    },
    "supply-chain": {
        "label": "Supply chain",
        "profile": {
            "strategy": 0.8,
            "ir": 0.8,
            "osint": 1.0,
            "code": 0.9,
            "network": 0.5,
            "adversary": 0.75,
            "privacy": 0.5,
        },
    },
    "insider": {
        "label": "Insider threat",
        "profile": {
            "strategy": 0.8,
            "ir": 0.9,
            "osint": 0.5,
            "code": 0.45,
            "network": 0.75,
            "adversary": 0.7,
            "privacy": 1.0,
        },
    },
    "ddos": {
        "label": "Denial of service",
        "profile": {
            "strategy": 0.65,
            "ir": 0.85,
            "osint": 0.55,
            "code": 0.3,
            "network": 1.0,
            "adversary": 0.6,
            "privacy": 0.3,
        },
    },
    "other": {
        "label": "Unclassified signal",
        "profile": {capability: 0.7 for capability in CAPABILITIES},
    },
}

KIND_IDS: tuple[str, ...] = tuple(KINDS)
SEVERITIES: tuple[str, ...] = ("low", "medium", "high", "critical")
SENSITIVITIES: tuple[str, ...] = ("low", "medium", "high")

_SENSITIVITY_VALUE = {"low": 0.15, "medium": 0.55, "high": 1.0}
_SEVERITY_VALUE = {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}


def _fit(gem: Gem, profile: dict[str, float]) -> float:
    total = sum(profile.values()) or 1.0
    return sum(profile[capability] * gem.capabilities[capability] for capability in CAPABILITIES) / total


def route_incident(
    incident: dict[str, Any],
    models: list[Gem] | tuple[Gem, ...] | None = None,
) -> dict[str, Any]:
    """Return the soft routing weights for one incident."""
    models = list(GEMS) if models is None else list(models)
    kind = incident.get("kind") if incident.get("kind") in KINDS else "other"
    sensitivity = incident.get("sensitivity") if incident.get("sensitivity") in SENSITIVITIES else "medium"
    severity = incident.get("severity") if incident.get("severity") in SEVERITIES else "medium"
    profile = KINDS[kind]["profile"]
    sensitivity_value = _SENSITIVITY_VALUE[sensitivity]
    severity_value = _SEVERITY_VALUE[severity]

    raw: dict[str, float] = {}
    for gem in models:
        fit_score = _fit(gem, profile)
        own_fit = profile[gem.lens] * gem.capabilities[gem.lens]
        # A small baseline keeps every model in the mixture. The model's own lens is
        # squared so a network incident genuinely leans on the network gem; the
        # general fit term still lets surprising cross-lens insight count.
        # Sensitive data lifts the privacy lens, and critical incidents lift
        # the response lens.
        raw[gem.id] = (
            0.06
            + 1.15 * (own_fit**2)
            + 0.32 * fit_score
            + sensitivity_value * 0.26 * gem.capabilities["privacy"] * profile["privacy"]
            + severity_value * 0.14 * (gem.capabilities["ir"] ** 2) * profile["ir"]
        )
    total = sum(raw.values())

    scored: list[dict[str, Any]] = []
    for gem in models:
        matched = gem.lens
        fit_score = _fit(gem, profile)
        own_fit = profile[gem.lens] * gem.capabilities[gem.lens]
        scored.append(
            {
                "gem_id": gem.id,
                "name": gem.name,
                "color": gem.color,
                "role": gem.role,
                "provider": gem.provider,
                "weight": round(raw[gem.id] / total, 4),
                "fit": round(min(1.0, 0.65 * own_fit + 0.35 * fit_score), 3),
                "color_deep": gem.color_deep,
                "matched_capability": matched,
                "matched_capability_label": CAPABILITY_LABELS[matched],
                "reason": (
                    f"{KINDS[kind]['label']} signals lean on {CAPABILITY_LABELS[matched].lower()}; "
                    f"{gem.name} covers it as {gem.role.lower()}."
                ),
            }
        )
    scored.sort(key=lambda item: item["weight"], reverse=True)

    return {
        "kind": kind,
        "kind_label": KINDS[kind]["label"],
        "severity": severity,
        "sensitivity": sensitivity,
        "mixture": f"Soft mixture — all {len(models)} models respond; weights decide influence.",
        "profile": {capability: profile[capability] for capability in CAPABILITIES},
        "profile_labels": {capability: CAPABILITY_LABELS[capability] for capability in CAPABILITIES},
        "weights": scored,
    }


def simulate_demo_incident(incident: dict[str, Any]) -> dict[str, Any]:
    """The gate itself is deterministic and never calls a model, so the demo
    run uses the same routing as a live one."""
    return route_incident(incident)
