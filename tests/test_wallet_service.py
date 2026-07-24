from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from flask import Flask
from marketplace import create_app
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import User, UserStatus, WalletTransfer
from marketplace.wallet.services import (
    DuplicateTransfer,
    InsufficientFunds,
    InvalidTransferInput,
    RecipientUnavailable,
    SelfTransfer,
    SenderUnavailable,
    TransferSucceeded,
    parse_transfer_request,
    transfer_points,
)

if TYPE_CHECKING:
    from uuid import UUID


@pytest.fixture
def wallet_app(tmp_path: Path) -> Flask:
    database_path = tmp_path / "wallet-service.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-wallet-service-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    with app.app_context():
        db.create_all()
    return app


def _users(app: Flask) -> tuple[UUID, UUID, UUID]:
    with app.app_context():
        alice = User.with_password("Alice", "Long-password-123")
        bob = User.with_password("Bob", "Long-password-456")
        carol = User.with_password("Carol", "Long-password-789")
        db.session.add_all([alice, bob, carol])
        db.session.commit()
        return alice.id, bob.id, carol.id


@pytest.mark.parametrize(
    "raw_amount",
    ["0", "-1", "+1", "1.0", "1e2", "True", " 1", "1 ", "", "1000000000"],
)
def test_parse_transfer_when_amount_is_not_a_bounded_positive_integer_rejects_it(
    raw_amount: str,
) -> None:
    # Given / When
    result = parse_transfer_request("Bob", raw_amount, "request_key_12345")

    # Then
    assert isinstance(result, InvalidTransferInput)


def test_transfer_when_valid_moves_points_and_records_immutable_ledger(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, bob_id, _ = _users(wallet_app)
    command = parse_transfer_request("Bob", "2500", "valid_request_001")
    assert not isinstance(command, InvalidTransferInput)

    # When
    with wallet_app.app_context():
        result = transfer_points(alice_id, command)

    # Then
    assert isinstance(result, TransferSucceeded)
    with wallet_app.app_context():
        stored_alice = db.session.get(User, alice_id)
        stored_bob = db.session.get(User, bob_id)
        ledger = db.session.get(WalletTransfer, result.transfer_id)
        assert stored_alice is not None
        assert stored_alice.point_balance == 97_500
        assert stored_bob is not None
        assert stored_bob.point_balance == 102_500
        assert ledger is not None
        assert ledger.amount == 2_500


def test_transfer_when_same_sender_replays_key_does_not_move_points_twice(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, bob_id, _ = _users(wallet_app)
    command = parse_transfer_request("Bob", "1000", "same_request_key1")
    assert not isinstance(command, InvalidTransferInput)
    with wallet_app.app_context():
        first = transfer_points(alice_id, command)

    # When
    with wallet_app.app_context():
        replay = transfer_points(alice_id, command)

    # Then
    assert isinstance(first, TransferSucceeded)
    assert isinstance(replay, DuplicateTransfer)
    with wallet_app.app_context():
        stored_alice = db.session.get(User, alice_id)
        stored_bob = db.session.get(User, bob_id)
        assert stored_alice is not None
        assert stored_alice.point_balance == 99_000
        assert stored_bob is not None
        assert stored_bob.point_balance == 101_000
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 1


def test_transfer_when_different_senders_reuse_client_key_is_independent(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, _bob_id, carol_id = _users(wallet_app)
    to_bob = parse_transfer_request("Bob", "100", "shared_client_key")
    to_alice = parse_transfer_request("Alice", "200", "shared_client_key")
    assert not isinstance(to_bob, InvalidTransferInput)
    assert not isinstance(to_alice, InvalidTransferInput)
    with wallet_app.app_context():
        first = transfer_points(alice_id, to_bob)

    # When
    with wallet_app.app_context():
        second = transfer_points(carol_id, to_alice)

    # Then
    assert isinstance(first, TransferSucceeded)
    assert isinstance(second, TransferSucceeded)


def test_transfer_when_balance_is_insufficient_rolls_back_every_change(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, bob_id, _ = _users(wallet_app)
    command = parse_transfer_request("Bob", "100001", "too_large_request")
    assert not isinstance(command, InvalidTransferInput)

    # When
    with wallet_app.app_context():
        result = transfer_points(alice_id, command)

    # Then
    assert isinstance(result, InsufficientFunds)
    with wallet_app.app_context():
        stored_alice = db.session.get(User, alice_id)
        stored_bob = db.session.get(User, bob_id)
        assert stored_alice is not None
        assert stored_alice.point_balance == 100_000
        assert stored_bob is not None
        assert stored_bob.point_balance == 100_000
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 0


def test_transfer_when_recipient_becomes_inactive_rolls_back_debit_and_ledger(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, bob_id, _ = _users(wallet_app)
    with wallet_app.app_context():
        stored_bob = db.session.get(User, bob_id)
        assert stored_bob is not None
        stored_bob.status = UserStatus.SUSPENDED
        db.session.commit()
    command = parse_transfer_request("Bob", "500", "inactive_recipient")
    assert not isinstance(command, InvalidTransferInput)

    # When
    with wallet_app.app_context():
        result = transfer_points(alice_id, command)

    # Then
    assert isinstance(result, RecipientUnavailable)
    with wallet_app.app_context():
        stored_alice = db.session.get(User, alice_id)
        stored_bob = db.session.get(User, bob_id)
        assert stored_alice is not None
        assert stored_alice.point_balance == 100_000
        assert stored_bob is not None
        assert stored_bob.point_balance == 100_000
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 0


def test_transfer_when_sender_is_inactive_rejects_without_ledger(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, _, _ = _users(wallet_app)
    with wallet_app.app_context():
        stored_alice = db.session.get(User, alice_id)
        assert stored_alice is not None
        stored_alice.status = UserStatus.SUSPENDED
        db.session.commit()
    command = parse_transfer_request("Bob", "500", "inactive_sender_01")
    assert not isinstance(command, InvalidTransferInput)

    # When
    with wallet_app.app_context():
        result = transfer_points(alice_id, command)

    # Then
    assert isinstance(result, SenderUnavailable)
    with wallet_app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 0


def test_transfer_when_recipient_is_sender_rejects_without_ledger(
    wallet_app: Flask,
) -> None:
    # Given
    alice_id, _, _ = _users(wallet_app)
    command = parse_transfer_request("Alice", "500", "self_transfer_key")
    assert not isinstance(command, InvalidTransferInput)

    # When
    with wallet_app.app_context():
        result = transfer_points(alice_id, command)

    # Then
    assert isinstance(result, SelfTransfer)
    with wallet_app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 0
