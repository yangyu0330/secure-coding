from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import override
from urllib.parse import urlsplit

import pytest
from flask import Flask
from flask.testing import FlaskClient
from marketplace import create_app
from marketplace.auth.services import AuthClock
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import User, WalletTransfer


class WalletClock(AuthClock):
    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    @override
    def now(self) -> datetime:
        return self.instant


@pytest.fixture
def wallet_app(tmp_path: Path) -> Flask:
    database_path = tmp_path / "wallet-http.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-wallet-http-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    app.extensions["auth_clock"] = WalletClock(datetime(2026, 7, 24, 3, 0, tzinfo=UTC))
    with app.app_context():
        db.create_all()
    return app


@pytest.fixture
def client(wallet_app: Flask) -> FlaskClient:
    return wallet_app.test_client()


def _create_users(app: Flask) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    with app.app_context():
        alice = User.with_password("Alice", "Long-password-123")
        bob = User.with_password("Bob", "Long-password-456")
        carol = User.with_password("Carol", "Long-password-789")
        db.session.add_all([alice, bob, carol])
        db.session.commit()
        return alice.id, bob.id, carol.id


def _bind_session(
    client: FlaskClient,
    user_id: uuid.UUID,
    proof: datetime | None = None,
    *,
    session_version: int = 1,
) -> None:
    with client.session_transaction() as client_session:
        client_session["_user_id"] = str(user_id)
        client_session["_fresh"] = True
        client_session["session_version"] = session_version
        if proof is not None:
            client_session["reauthenticated_at"] = proof.replace(tzinfo=None).isoformat()
            client_session["reauth_session_version"] = session_version


def test_wallet_when_anonymous_redirects_without_disclosing_history(
    client: FlaskClient,
) -> None:
    # Given / When
    response = client.get("/wallet")

    # Then
    assert response.status_code == 302
    assert urlsplit(response.headers["Location"]).path == "/auth/login"


def test_transfer_get_when_opened_never_mutates_balances(
    wallet_app: Flask, client: FlaskClient
) -> None:
    # Given
    alice_id, bob_id, _ = _create_users(wallet_app)
    proof = datetime(2026, 7, 24, 3, 0, tzinfo=UTC)
    with wallet_app.app_context():
        stored = db.session.get(User, alice_id)
        assert stored is not None
        stored.reauthenticated_at = proof.replace(tzinfo=None)
        db.session.commit()
    _bind_session(client, alice_id, proof)

    # When
    response = client.get("/wallet/transfer")

    # Then
    assert response.status_code == 200
    with wallet_app.app_context():
        stored_alice = db.session.get(User, alice_id)
        stored_bob = db.session.get(User, bob_id)
        assert stored_alice is not None
        assert stored_alice.point_balance == 100_000
        assert stored_bob is not None
        assert stored_bob.point_balance == 100_000
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 0


def test_transfer_post_when_recent_proof_expired_redirects_to_reauth(
    wallet_app: Flask, client: FlaskClient
) -> None:
    # Given
    alice_id, _, _ = _create_users(wallet_app)
    proof = datetime(2026, 7, 24, 2, 49, 59, tzinfo=UTC)
    with wallet_app.app_context():
        stored = db.session.get(User, alice_id)
        assert stored is not None
        stored.reauthenticated_at = proof.replace(tzinfo=None)
        db.session.commit()
    _bind_session(client, alice_id, proof)

    # When
    response = client.post(
        "/wallet/transfers",
        data={"recipient": "Bob", "amount": "10", "idempotency_key": "expired_proof_key"},
    )

    # Then
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/reauth")


def test_transfer_post_when_valid_uses_prg_and_history_is_owner_scoped(
    wallet_app: Flask, client: FlaskClient
) -> None:
    # Given
    alice_id, _bob_id, carol_id = _create_users(wallet_app)
    proof = datetime(2026, 7, 24, 3, 0, tzinfo=UTC)
    with wallet_app.app_context():
        for user_id in (alice_id, carol_id):
            stored = db.session.get(User, user_id)
            assert stored is not None
            stored.reauthenticated_at = proof.replace(tzinfo=None)
        db.session.commit()
    _bind_session(client, alice_id, proof)

    # When
    response = client.post(
        "/wallet/transfers",
        data={"recipient": "Bob", "amount": "321", "idempotency_key": "valid_http_key_01"},
    )

    # Then
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/wallet")
    history = client.get("/wallet")
    assert history.status_code == 200
    assert b"Bob" in history.data
    assert b"321" in history.data
    assert b"Carol" not in history.data


def test_transfer_post_when_csrf_missing_is_rejected(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, _, _ = _create_users(wallet_app)
    proof = datetime(2026, 7, 24, 3, 0, tzinfo=UTC)
    with wallet_app.app_context():
        stored = db.session.get(User, alice_id)
        assert stored is not None
        stored.reauthenticated_at = proof.replace(tzinfo=None)
        db.session.commit()
    wallet_app.config["WTF_CSRF_ENABLED"] = True
    csrf_client = wallet_app.test_client()
    _bind_session(csrf_client, alice_id, proof)

    # When
    response = csrf_client.post(
        "/wallet/transfers",
        data={"recipient": "Bob", "amount": "10", "idempotency_key": "csrf_missing_key"},
    )

    # Then
    assert response.status_code == 400
