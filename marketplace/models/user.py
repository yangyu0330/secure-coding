"""User identity and authentication state."""

from __future__ import annotations

import unicodedata
import uuid
from datetime import datetime
from typing import Final

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import CheckConstraint, Enum, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from marketplace.models.base import Model, TimestampMixin
from marketplace.models.enums import UserRole, UserStatus

DEFAULT_BALANCE: Final = 100_000
PASSWORD_HASHER: Final = PasswordHasher()


def normalize_username(username: str) -> str:
    """Return the canonical username used for uniqueness checks."""
    return unicodedata.normalize("NFKC", username).strip().casefold()


class User(TimestampMixin, Model):
    """Mutable ORM entity for credentials, authorization, and session state."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("point_balance >= 0", name="ck_users_nonnegative_balance"),
        CheckConstraint("failed_login_count >= 0", name="ck_users_nonnegative_failures"),
        Index("ix_users_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(80), nullable=False)
    normalized_username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    bio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False), nullable=False, default=UserRole.USER
    )
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus, native_enum=False), nullable=False, default=UserStatus.ACTIVE
    )
    point_balance: Mapped[int] = mapped_column(nullable=False, default=DEFAULT_BALANCE)
    failed_login_count: Mapped[int] = mapped_column(nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(nullable=True)
    reauthenticated_at: Mapped[datetime | None] = mapped_column(nullable=True)
    session_version: Mapped[int] = mapped_column(nullable=False, default=1)

    @classmethod
    def with_password(cls, username: str, password: str) -> User:
        """Construct a user without retaining plaintext credentials."""
        normalized = normalize_username(username)
        user = cls()
        user.username = username.strip()
        user.normalized_username = normalized
        user.password_hash = PASSWORD_HASHER.hash(password)
        return user

    def verify_password(self, password: str) -> bool:
        """Verify a candidate against the stored Argon2 hash."""
        try:
            return PASSWORD_HASHER.verify(self.password_hash, password)
        except (InvalidHashError, VerifyMismatchError):
            return False

    @property
    def is_active(self) -> bool:
        """Allow Flask-Login only for non-suspended users."""
        return self.status is UserStatus.ACTIVE

    @property
    def is_authenticated(self) -> bool:
        """Represent a loaded user as authenticated."""
        return True

    @property
    def is_anonymous(self) -> bool:
        """Represent a loaded user as non-anonymous."""
        return False

    def get_id(self) -> str:
        """Return the UUID form Flask-Login persists in the session."""
        return str(self.id)
