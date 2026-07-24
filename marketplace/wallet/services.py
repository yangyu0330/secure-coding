"""Atomic demo-point transfers and owner-scoped history."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from enum import StrEnum, unique
from typing import Final

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import aliased

from marketplace.extensions import db
from marketplace.models import User, UserStatus, WalletTransfer, normalize_username

AMOUNT_PATTERN: Final = re.compile(r"\A[1-9][0-9]{0,8}\Z", re.ASCII)
IDEMPOTENCY_PATTERN: Final = re.compile(r"\A[A-Za-z0-9_-]{16,64}\Z", re.ASCII)
USERNAME_PATTERN: Final = re.compile(r"\A[A-Za-z0-9_]{3,20}\Z", re.ASCII)


@dataclass(frozen=True, slots=True)
class TransferCommand:
    """Validated transfer input crossing the HTTP or CLI boundary."""

    recipient_username: str
    amount: int
    client_key: str


@dataclass(frozen=True, slots=True)
class InvalidTransferInput:
    """Indicate a malformed transfer boundary value without echoing it."""

    field: str


@dataclass(frozen=True, slots=True)
class TransferSucceeded:
    """Identify a committed ledger entry."""

    transfer_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class DuplicateTransfer:
    """Indicate that the sender already used this client key."""


@dataclass(frozen=True, slots=True)
class SenderUnavailable:
    """Indicate that the authenticated sender is no longer active."""


@dataclass(frozen=True, slots=True)
class RecipientUnavailable:
    """Indicate that the selected recipient cannot receive points."""


@dataclass(frozen=True, slots=True)
class SelfTransfer:
    """Indicate that sender and recipient resolve to one account."""


@dataclass(frozen=True, slots=True)
class InsufficientFunds:
    """Indicate that the conditional debit could not be applied."""


type TransferResult = (
    TransferSucceeded
    | DuplicateTransfer
    | SenderUnavailable
    | RecipientUnavailable
    | SelfTransfer
    | InsufficientFunds
)


@unique
class TransferDirection(StrEnum):
    """Owner-relative ledger direction."""

    SENT = "SENT"
    RECEIVED = "RECEIVED"


@dataclass(frozen=True, slots=True)
class TransferHistoryItem:
    """Safe owner-scoped transfer projection for templates."""

    transfer_id: uuid.UUID
    direction: TransferDirection
    counterparty: str
    amount: int
    created_at: str


def parse_transfer_request(
    raw_recipient: str,
    raw_amount: str,
    raw_client_key: str,
) -> TransferCommand | InvalidTransferInput:
    """Parse untrusted strings without Python integer coercion surprises."""
    recipient = raw_recipient.strip()
    if USERNAME_PATTERN.fullmatch(recipient) is None:
        return InvalidTransferInput(field="recipient")
    if AMOUNT_PATTERN.fullmatch(raw_amount) is None:
        return InvalidTransferInput(field="amount")
    if IDEMPOTENCY_PATTERN.fullmatch(raw_client_key) is None:
        return InvalidTransferInput(field="idempotency_key")
    return TransferCommand(
        recipient_username=normalize_username(recipient),
        amount=int(raw_amount),
        client_key=raw_client_key,
    )


def transfer_points(  # noqa: PLR0911
    sender_id: uuid.UUID,
    command: TransferCommand,
) -> TransferResult:
    """Serialize SQLite writers and atomically move demo points.

    SQLite has no row-level ``FOR UPDATE`` lock. ``BEGIN IMMEDIATE`` acquires
    the database write reservation before any balance read, so competing
    requests observe the previously committed debit rather than a stale
    snapshot. The conditional debit remains the final balance guard.
    """
    transfer_id = uuid.uuid4()
    scoped_key = _scoped_idempotency_key(sender_id, command.client_key)
    with db.engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        sender = connection.execute(
            select(User.id, User.status).where(User.id == sender_id)
        ).one_or_none()
        if sender is None or sender.status is not UserStatus.ACTIVE:
            connection.rollback()
            return SenderUnavailable()
        recipient = connection.execute(
            select(User.id, User.status).where(
                User.normalized_username == command.recipient_username
            )
        ).one_or_none()
        if recipient is None or recipient.status is not UserStatus.ACTIVE:
            connection.rollback()
            return RecipientUnavailable()
        if recipient.id == sender_id:
            connection.rollback()
            return SelfTransfer()

        reserved = connection.execute(
            sqlite_insert(WalletTransfer)
            .values(
                id=transfer_id,
                sender_id=sender_id,
                recipient_id=recipient.id,
                amount=command.amount,
                idempotency_key=scoped_key,
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
        )
        if reserved.rowcount != 1:
            connection.rollback()
            return DuplicateTransfer()

        debited = connection.execute(
            update(User)
            .where(
                User.id == sender_id,
                User.status == UserStatus.ACTIVE,
                User.point_balance >= command.amount,
            )
            .values(point_balance=User.point_balance - command.amount)
        )
        if debited.rowcount != 1:
            connection.rollback()
            return InsufficientFunds()
        credited = connection.execute(
            update(User)
            .where(User.id == recipient.id, User.status == UserStatus.ACTIVE)
            .values(point_balance=User.point_balance + command.amount)
        )
        if credited.rowcount != 1:
            connection.rollback()
            return RecipientUnavailable()
        connection.commit()
        return TransferSucceeded(transfer_id=transfer_id)


def list_transfer_history(user_id: uuid.UUID) -> list[TransferHistoryItem]:
    """Return only transfers where the requester is sender or recipient."""
    sender = aliased(User)
    recipient = aliased(User)
    rows = db.session.execute(
        select(WalletTransfer, sender.username, recipient.username)
        .join(sender, WalletTransfer.sender_id == sender.id)
        .join(recipient, WalletTransfer.recipient_id == recipient.id)
        .where(
            (WalletTransfer.sender_id == user_id) | (WalletTransfer.recipient_id == user_id)
        )
        .order_by(WalletTransfer.created_at.desc())
        .limit(100)
    )
    history: list[TransferHistoryItem] = []
    for transfer, sender_name, recipient_name in rows:
        direction = (
            TransferDirection.SENT
            if transfer.sender_id == user_id
            else TransferDirection.RECEIVED
        )
        counterparty = (
            recipient_name if direction is TransferDirection.SENT else sender_name
        )
        history.append(
            TransferHistoryItem(
                transfer_id=transfer.id,
                direction=direction,
                counterparty=counterparty,
                amount=transfer.amount,
                created_at=transfer.created_at.isoformat(),
            )
        )
    return history


def result_message(result: TransferResult) -> tuple[str, str]:
    """Map typed outcomes to non-sensitive flash message tokens."""
    match result:
        case TransferSucceeded():
            return "transfer_completed", "success"
        case DuplicateTransfer():
            return "transfer_already_processed", "info"
        case SenderUnavailable():
            return "transfer_unavailable", "error"
        case RecipientUnavailable():
            return "recipient_unavailable", "error"
        case SelfTransfer():
            return "invalid_transfer", "error"
        case InsufficientFunds():
            return "insufficient_points", "error"


def _scoped_idempotency_key(sender_id: uuid.UUID, client_key: str) -> str:
    payload = sender_id.bytes + b"\x00" + client_key.encode("ascii")
    return hashlib.sha256(payload, usedforsecurity=True).hexdigest()
