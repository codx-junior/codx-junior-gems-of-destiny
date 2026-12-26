"""Known model providers and the metadata needed to route to them.

Kept free of imports from the rest of the app so both the built-in model
definitions and the admin-managed model registry can use it without cycles.
"""

from __future__ import annotations

PROVIDERS: dict[str, dict[str, str]] = {
    "openai": {
        "label": "OpenAI",
        "key_env": "OPENAI_API_KEY",
        "official_base_url": "https://api.openai.com/v1",
        "protocol": "openai",
        "base_url_env": "GEMS_OPENAI_BASE_URL",
    },
    "anthropic": {
        "label": "Anthropic",
        "key_env": "ANTHROPIC_API_KEY",
        "official_base_url": "https://api.anthropic.com",
        "protocol": "anthropic",
        "base_url_env": "GEMS_ANTHROPIC_BASE_URL",
    },
    "google": {
        "label": "Google Gemini",
        "key_env": "GEMINI_API_KEY",
        "official_base_url": "https://generativelanguage.googleapis.com",
        "protocol": "gemini",
        "base_url_env": "GEMS_GOOGLE_BASE_URL",
    },
    "deepseek": {
        "label": "DeepSeek",
        "key_env": "DEEPSEEK_API_KEY",
        "official_base_url": "https://api.deepseek.com/v1",
        "protocol": "openai",
        "base_url_env": "GEMS_DEEPSEEK_BASE_URL",
    },
    "mistral": {
        "label": "Mistral AI",
        "key_env": "MISTRAL_API_KEY",
        "official_base_url": "https://api.mistral.ai/v1",
        "protocol": "openai",
        "base_url_env": "GEMS_MISTRAL_BASE_URL",
    },
    "xai": {
        "label": "xAI",
        "key_env": "XAI_API_KEY",
        "official_base_url": "https://api.x.ai/v1",
        "protocol": "openai",
        "base_url_env": "GEMS_XAI_BASE_URL",
    },
    "groq": {
        "label": "Groq",
        "key_env": "GROQ_API_KEY",
        "official_base_url": "https://api.groq.com/openai/v1",
        "protocol": "openai",
        "base_url_env": "GEMS_GROQ_BASE_URL",
    },
}

PROVIDER_ORDER: tuple[str, ...] = tuple(PROVIDERS)

# Provider colours are used for glows and accents, while the icons themselves
# are rendered in the frontend from the provider id.
PROVIDER_COLORS: dict[str, tuple[str, str]] = {
    "openai": ("#e6f8ff", "#69d4ff"),
    "anthropic": ("#9dbcff", "#3f72ff"),
    "google": ("#8bffd0", "#13c98a"),
    "deepseek": ("#ff9aae", "#ff3d67"),
    "mistral": ("#ffe19a", "#ffb31f"),
    "xai": ("#d1b3ff", "#9a63ff"),
    "groq": ("#ffc7ee", "#ff77d1"),
}

FALLBACK_TARGETS: dict[str, dict[str, str]] = {
    "groq": {"carrier_gem": "opal", "model_env": "GEMS_GROQ_FALLBACK_MODEL"},
    "xai": {"carrier_gem": "amethyst", "model_env": "GEMS_XAI_FALLBACK_MODEL"},
}
