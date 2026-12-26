"""Access control: signed sessions, environment accounts, and admin-only views."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app.auth import Account, AuthError, SessionManager
from app.config import Settings
from app.main import create_app


def test_anonymous_requests_are_gated(anonymous_client: TestClient):
    assert anonymous_client.get("/api/overview").status_code == 401
    assert anonymous_client.get("/api/incidents").status_code == 401
    assert anonymous_client.get("/api/me").status_code == 401
    redirect = anonymous_client.get("/", follow_redirects=False)
    assert redirect.status_code == 303
    assert redirect.headers["location"].startswith("login?next=")
    # The sign-in page and its assets must stay reachable.
    login_page = anonymous_client.get("/login")
    assert login_page.status_code == 200
    assert "data-theme-toggle" in login_page.text
    assert anonymous_client.get("/login.js").status_code == 200
    assert anonymous_client.get("/theme.js").status_code == 200
    assert anonymous_client.get("/fonts/inter-latin.woff2").status_code == 200
    assert anonymous_client.get("/styles.css").status_code == 200


def test_login_me_and_logout(client: TestClient):
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"] == {"username": "analyst", "role": "user"}
    assert me.json()["auth_disabled"] is False

    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/overview").status_code == 401


def test_wrong_password_and_unknown_account_are_rejected(anonymous_client: TestClient):
    bad = anonymous_client.post(
        "/api/auth/login", json={"username": "analyst", "password": "wrong"}
    )
    assert bad.status_code == 401
    assert bad.json()["detail"] == "Invalid username or password."

    unknown = anonymous_client.post(
        "/api/auth/login", json={"username": "ghost", "password": "wrong"}
    )
    assert unknown.status_code == 401


def test_admin_can_list_accounts_but_user_cannot(client: TestClient):
    assert client.get("/api/admin/accounts").status_code == 403
    assert client.get("/admin").status_code == 403


def test_admin_accounts_never_expose_passwords(admin_client: TestClient):
    response = admin_client.get("/api/admin/accounts")
    assert response.status_code == 200
    body = response.json()
    accounts = {account["username"]: account for account in body["accounts"]}
    assert accounts["admin"] == {"username": "admin", "role": "admin"}
    assert accounts["analyst"] == {"username": "analyst", "role": "user"}
    assert "password" not in str(body).lower()
    page = admin_client.get("/admin")
    assert page.status_code == 200
    assert 'data-theme-toggle' in page.text
    assert 'src="theme.js"' in page.text


def test_no_registration_endpoint(client: TestClient):
    # No sign-up handler exists: unknown API paths fall through to 404/405.
    assert client.post("/api/auth/register", json={}).status_code in {404, 405}
    assert client.post("/api/register", json={}).status_code in {404, 405}


def test_tampered_cookie_is_rejected(anonymous_client: TestClient):
    anonymous_client.cookies.set("gems_session", "v1.bogus.signature")
    assert anonymous_client.get("/api/auth/me").status_code == 401


def test_sign_in_throttling(anonymous_client: TestClient):
    for _ in range(4):
        assert (
            anonymous_client.post(
                "/api/auth/login", json={"username": "throttle-probe", "password": "nope"}
            ).status_code
            == 401
        )
    locked = anonymous_client.post(
        "/api/auth/login", json={"username": "throttle-probe", "password": "nope"}
    )
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) >= 1


def test_auth_is_fail_closed_without_accounts(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", demo_delay_ms=0, auth_secret="secret")
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/overview").status_code == 401
        assert client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin"}
        ).status_code == 401


def test_auth_can_be_explicitly_disabled(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data", demo_delay_ms=0, auth_disabled=True
    )
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/overview").status_code == 200
        me = client.get("/api/auth/me").json()
        assert me["user"]["role"] == "admin"
        assert me["auth_disabled"] is True


def test_session_tokens_expire_and_follow_password_changes():
    account = Account(username="analyst", password="first-password", role="user")
    manager = SessionManager("unit-test-secret", [account], ttl_s=60)
    token = manager.issue(account, now=1000)
    assert manager.verify(token, now=1030)["username"] == "analyst"
    assert manager.verify(token, now=1061) is None

    changed = SessionManager("unit-test-secret", [Account("analyst", "new-password", "user")], ttl_s=60)
    assert changed.verify(token, now=1030) is None
    with pytest.raises(AuthError):
        changed.authenticate("analyst", "first-password")
    assert changed.authenticate("analyst", "new-password").role == "user"


def test_session_secret_changes_invalidate_tokens():
    account = Account(username="analyst", password="pw", role="user")
    first = SessionManager("secret-one", [account]).issue(account)
    second = SessionManager("secret-two", [account])
    assert second.verify(first) is None
