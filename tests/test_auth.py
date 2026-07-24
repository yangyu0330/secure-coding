from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from marketplace import create_app
from marketplace.auth.rate_limit import IpRateLimiter
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import User, UserStatus


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now(self) -> datetime:
        return self.instant


@pytest.fixture
def auth_app(tmp_path: Path) -> Flask:
    database_path = tmp_path / "auth.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-auth-secret-value",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    app.extensions["auth_clock"] = FixedClock(datetime(2026, 7, 24, 3, 0, tzinfo=UTC))
    with app.app_context():
        db.create_all()
    return app


@pytest.fixture
def client(auth_app: Flask) -> FlaskClient:
    return auth_app.test_client()


def test_signup_when_valid_creates_normalized_user_with_default_points(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given / When
    response = client.post(
        "/auth/signup",
        data={
            "username": "  Alice_1  ",
            "password": "Long-password-123",
            "confirm": "Long-password-123",
        },
    )

    # Then
    assert response.status_code == 302
    with auth_app.app_context():
        user = db.session.scalar(db.select(User).where(User.normalized_username == "alice_1"))
        assert user is not None
        assert user.point_balance == 100_000
        assert user.verify_password("Long-password-123")


def test_signup_when_get_renders_csrf_capable_form(auth_app: Flask) -> None:
    # Given
    auth_app.config["WTF_CSRF_ENABLED"] = True

    # When
    response = auth_app.test_client().get("/auth/signup")

    # Then
    assert response.status_code == 200
    assert b'name="csrf_token"' in response.data


@pytest.mark.parametrize("username", ["ab", "한글user", "user-name", "a" * 21, "user\nname"])
def test_signup_when_username_is_malformed_rejects_it(
    auth_app: Flask, client: FlaskClient, username: str
) -> None:
    # Given / When
    response = client.post(
        "/auth/signup",
        data={
            "username": username,
            "password": "Long-password-123",
            "confirm": "Long-password-123",
        },
    )

    # Then
    assert response.status_code == 200
    with auth_app.app_context():
        assert db.session.scalar(db.select(User)) is None


def test_login_when_valid_rotates_session_and_resets_failures(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        user = User.with_password("Alice", "Long-password-123")
        user.failed_login_count = 3
        db.session.add(user)
        db.session.commit()
    with client.session_transaction() as client_session:
        client_session["nonce"] = "attacker-fixed"

    # When
    response = client.post(
        "/auth/login", data={"username": "ALICE", "password": "Long-password-123"}
    )

    # Then
    assert response.status_code == 302
    with client.session_transaction() as client_session:
        assert client_session["nonce"] != "attacker-fixed"
        assert client_session["session_version"] == 1
        assert "last_authenticated_at" in client_session
    with auth_app.app_context():
        stored = db.session.scalar(db.select(User).where(User.normalized_username == "alice"))
        assert stored is not None
        assert stored.failed_login_count == 0
        assert stored.locked_until is None


def test_login_when_unknown_or_wrong_password_has_same_safe_response(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice", "Long-password-123"))
        db.session.commit()

    # When
    unknown = client.post("/auth/login", data={"username": "Nobody", "password": "wrong-password"})
    wrong = client.post("/auth/login", data={"username": "Alice", "password": "wrong-password"})

    # Then
    assert unknown.status_code == wrong.status_code == 200
    assert b"invalid_credentials" in unknown.data
    assert b"invalid_credentials" in wrong.data


def test_login_when_fifth_failure_locks_for_exact_window(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice", "Long-password-123"))
        db.session.commit()

    # When
    responses = [
        client.post("/auth/login", data={"username": "Alice", "password": "wrong-password"})
        for _ in range(5)
    ]

    # Then
    assert all(response.status_code == 200 for response in responses)
    with auth_app.app_context():
        user = db.session.scalar(db.select(User).where(User.normalized_username == "alice"))
        assert user is not None
        assert user.failed_login_count == 5
        expected = datetime(2026, 7, 24, 3, 15, tzinfo=UTC).replace(tzinfo=None)
        assert user.locked_until == expected


def test_login_when_failures_are_spaced_locks_for_fifteen_minutes_after_fifth(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        db.session.add(User.with_password("Alice", "Long-password-123"))
        db.session.commit()
    clock = auth_app.extensions["auth_clock"]

    # When
    for minutes in (0, 3, 6, 9, 12):
        clock.instant = datetime(2026, 7, 24, 3, minutes, tzinfo=UTC)
        response = client.post(
            "/auth/login",
            data={"username": "Alice", "password": "wrong-password"},
        )
        assert response.status_code == 200

    # Then
    with auth_app.app_context():
        user = db.session.scalar(db.select(User).where(User.normalized_username == "alice"))
        assert user is not None
        expected = datetime(2026, 7, 24, 3, 27, tzinfo=UTC).replace(tzinfo=None)
        assert user.locked_until == expected


def test_login_when_lock_window_expires_allows_valid_password(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        user = User.with_password("Alice", "Long-password-123")
        user.failed_login_count = 5
        user.locked_until = datetime(2026, 7, 24, 3, 15, tzinfo=UTC).replace(tzinfo=None)
        db.session.add(user)
        db.session.commit()
    auth_app.extensions["auth_clock"] = FixedClock(datetime(2026, 7, 24, 3, 15, tzinfo=UTC))

    # When
    response = client.post(
        "/auth/login", data={"username": "Alice", "password": "Long-password-123"}
    )

    # Then
    assert response.status_code == 302


def test_login_when_user_is_suspended_is_generic_and_not_authenticated(
    auth_app: Flask, client: FlaskClient
) -> None:
    # Given
    with auth_app.app_context():
        user = User.with_password("Alice", "Long-password-123")
        user.status = UserStatus.SUSPENDED
        db.session.add(user)
        db.session.commit()

    # When
    response = client.post(
        "/auth/login", data={"username": "Alice", "password": "Long-password-123"}
    )

    # Then
    assert response.status_code == 200
    assert b"invalid_credentials" in response.data
    with client.session_transaction() as client_session:
        assert "_user_id" not in client_session


def test_logout_when_get_is_used_is_not_allowed(client: FlaskClient) -> None:
    # Given / When
    response = client.get("/auth/logout")

    # Then
    assert response.status_code == 405


def test_auth_form_when_csrf_is_missing_is_rejected(auth_app: Flask) -> None:
    # Given
    auth_app.config["WTF_CSRF_ENABLED"] = True
    csrf_client = auth_app.test_client()

    # When
    response = csrf_client.post(
        "/auth/signup",
        data={"username": "Alice", "password": "Long-password-123", "confirm": "Long-password-123"},
    )

    # Then
    assert response.status_code == 400


def test_ip_rate_limiter_when_ceiling_is_reached_blocks_until_window_expires() -> None:
    # Given
    now = datetime(2026, 7, 24, 3, 0, tzinfo=UTC)
    limiter = IpRateLimiter(capacity=2, attempts=2, window=timedelta(minutes=15))

    # When
    limiter.record_failure("127.0.0.1", now)
    limiter.record_failure("127.0.0.1", now)

    # Then
    assert limiter.allows("127.0.0.1", now) is False
    assert limiter.allows("127.0.0.1", now + timedelta(minutes=15)) is True
