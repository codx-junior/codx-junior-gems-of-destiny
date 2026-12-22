"""API input validation and the structured expert-analysis contract."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

IncidentKind = Literal[
    "phishing",
    "malware",
    "ransomware",
    "intrusion",
    "data-exfiltration",
    "vulnerability",
    "supply-chain",
    "insider",
    "ddos",
    "other",
]
Severity = Literal["low", "medium", "high", "critical"]
Sensitivity = Literal["low", "medium", "high"]
Status = Literal["open", "triaging", "contained", "closed"]
Mode = Literal["auto", "demo", "live"]


class IncidentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    title: str = Field(min_length=3, max_length=140)
    kind: IncidentKind = "other"
    severity: Severity = "medium"
    sensitivity: Sensitivity = "medium"
    asset: str = Field(default="", max_length=140)
    description: str = Field(min_length=12, max_length=6000)
    indicators: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("indicators")
    @classmethod
    def clean_indicators(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for value in values:
            item = value.strip()
            if not item:
                continue
            key = item.casefold()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(item[:300])
        return cleaned


class IncidentUpdate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: Status


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: Mode = "auto"


class Finding(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = "Untitled finding"
    detail: str = ""
    confidence: float = 0.6


class IndicatorFinding(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    type: str = "other"
    value: str = ""
    verdict: str = "unknown"


class RecommendedAction(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    action: str = ""
    priority: Literal["immediate", "high", "medium", "low"] = "medium"
    rationale: str = ""


class ExpertOut(BaseModel):
    """Validated shape returned by a gem. Constructed through ``parse_analysis``
    so untrusted model output is normalised before it reaches this model."""

    model_config = ConfigDict(extra="ignore")

    verdict: str
    verdict_label: str = ""
    confidence: float = 0.5
    severity: Severity = "medium"
    attack_stage: str = "Unknown"
    summary: str = ""
    root_cause: str = ""
    findings: list[Finding] = Field(default_factory=list)
    indicators: list[IndicatorFinding] = Field(default_factory=list)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)
    reasoning: str = ""
    caveats: list[str] = Field(default_factory=list)
