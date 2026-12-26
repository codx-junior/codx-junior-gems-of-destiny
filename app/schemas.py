"""API input validation and the structured expert-analysis contract."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .coalition_constants import DOMAINS, INTENTS
from .gems import CAPABILITIES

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


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=400)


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


class ModelCreate(BaseModel):
    """Administrator-supplied definition for an additional council model."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    id: str = Field(default="", max_length=48)
    name: str = Field(min_length=2, max_length=80)
    provider: str = Field(min_length=2, max_length=32)
    model: str = Field(min_length=1, max_length=160)
    lens: str = "strategy"
    role: str = Field(default="", max_length=120)
    specialty: str = Field(default="", max_length=300)
    tagline: str = Field(default="", max_length=300)
    general_role: str = Field(default="", max_length=120)
    general_specialty: str = Field(default="", max_length=300)
    general_tagline: str = Field(default="", max_length=300)

    @field_validator("lens")
    @classmethod
    def known_lens(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in CAPABILITIES:
            raise ValueError("unknown lens")
        return value

    @field_validator("id")
    @classmethod
    def known_id(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned and not cleaned.replace("-", "").replace("_", "").isalnum():
            raise ValueError("id may only contain letters, numbers, hyphens and underscores")
        return cleaned


class ModelUpdate(ModelCreate):
    """Same fields as ModelCreate; ``name`` is the only required one."""

    provider: str = Field(default="", max_length=32)
    model: str = Field(default="", max_length=160)

    @field_validator("name")
    @classmethod
    def name_optional(cls, value: str) -> str:
        return value


class ProviderCreate(BaseModel):
    """Administrator-supplied provider definition.

    A provider is enough to route a model: label, wire protocol, base URL, and
    the environment variable that can supply its key. The provider id is
    generated from the label when omitted.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    id: str = Field(default="", max_length=48)
    label: str = Field(min_length=2, max_length=80)
    protocol: Literal["openai", "anthropic", "gemini"] = "openai"
    base_url: str = Field(min_length=8, max_length=500)
    key_env: str = Field(default="", max_length=64)
    icon: str = Field(default="generic", max_length=32)

    @field_validator("id")
    @classmethod
    def known_id(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned and not cleaned.replace("-", "").replace("_", "").isalnum():
            raise ValueError("id may only contain letters, numbers, hyphens and underscores")
        return cleaned

    @field_validator("base_url")
    @classmethod
    def http_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        return cleaned

    @field_validator("key_env")
    @classmethod
    def env_name(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if cleaned and not cleaned.replace("_", "").isalnum():
            raise ValueError("key_env may only contain letters, numbers and underscores")
        if cleaned and cleaned[0].isdigit():
            raise ValueError("key_env must start with a letter")
        return cleaned

    @field_validator("icon")
    @classmethod
    def icon_name(cls, value: str) -> str:
        cleaned = value.strip().lower() or "generic"
        if not cleaned.replace("-", "").replace("_", "").isalnum():
            raise ValueError("icon may only contain letters, numbers, hyphens and underscores")
        return cleaned


class ProviderUpdate(ProviderCreate):
    """Same fields as ProviderCreate; every field is optional."""

    label: str = Field(default="", max_length=80)
    base_url: str = Field(default="", max_length=500)

    @field_validator("base_url")
    @classmethod
    def http_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if cleaned and not cleaned.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        return cleaned


class TesterTargetCreate(BaseModel):
    """A repo, website, app, or other artifact for the tester to review."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    title: str = Field(min_length=3, max_length=160)
    kind: Literal["repo", "website", "app", "other"] = "app"
    target: str = Field(default="", max_length=500)
    scope: Literal["security", "quality", "improvements", "all"] = "all"
    description: str = Field(min_length=12, max_length=6000)
    source: str = Field(default="", max_length=20000)
    fetch: bool = True


class DeliberationCreate(BaseModel):
    """An open question for the coalition, not a security incident."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    title: str = Field(min_length=3, max_length=160)
    domain: str = "other"
    intent: str = "decide"
    question: str = Field(min_length=12, max_length=6000)
    context: str = Field(default="", max_length=4000)

    @field_validator("domain")
    @classmethod
    def known_domain(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in DOMAINS:
            raise ValueError("unknown topic domain")
        return value

    @field_validator("intent")
    @classmethod
    def known_intent(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in INTENTS:
            raise ValueError("unknown topic intent")
        return value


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
    """Validated shape returned by a model. Constructed through ``parse_analysis``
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


class CoalitionInsight(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = "Insight"
    detail: str = ""
    confidence: float = 0.6


class CoalitionStep(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    step: str = ""
    phase: Literal["now", "next", "later", "consider"] = "now"
    rationale: str = ""


class CoalitionTradeoff(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    choice: str = ""
    cost: str = ""


class CoalitionOffer(BaseModel):
    """Round-one contribution: a model's best independent offer to the coalition."""

    model_config = ConfigDict(extra="ignore")

    headline: str
    summary: str = ""
    insights: list[CoalitionInsight] = Field(default_factory=list)
    recommendations: list[CoalitionStep] = Field(default_factory=list)
    tradeoffs: list[CoalitionTradeoff] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    reasoning: str = ""
    caveats: list[str] = Field(default_factory=list)


class CoalitionBuild(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    gem: str = ""
    idea: str = ""


class CoalitionIntegration(BaseModel):
    """Round-two contribution: what the gem adds after reading the whole council."""

    model_config = ConfigDict(extra="ignore")

    contribution: str
    builds_on: list[CoalitionBuild] = Field(default_factory=list)
    refinements: list[str] = Field(default_factory=list)
    safeguards: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
