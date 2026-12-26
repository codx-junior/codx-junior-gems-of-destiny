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
    app_version: str = "0.5.0"
    # Environment-defined accounts. Empty credentials disable that account;
    # authentication itself stays fail-closed unless GEMS_AUTH_DISABLED=1.
    auth_secret: str = ""
    admin_username: str = ""
    admin_password: str = ""
    user_username: str = ""
    user_password: str = ""
    session_ttl_s: int = 12 * 3600
    cookie_secure: str = "auto"
    auth_disabled: bool = False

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
        try:
            ttl_hours = max(1, int(os.getenv("GEMS_SESSION_TTL_HOURS", "12")))
        except ValueError:
            ttl_hours = 12
        return cls(
            data_dir=Path(raw_data_dir).expanduser(),
            demo_delay_ms=delay,
            request_timeout_s=timeout,
            auth_secret=os.getenv("GEMS_AUTH_SECRET", "").strip(),
            admin_username=os.getenv("GEMS_ADMIN_USERNAME", "").strip(),
            admin_password=os.getenv("GEMS_ADMIN_PASSWORD", ""),
            user_username=os.getenv("GEMS_USER_USERNAME", "").strip(),
            user_password=os.getenv("GEMS_USER_PASSWORD", ""),
            session_ttl_s=ttl_hours * 3600,
            cookie_secure=os.getenv("GEMS_COOKIE_SECURE", "auto").strip().lower(),
            auth_disabled=os.getenv("GEMS_AUTH_DISABLED", "").strip().lower() in {"1", "true", "yes"},
        )
