"""The built-in models that seed the council.

Each model pairs one provider model with one security lens and one broader
council lens. These seven are the defaults; administrators can add more models
at runtime through the model registry, so the mixture grows as new models
appear. Every model is consulted for each incident; the router only decides
how much influence each expert carries in the final fusion.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

CAPABILITIES: tuple[str, ...] = (
    "strategy",
    "ir",
    "osint",
    "code",
    "network",
    "adversary",
    "privacy",
)

CAPABILITY_LABELS: dict[str, str] = {
    "strategy": "Incident command",
    "ir": "Containment & response",
    "osint": "OSINT & exposure",
    "code": "Code & exploit analysis",
    "network": "Network forensics",
    "adversary": "Adversary tradecraft",
    "privacy": "Privacy & evidence",
}


@dataclass(frozen=True)
class Gem:
    id: str
    name: str
    provider: str
    provider_label: str
    protocol: str
    model_default: str
    api_key_env: str
    base_url: str
    base_url_env: str
    role: str
    lens: str
    specialty: str
    tagline: str
    general_role: str
    general_specialty: str
    general_tagline: str
    color: str
    color_deep: str
    capabilities: Mapping[str, float]
    builtin: bool = True

    @property
    def name_env(self) -> str:
        return f"GEMS_{self.id.upper()}_MODEL"

    @property
    def base_env(self) -> str:
        return f"GEMS_{self.id.upper()}_BASE_URL"

    def model(self, env: Mapping[str, str] | None = None) -> str:
        env = os.environ if env is None else env
        return (env.get(self.name_env) or self.model_default).strip()

    def base(self, env: Mapping[str, str] | None = None) -> str:
        env = os.environ if env is None else env
        return (env.get(self.base_env) or env.get(self.base_url_env) or self.base_url).strip().rstrip("/")

    def api_key(self, env: Mapping[str, str] | None = None) -> str:
        env = os.environ if env is None else env
        return (env.get(self.api_key_env) or "").strip()

    def configured(self, env: Mapping[str, str] | None = None) -> bool:
        return bool(self.api_key(env))

    def public(self, env: Mapping[str, str] | None = None) -> dict:
        """Safe-to-serve view. Never exposes keys or base URLs."""
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "provider_label": self.provider_label,
            "protocol": self.protocol,
            "model": self.model(env),
            "model_default": self.model_default,
            "api_key_env": self.api_key_env,
            "role": self.role,
            "lens": self.lens,
            "specialty": self.specialty,
            "tagline": self.tagline,
            "general_role": self.general_role,
            "general_specialty": self.general_specialty,
            "general_tagline": self.general_tagline,
            "color": self.color,
            "color_deep": self.color_deep,
            "capabilities": dict(self.capabilities),
            "capability_labels": CAPABILITY_LABELS,
            "configured": self.configured(env),
            "builtin": self.builtin,
        }


GEMS: tuple[Gem, ...] = (
    Gem(
        id="diamond",
        name="GPT",
        provider="openai",
        provider_label="OpenAI",
        protocol="openai",
        model_default="gpt-5",
        api_key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
        base_url_env="GEMS_OPENAI_BASE_URL",
        role="Incident Commander",
        lens="strategy",
        specialty="Decision-grade synthesis and attack-chain reasoning",
        tagline="Cuts through noise, names the most probable attack path, and owns the call.",
        general_role="Strategy Lead",
        general_specialty="First-principles framing, options, and decision criteria",
        general_tagline="Clarifies what a good answer must achieve and finds the through-line.",
        color="#e6f8ff",
        color_deep="#69d4ff",
        capabilities={
            "strategy": 1.0,
            "ir": 0.85,
            "osint": 0.5,
            "code": 0.55,
            "network": 0.45,
            "adversary": 0.75,
            "privacy": 0.4,
        },
    ),
    Gem(
        id="sapphire",
        name="Claude",
        provider="anthropic",
        provider_label="Anthropic",
        protocol="anthropic",
        model_default="claude-sonnet-4-5",
        api_key_env="ANTHROPIC_API_KEY",
        base_url="https://api.anthropic.com",
        base_url_env="GEMS_ANTHROPIC_BASE_URL",
        role="Containment Strategist",
        lens="ir",
        specialty="Incident response, policy, and reversible containment",
        tagline="Turns analysis into calm, proportionate action with guardrails intact.",
        general_role="Risk & Governance Partner",
        general_specialty="Trade-offs, feasibility, safeguards, and second-order effects",
        general_tagline="Makes the plan safe to ship and honest about what it costs.",
        color="#9dbcff",
        color_deep="#3f72ff",
        capabilities={
            "strategy": 0.8,
            "ir": 1.0,
            "osint": 0.4,
            "code": 0.4,
            "network": 0.5,
            "adversary": 0.55,
            "privacy": 0.7,
        },
    ),
    Gem(
        id="emerald",
        name="Gemini",
        provider="google",
        provider_label="Google",
        protocol="gemini",
        model_default="gemini-2.5-pro",
        api_key_env="GEMINI_API_KEY",
        base_url="https://generativelanguage.googleapis.com",
        base_url_env="GEMS_GOOGLE_BASE_URL",
        role="OSINT Analyst",
        lens="osint",
        specialty="External exposure, identity correlation, and supply chain",
        tagline="Sees the infrastructure and relationships the alert does not show.",
        general_role="Research & Context Analyst",
        general_specialty="Evidence, prior art, and context from many fields",
        general_tagline="Brings outside knowledge and examples so the council reasons from facts, not vibes.",
        color="#8bffd0",
        color_deep="#13c98a",
        capabilities={
            "strategy": 0.6,
            "ir": 0.45,
            "osint": 1.0,
            "code": 0.55,
            "network": 0.45,
            "adversary": 0.5,
            "privacy": 0.55,
        },
    ),
    Gem(
        id="ruby",
        name="DeepSeek",
        provider="deepseek",
        provider_label="DeepSeek",
        protocol="openai",
        model_default="deepseek-reasoner",
        api_key_env="DEEPSEEK_API_KEY",
        base_url="https://api.deepseek.com/v1",
        base_url_env="GEMS_DEEPSEEK_BASE_URL",
        role="Code & Exploit Analyst",
        lens="code",
        specialty="Payload, code, and vulnerability analysis",
        tagline="Reads the artifact, not just the alert, and separates likely from proven.",
        general_role="Builder & Technical Architect",
        general_specialty="Engineering, tools, and how to make the idea real",
        general_tagline="Turns the idea into a concrete design, prototype, or implementation path.",
        color="#ff9aae",
        color_deep="#ff3d67",
        capabilities={
            "strategy": 0.65,
            "ir": 0.5,
            "osint": 0.45,
            "code": 1.0,
            "network": 0.4,
            "adversary": 0.85,
            "privacy": 0.35,
        },
    ),
    Gem(
        id="topaz",
        name="Mistral",
        provider="mistral",
        provider_label="Mistral AI",
        protocol="openai",
        model_default="mistral-large-latest",
        api_key_env="MISTRAL_API_KEY",
        base_url="https://api.mistral.ai/v1",
        base_url_env="GEMS_MISTRAL_BASE_URL",
        role="Network Forensics Lead",
        lens="network",
        specialty="Telemetry, beaconing, and lateral movement",
        tagline="Follows the packets and finds the quiet connections between events.",
        general_role="Operator & Delivery Lead",
        general_specialty="Sequencing, ownership, measurement, and follow-through",
        general_tagline="Turns a good direction into steps, owners, and signals to watch.",
        color="#ffe19a",
        color_deep="#ffb31f",
        capabilities={
            "strategy": 0.5,
            "ir": 0.7,
            "osint": 0.4,
            "code": 0.5,
            "network": 1.0,
            "adversary": 0.6,
            "privacy": 0.45,
        },
    ),
    Gem(
        id="amethyst",
        name="Grok",
        provider="xai",
        provider_label="xAI",
        protocol="openai",
        model_default="grok-4",
        api_key_env="XAI_API_KEY",
        base_url="https://api.x.ai/v1",
        base_url_env="GEMS_XAI_BASE_URL",
        role="Adversary Emulator",
        lens="adversary",
        specialty="Adversary tradecraft and likely next moves",
        tagline="Thinks like the attacker so the defense can move first.",
        general_role="Red-Team & Alternative Thinker",
        general_specialty="Assumptions, failure modes, and overlooked alternatives",
        general_tagline="Stress-tests the coalition's thinking without trying to win the argument.",
        color="#d1b3ff",
        color_deep="#9a63ff",
        capabilities={
            "strategy": 0.7,
            "ir": 0.55,
            "osint": 0.55,
            "code": 0.65,
            "network": 0.65,
            "adversary": 1.0,
            "privacy": 0.3,
        },
    ),
    Gem(
        id="opal",
        name="Llama",
        provider="groq",
        provider_label="Meta Llama via Groq",
        protocol="openai",
        model_default="llama-3.3-70b-versatile",
        api_key_env="GROQ_API_KEY",
        base_url="https://api.groq.com/openai/v1",
        base_url_env="GEMS_GROQ_BASE_URL",
        role="Privacy & Local Intelligence",
        lens="privacy",
        specialty="Data sensitivity, evidence handling, and local inference",
        tagline="Guards the data while the others chase the threat.",
        general_role="People & Stewardship Advocate",
        general_specialty="Human impact, ethics, accessibility, and privacy",
        general_tagline="Keeps the people affected by the decision in the room.",
        color="#ffc7ee",
        color_deep="#ff77d1",
        capabilities={
            "strategy": 0.55,
            "ir": 0.55,
            "osint": 0.35,
            "code": 0.45,
            "network": 0.35,
            "adversary": 0.4,
            "privacy": 1.0,
        },
    ),
)

GEMS_BY_ID: dict[str, Gem] = {gem.id: gem for gem in GEMS}

# "Gem" is the historical name used throughout the API and stored records.
# New code can use "Model"; both refer to the same expert definition.
Model = Gem

# Presets used when an administrator adds a model. The lenses, roles, and
# capability profiles come from the built-in roster so a new model joins the
# mixture with a sane, inspectable starting profile.
LENS_PRESETS: dict[str, dict[str, object]] = {}
for _gem in GEMS:
    LENS_PRESETS.setdefault(
        _gem.lens,
        {
            "role": _gem.role,
            "specialty": _gem.specialty,
            "tagline": _gem.tagline,
            "general_role": _gem.general_role,
            "general_specialty": _gem.general_specialty,
            "general_tagline": _gem.general_tagline,
            "capabilities": dict(_gem.capabilities),
        },
    )


def configured_count(env: Mapping[str, str] | None = None) -> int:
    return sum(1 for gem in GEMS if gem.configured(env))
