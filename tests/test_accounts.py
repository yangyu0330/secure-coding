from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from marketplace import create_app
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import User


class AccountsClock:
    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now(self) -> datetime:
        return self.instant


@pytest.fixture
def auth_app(tmp_path: Path) -> Flask:
    database_path = tmp_path / "accounts.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-accounts-secret-value",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    app.extensions["auth_clock"] = AccountsClock(datetime(2026, 7, 24, 3, 0, tzinfo=UTC))
    with app.app_context():
        db.create_all()
    return app


@pytest.fixture
def client(auth_app: Flask) -> FlaskClient:
    return auth_app.test_client()


def _login(client: FlaskClient, username: str, password: str) -> None:
    response = client.post("/auth/login", data={"username": username, "password": password})
    assert response.status_code == 302


def test_profile_when_owner_edits_bio_updates_it(auth_app: Flask, client: FlaskClient) -> None:
    # Given
    with auth_app.app_context():
        user = User.with_password("Alice", "Long-password-123")
        db.session.add(user)
        db.session.commit()
        user_id = user.id
    _login(client, "Alice", "Long-password-123")

    # When
    response = client.post(f"/users/{user_id}/edit", data={"bio": "Security student"})

    # Then
    assert response.status_code == 302
    with auth_app.app_context():
        stored = db.session.get(User, user_id)
        assert stored is not None
        assert stored.bio == "Security student"


def test_profile_when_other_user_edits_is_forbidden(auth_app: Flask, client: FlaskClient) -> None:
    # Given
    with auth_app.app_context():
        alice = User.with_password("Alice", "Long-password-123")
        bob = User.with_password("Bob", "Long-password-456")
        db.session.add_all([alice, bob])
        db.session.commit()
        bob_id = bob.id
    _login(client, "Alice", "Long-password-123")

    # When
    response = client.post(f"/users/{bob_id}/edit", data={"bio": "tampered"})

    # Then
    assert response.status_code == 403


def test_user_search_when_query_matches_returns_profile(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice_One", "Long-password-123"))
        db.session.commit()

    # When
    response = client.get("/users/search?q=alice")

    # Then
    assert response.status_code == 200
    assert b"Alice_One" in response.data


def test_password_change_when_recent_reauth_is_missing_is_rejected(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice", "Long-password-123"))
        db.session.commit()
    _login(client, "Alice", "Long-password-123")

    # When
    response = client.post(
        "/auth/password",
        data={
            "current_password": "Long-password-123",
            "password": "New-long-password-456",
            "confirm": "New-long-password-456",
        },
    )

    # Then
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/reauth")


def test_password_change_when_reauthenticated_rotates_hash_nonce_and_version(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice", "Long-password-123"))
        db.session.commit()
    _login(client, "Alice", "Long-password-123")
    reauth = client.post("/auth/reauth", data={"current_password": "Long-password-123"})
    assert reauth.status_code == 302
    with client.session_transaction() as client_session:
        old_nonce = client_session["nonce"]

    # When
    response = client.post(
        "/auth/password",
        data={
            "current_password": "Long-password-123",
            "password": "New-long-password-456",
            "confirm": "New-long-password-456",
        },
    )

    # Then
    assert response.status_code == 302
    with auth_app.app_context():
        user = db.session.scalar(db.select(User).where(User.normalized_username == "alice"))
        assert user is not None
        assert user.verify_password("New-long-password-456")
        assert user.session_version == 2
    with client.session_transaction() as client_session:
        assert client_session["session_version"] == 2
        assert client_session["nonce"] != old_nonce


def test_reauth_when_proof_is_older_than_ten_minutes_redirects(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice", "Long-password-123"))
        db.session.commit()
    _login(client, "Alice", "Long-password-123")
    client.post("/auth/reauth", data={"current_password": "Long-password-123"})
    clock = auth_app.extensions["auth_clock"]
    clock.instant += timedelta(minutes=10, microseconds=1)

    # When
    response = client.get("/auth/password")

    # Then
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/reauth")


def test_create_admin_when_valid_creates_admin(auth_app: Flask) -> None:
    # Given
    runner = auth_app.test_cli_runner()

    # When
    result = runner.invoke(
        args=["create-admin"],
        input="Root_Admin\nLong-admin-password-123\nLong-admin-password-123\n",
    )

    # Then
    assert result.exit_code == 0
    with auth_app.app_context():
        user = db.session.scalar(db.select(User).where(User.normalized_username == "root_admin"))
        assert user is not None
        assert user.role.value == "ADMIN"


def test_create_admin_when_password_is_weak_refuses_it(auth_app: Flask) -> None:
    # Given
    runner = auth_app.test_cli_runner()

    # When
    result = runner.invoke(args=["create-admin"], input="Root_Admin\nshort\nshort\n")

    # Then
    assert result.exit_code != 0
    with auth_app.app_context():
        assert db.session.scalar(db.select(User)) is None
