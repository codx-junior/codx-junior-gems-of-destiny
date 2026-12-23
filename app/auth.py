"""Cookie-session authentication with environment-defined accounts.

There is deliberately no registration endpoint: accounts are provisioned from
the process environment (``.env``).  Sessions are stateless, HMAC-signed
cookies so they survive a single-process restart and need no extra storage.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Any

COOKIE_NAME = "gems_session"
TOKEN_VERSION = "v1"
ROLES = ("user", "admin")
# Failed sign-in throttling: attempts allowed inside the window per client+username.
MAX_FAILURES = 5
FAILURE_WINDOW_S = 300
LOCKOUT_S = 300


class AuthError(Exception):
    """Raised when an account/session cannot be authenticated."""


@dataclass(frozen=True)
class Account:
    username: str
    password: str
    role: str

    def public(self) -> dict[str, str]:
        return {"username": self.username, "role": self.role}


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


class SessionManager:
    """Stateless signed session cookies plus in-memory login throttling."""

    def __init__(self, secret: str, accounts: list[Account], ttl_s: int = 12 * 3600):
        if not secret:
            # Ephemeral secret keeps the app fail-closed without leaking a default.
            secret = secrets.token_hex(32)
        self._secret = secret.encode("utf-8")
        self._accounts = {account.username: account for account in accounts}
        self._ttl_s = max(60, int(ttl_s))
        self._failures: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    # ── accounts ──────────────────────────────────────────────────────────
    @property
    def accounts(self) -> list[Account]:
        return list(self._accounts.values())

    def get_account(self, username: str) -> Account | None:
        return self._accounts.get(username)

    # ── tokens ────────────────────────────────────────────────────────────
    def _password_version(self, account: Account) -> str:
        digest = hashlib.sha256(f"{account.username}:{account.password}".encode("utf-8")).hexdigest()
        return digest[:16]

    def _sign(self, payload: bytes) -> str:
        return _b64encode(hmac.new(self._secret, payload, hashlib.sha256).digest())

    def issue(self, account: Account, now: float | None = None) -> str:
        issued = int(now if now is not None else time.time())
        payload = _b64encode(
            json.dumps(
                {
                    "sub": account.username,
                    "role": account.role,
                    "iat": issued,
                    "exp": issued + self._ttl_s,
                    "pwv": self._password_version(account),
                    "jti": secrets.token_hex(8),
                },
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        )
        body = f"{TOKEN_VERSION}.{payload}"
        return f"{body}.{self._sign(body.encode('ascii'))}"

    def verify(self, token: str | None, now: float | None = None) -> dict[str, Any] | None:
        if not token:
            return None
        parts = token.split(".")
        if len(parts) != 3 or parts[0] != TOKEN_VERSION:
            return None
        body = f"{parts[0]}.{parts[1]}"
        expected = self._sign(body.encode("ascii"))
        if not hmac.compare_digest(expected, parts[2]):
            return None
        try:
            payload = json.loads(_b64decode(parts[1]))
        except (ValueError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        account = self._accounts.get(str(payload.get("sub", "")))
        if account is None:
            return None
        if payload.get("role") != account.role:
            return None
        if payload.get("pwv") != self._password_version(account):
            return None
        expires = payload.get("exp")
        current = now if now is not None else time.time()
        if not isinstance(expires, (int, float)) or expires <= current:
            return None
        return {"username": account.username, "role": account.role, "expires_at": int(expires)}

    # ── sign-in throttling ────────────────────────────────────────────────
    def _throttle_key(self, client: str, username: str) -> str:
        return f"{client}|{username.lower()}"

    def retry_after(self, client: str, username: str, now: float | None = None) -> int:
        current = now if now is not None else time.time()
        key = self._throttle_key(client, username)
        with self._lock:
            locked = self._locked_until.get(key)
            if locked and locked > current:
                return max(1, int(locked - current) + 1)
            self._locked_until.pop(key, None)
        return 0

    def authenticate(self, username: str, password: str, client: str = "unknown") -> Account:
        """Return the matching account or raise AuthError (constant-time compare)."""
        account = self._accounts.get(username)
        expected = account.password if account else secrets.token_urlsafe(24)
        supplied = password or ""
        # Compare even for unknown users so response time does not reveal accounts.
        ok = hmac.compare_digest(expected.encode("utf-8"), supplied.encode("utf-8"))
        key = self._throttle_key(client, username)
        now = time.time()
        with self._lock:
            if self._locked_until.get(key, 0) > now:
                raise AuthError("Too many failed sign-in attempts. Try again later.")
            if account is not None and ok:
                self._failures.pop(key, None)
                self._locked_until.pop(key, None)
                return account
            attempts = [stamp for stamp in self._failures.get(key, []) if now - stamp < FAILURE_WINDOW_S]
            attempts.append(now)
            self._failures[key] = attempts
            if len(attempts) >= MAX_FAILURES:
                self._locked_until[key] = now + LOCKOUT_S
                self._failures.pop(key, None)
                raise AuthError("Too many failed sign-in attempts. Try again in a few minutes.")
        raise AuthError("Invalid username or password.")


def accounts_from_settings(settings: Any) -> list[Account]:
    """Build the account list from environment-backed settings.

    Usernames are unique and case-sensitive.  An account is only enabled when
    both its username and password are non-empty.
    """
    candidates = [
        ("admin", settings.admin_username, settings.admin_password),
        ("user", settings.user_username, settings.user_password),
    ]
    accounts: list[Account] = []
    seen: set[str] = set()
    for role, username, password in candidates:
        username = (username or "").strip()
        password = password or ""
        if not username or not password:
            continue
        if username in seen:
            raise AuthError(f"Duplicate account username: {username}")
        seen.add(username)
        accounts.append(Account(username=username, password=password, role=role))
    return accounts
