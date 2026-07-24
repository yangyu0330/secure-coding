from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from marketplace import create_app
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import User, WalletTransfer
from marketplace.wallet.services import (
    InsufficientFunds,
    TransferCommand,
    TransferSucceeded,
    parse_transfer_request,
    transfer_points,
)


def test_transfer_when_competing_for_same_balance_prevents_double_spend(
    tmp_path: Path,
) -> None:
    # Given
    database_path = tmp_path / "wallet-concurrency.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-wallet-concurrency-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    with app.app_context():
        db.create_all()
        sender = User.with_password("Sender", "Long-password-123")
        first_recipient = User.with_password("First", "Long-password-456")
        second_recipient = User.with_password("Second", "Long-password-789")
        sender.point_balance = 100
        db.session.add_all([sender, first_recipient, second_recipient])
        db.session.commit()
        sender_id = sender.id
        initial_total = db.session.scalar(db.select(db.func.sum(User.point_balance)))
    commands = [
        parse_transfer_request("First", "80", "concurrent_key_01"),
        parse_transfer_request("Second", "80", "concurrent_key_02"),
    ]
    assert all(isinstance(command, TransferCommand) for command in commands)
    barrier = Barrier(2)

    def attempt(command: TransferCommand) -> TransferSucceeded | InsufficientFunds:
        with app.app_context():
            barrier.wait()
            result = transfer_points(sender_id, command)
            assert isinstance(result, (TransferSucceeded, InsufficientFunds))
            return result

    # When
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, commands))

    # Then
    assert sum(isinstance(result, TransferSucceeded) for result in results) == 1
    assert sum(isinstance(result, InsufficientFunds) for result in results) == 1
    with app.app_context():
        users = list(db.session.scalars(db.select(User)))
        assert sum(user.point_balance for user in users) == initial_total
        stored_sender = db.session.get(User, sender_id)
        assert stored_sender is not None
        assert stored_sender.point_balance == 20
        assert db.session.scalar(db.select(db.func.count()).select_from(WalletTransfer)) == 1
