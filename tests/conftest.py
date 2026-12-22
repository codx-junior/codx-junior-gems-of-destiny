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


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", demo_delay_ms=0)


@pytest.fixture()
def client(settings: Settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client

