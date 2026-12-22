"""Small text helpers shared by the drill engine, live adapters, and fusion."""

from __future__ import annotations

import re
import unicodedata

INDICATOR_TYPES: tuple[str, ...] = ("ip", "domain", "url", "hash", "email", "account", "file", "other")
PRIORITIES: tuple[str, ...] = ("immediate", "high", "medium", "low")
SEVERITIES: tuple[str, ...] = ("low", "medium", "high", "critical")

_URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
_IPV4_RE = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")
_DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", re.IGNORECASE)
_HASH_RE = re.compile(r"^(?:[a-f0-9]{32}|[a-f0-9]{40}|[a-f0-9]{64})$", re.IGNORECASE)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def slugify(value: object, fallback: str = "unknown") -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return text[:64] or fallback


def humanize(slug: object, fallback: str = "Unknown") -> str:
    text = re.sub(r"[_\-]+", " ", str(slug or "")).strip()
    if not text:
        return fallback
    return text[:1].upper() + text[1:]


def clamp(value: object, low: float = 0.0, high: float = 1.0, default: float = 0.5) -> float:
    text = str(value).strip() if isinstance(value, str) else None
    try:
        if text is not None and text.endswith("%"):
            number = float(text[:-1].strip()) / 100.0
        else:
            number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    if number != number:  # NaN
        return default
    if 1.0 < number <= 100.0:
        number = number / 100.0
    return max(low, min(high, number))


def normalize_priority(value: object) -> str:
    text = str(value or "").strip().lower()
    mapping = {
        "immediate": "immediate",
        "now": "immediate",
        "urgent": "immediate",
        "critical": "immediate",
        "p0": "immediate",
        "high": "high",
        "soon": "high",
        "p1": "high",
        "medium": "medium",
        "normal": "medium",
        "planned": "medium",
        "p2": "medium",
        "low": "low",
        "later": "low",
        "p3": "low",
    }
    return mapping.get(text, "medium")


def normalize_severity(value: object) -> str:
    text = str(value or "").strip().lower()
    mapping = {
        "low": "low",
        "informational": "low",
        "info": "low",
        "medium": "medium",
        "moderate": "medium",
        "high": "high",
        "severe": "high",
        "critical": "critical",
        "urgent": "critical",
    }
    return mapping.get(text, "medium")


def classify_indicator(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "other"
    if _URL_RE.search(text):
        return "url"
    if _HASH_RE.match(text):
        return "hash"
    if _EMAIL_RE.match(text):
        return "email"
    if _IPV4_RE.match(text):
        return "ip"
    if _DOMAIN_RE.match(text):
        return "domain"
    if text.lower().startswith(("user:", "account:", "uid:")):
        return "account"
    if "." in text and " " not in text and "/" not in text:
        return "file"
    return "other"


def truncate(value: object, limit: int, default: str = "") -> str:
    text = str(value or "").strip()
    if not text:
        return default
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


def normal_key(value: object) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", str(value or "").lower())
    return " ".join(text.split())
