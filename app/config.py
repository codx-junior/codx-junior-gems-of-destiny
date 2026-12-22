"""Runtime configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    demo_delay_ms: int = 900
    request_timeout_s: float = 45.0
    app_version: str = "0.1.0"

    @classmethod
    def from_env(cls, data_dir: Path | str | None = None) -> "Settings":
        raw_data_dir = data_dir or os.getenv("GEMS_DATA_DIR") or (PROJECT_ROOT / "data")
        try:
            delay = max(0, int(os.getenv("GEMS_DEMO_DELAY_MS", "900")))
        except ValueError:
            delay = 900
        try:
            timeout = max(5.0, float(os.getenv("GEMS_REQUEST_TIMEOUT_S", "45")))
        except ValueError:
            timeout = 45.0
        return cls(data_dir=Path(raw_data_dir).expanduser(), demo_delay_ms=delay, request_timeout_s=timeout)

