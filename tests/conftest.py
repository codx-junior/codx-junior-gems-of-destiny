"""Shared test fixtures: isolated data folders and no accidentally-live keys."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.gems import GEMS
from app.main import create_app

PROVIDER_KEY_ENVS = [gem.api_key_env for gem in GEMS]


@pytest.fixture(autouse=True)
def clear_provider_keys(monkeypatch):
    """Tests must never call a real provider, even if the shell has keys."""
    for env_name in PROVIDER_KEY_ENVS:
        monkeypatch.delenv(env_name, raising=False)
    for env_name in ("GEMS_FALLBACK_PROVIDER", "GEMS_GROQ_FALLBACK_MODEL", "GEMS_XAI_FALLBACK_MODEL"):
        monkeypatch.delenv(env_name, raising=False)


USER_CREDENTIALS = {"username": "analyst", "password": "user-test-password"}
ADMIN_CREDENTIALS = {"username": "admin", "password": "admin-test-password"}


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        demo_delay_ms=0,
        auth_secret="test-session-secret-not-for-production",
        admin_username=ADMIN_CREDENTIALS["username"],
        admin_password=ADMIN_CREDENTIALS["password"],
        user_username=USER_CREDENTIALS["username"],
        user_password=USER_CREDENTIALS["password"],
    )


@pytest.fixture()
def anonymous_client(settings: Settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def client(anonymous_client: TestClient):
    login = anonymous_client.post("/api/auth/login", json=USER_CREDENTIALS)
    assert login.status_code == 200, login.text
    yield anonymous_client


@pytest.fixture()
def admin_client(anonymous_client: TestClient):
    login = anonymous_client.post("/api/auth/login", json=ADMIN_CREDENTIALS)
    assert login.status_code == 200, login.text
    yield anonymous_client
