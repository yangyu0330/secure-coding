from __future__ import annotations

import uuid

import pytest
from flask import Flask
from marketplace.extensions import db
from marketplace.models import ChatKind, ChatMessage, User, UserStatus
from sqlalchemy.exc import IntegrityError


def test_password_when_user_is_created_is_argon2_and_verifiable(app: Flask) -> None:
    # Given / When
    with app.app_context():
        user = User.with_password("Alice", "correct horse battery staple")

        # Then
        assert user.password_hash.startswith("$argon2")
        assert "correct horse battery staple" not in user.password_hash
        assert user.verify_password("correct horse battery staple") is True
        assert user.verify_password("wrong password") is False


def test_username_when_normalized_duplicate_is_committed_is_rejected(app: Flask) -> None:
    # Given
    with app.app_context():
        db.session.add(User.with_password("Alice", "first-password"))
        db.session.commit()
        db.session.add(User.with_password("  ALICE  ", "second-password"))

        # When / Then
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_balance_when_negative_is_committed_is_rejected(app: Flask) -> None:
    # Given
    with app.app_context():
        user = User.with_password("Bob", "valid-password")
        user.point_balance = -1
        db.session.add(user)

        # When / Then
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_global_chat_when_recipient_is_set_is_rejected(app: Flask) -> None:
    # Given
    with app.app_context():
        sender = User.with_password("Sender", "valid-password")
        recipient = User.with_password("Recipient", "valid-password")
        db.session.add_all([sender, recipient])
        db.session.flush()
        message = ChatMessage()
        message.sender_id = sender.id
        message.recipient_id = recipient.id
        message.kind = ChatKind.GLOBAL
        message.body = "hello"
        db.session.add(message)

        # When / Then
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_suspended_user_when_loaded_for_session_is_rejected(app: Flask) -> None:
    # Given
    with app.app_context():
        user = User.with_password("Suspended", "valid-password")
        user.status = UserStatus.SUSPENDED
        db.session.add(user)
        db.session.commit()
        user_id = str(user.id)

    client = app.test_client()
    with client.session_transaction() as client_session:
        client_session["_user_id"] = user_id
        client_session["session_version"] = 1

    # When
    response = client.get("/health")

    # Then
    assert response.status_code == 200
    with client.session_transaction() as client_session:
        assert "_user_id" not in client_session


def test_session_when_version_is_stale_is_cleared(app: Flask) -> None:
    # Given
    with app.app_context():
        user = User.with_password("Current", "valid-password")
        user.session_version = 2
        db.session.add(user)
        db.session.commit()
        user_id = str(user.id)

    client = app.test_client()
    with client.session_transaction() as client_session:
        client_session["_user_id"] = user_id
        client_session["session_version"] = 1

    # When
    client.get("/health")

    # Then
    with client.session_transaction() as client_session:
        assert "_user_id" not in client_session


def test_user_ids_when_created_are_distinct_uuids(app: Flask) -> None:
    # Given / When
    with app.app_context():
        first = User.with_password("First", "valid-password")
        second = User.with_password("Second", "valid-password")
        db.session.add_all([first, second])
        db.session.commit()

        # Then
        assert isinstance(first.id, uuid.UUID)
        assert first.id != second.id
