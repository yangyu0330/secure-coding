from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from typing import override

import pytest
from flask import Flask
from flask.testing import FlaskClient
from marketplace import create_app
from marketplace.auth.services import AuthClock
from marketplace.config import RuntimeOverrides
from marketplace.extensions import db
from marketplace.models import Product, User, UserRole


class ModerationClock(AuthClock):
    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    @override
    def now(self) -> datetime:
        return self.instant


@pytest.fixture
def moderation_app(tmp_path: Path) -> Generator[Flask]:
    database_path = tmp_path / "moderation.sqlite"
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-only-moderation-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "TESTING": True,
    }
    app = create_app("testing", overrides)
    app.extensions["auth_clock"] = ModerationClock(
        datetime(2026, 7, 24, 3, 0, tzinfo=UTC)
    )
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def moderation_client(moderation_app: Flask) -> FlaskClient:
    return moderation_app.test_client()


def add_user(app: Flask, username: str, *, admin: bool = False) -> uuid.UUID:
    with app.app_context():
        user = User.with_password(username, "Long-password-123")
        if admin:
            user.role = UserRole.ADMIN
        db.session.add(user)
        db.session.commit()
        return user.id


def add_product(app: Flask, seller_id: uuid.UUID) -> uuid.UUID:
    with app.app_context():
        product = Product()
        product.seller_id = seller_id
        product.title = "검증용 상품"
        product.description = "신고 기능 검증용 설명"
        product.price_points = 10_000
        product.is_active = True
        db.session.add(product)
        db.session.commit()
        return product.id


def login(client: FlaskClient, user_id: uuid.UUID, *, recent: bool = False) -> None:
    proof = "2026-07-24T03:00:00" if recent else None
    with client.session_transaction() as client_session:
        client_session["_user_id"] = str(user_id)
        client_session["_fresh"] = True
        client_session["session_version"] = 1
        if proof is not None:
            client_session["reauthenticated_at"] = proof
            client_session["reauth_session_version"] = 1


def mark_reauthenticated(app: Flask, user_id: uuid.UUID) -> None:
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user is not None
        user.reauthenticated_at = datetime(2026, 7, 24, 3, 0, tzinfo=UTC).replace(
            tzinfo=None
        )
        db.session.commit()
