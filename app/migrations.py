"""One-way display migrations for data written by older releases.

The first roster used gem names (Diamond, Sapphire, ...). Stored runs and
coalition plans keep those names in snapshots and prose, so changing the
built-in model definitions alone would leave old gem labels in the UI. This
migration rewrites those stored display strings once at startup; it never
touches incidents, questions, or user-supplied text.
"""

from __future__ import annotations

import re
from typing import Any

from .storage import Store

LEGACY_MODEL_NAMES: dict[str, str] = {
    "Diamond": "GPT",
    "Sapphire": "Claude",
    "Emerald": "Gemini",
    "Ruby": "DeepSeek",
    "Topaz": "Mistral",
    "Amethyst": "Grok",
    "Opal": "Llama",
}

_NAME_PATTERN = re.compile(r"\b(" + "|".join(LEGACY_MODEL_NAMES) + r")\b")

_RECORD_FILES: tuple[tuple[str, str], ...] = (
    ("runs.json", "runs"),
    ("coalition_runs.json", "coalition_runs"),
    ("tester_runs.json", "runs"),
)

_WORD_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bGems of Destiny\b"), "Infinity"),
    (re.compile(r"\b(\d+) of (\d+) gems align behind this verdict\b"), r"\1 of \2 models align behind this verdict"),
    (re.compile(r"\bsupporting gems\b"), "supporting models"),
)


def _migrate_string(value: str) -> str:
    if not value:
        return value
    migrated = _NAME_PATTERN.sub(lambda match: LEGACY_MODEL_NAMES[match.group(1)], value)
    for pattern, replacement in _WORD_REPLACEMENTS:
        migrated = pattern.sub(replacement, migrated)
    return migrated


def _migrate_value(value: Any) -> Any:
    if isinstance(value, str):
        return _migrate_string(value)
    if isinstance(value, list):
        return [_migrate_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _migrate_value(item) for key, item in value.items()}
    return value


def migrate_legacy_records(store: Store) -> bool:
    """Rewrite legacy gem labels in stored result records. Returns True if changed."""
    changed = False
    for filename, key in _RECORD_FILES:
        path = store.data_dir / filename
        if not path.exists():
            continue
        with store._lock:
            items = store._read(filename, key)
            migrated = _migrate_value(items)
            if migrated != items:
                store._write(filename, key, migrated)
                changed = True
    return changed


__all__ = ["LEGACY_MODEL_NAMES", "migrate_legacy_records"]
