"""Credential verification and session-proof services."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Final, Protocol, runtime_checkable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from flask import current_app, session
from sqlalchemy import select

from marketplace.extensions import db
from marketplace.models import User, UserStatus, normalize_username

LOCK_FAILURES: Final = 5
LOCK_WINDOW: Final = timedelta(minutes=15)
REAUTH_WINDOW: Final = timedelta(minutes=10)
_DUMMY_HASH: Final = PasswordHasher().hash("not-a-real-user-password")


@runtime_checkable
class AuthClock(Protocol):
    """Provide an injectable authentication clock."""

    def now(self) -> datetime:
        """Return the current UTC instant."""
        ...


class SystemAuthClock:
    """Provide production UTC time."""

    def now(self) -> datetime:
        """Return the current UTC instant."""
        return datetime.now(UTC)


def auth_now() -> datetime:
    """Read the application clock as a timezone-naive UTC database instant."""
    configured = current_app.extensions.get("auth_clock")
    clock: AuthClock = configured if isinstance(configured, AuthClock) else SystemAuthClock()
    return clock.now().astimezone(UTC).replace(tzinfo=None)


def authenticate(username: str, password: str) -> User | None:
    """Authenticate an active account while enforcing its persistent lock window."""
    now = auth_now()
    normalized = normalize_username(username)
    user = db.session.scalar(select(User).where(User.normalized_username == normalized))
    if user is None:
        _verify_dummy(password)
        return None
    if user.status is not UserStatus.ACTIVE:
        _verify_dummy(password)
        return None
    if user.locked_until is not None and user.locked_until <= now:
        user.failed_login_count = 0
        user.locked_until = None
    if (
        user.failed_login_count >= LOCK_FAILURES
        and user.locked_until is not None
        and user.locked_until > now
    ):
        _verify_dummy(password)
        return None
    if not user.verify_password(password):
        _record_failure(user, now)
        db.session.commit()
        return None
    user.failed_login_count = 0
    user.locked_until = None
    db.session.commit()
    return user


def establish_session(user: User) -> None:
    """Clear attacker-controlled state and establish a fresh versioned session."""
    session.clear()
    session["_user_id"] = user.get_id()
    session["_fresh"] = True
    session["session_version"] = user.session_version
    session["nonce"] = secrets.token_urlsafe(32)
    session["last_authenticated_at"] = auth_now().isoformat()


def record_reauthentication(user: User) -> None:
    """Persist and bind a recent password proof to the current session."""
    now = auth_now()
    user.reauthenticated_at = now
    db.session.commit()
    session["reauthenticated_at"] = now.isoformat()
    session["reauth_session_version"] = user.session_version


def has_recent_reauthentication(user: User) -> bool:
    """Return whether both user state and this session carry a recent proof."""
    raw_proof = session.get("reauthenticated_at")
    raw_version = session.get("reauth_session_version")
    if not isinstance(raw_proof, str) or raw_version != user.session_version:
        return False
    try:
        session_proof = datetime.fromisoformat(raw_proof)
    except ValueError:
        return False
    user_proof = user.reauthenticated_at
    if user_proof is None or session_proof != user_proof:
        return False
    age = auth_now() - user_proof
    return timedelta(0) <= age <= REAUTH_WINDOW


def change_password(user: User, password: str) -> None:
    """Replace the Argon2 hash and revoke every prior session version."""
    user.password_hash = User.with_password(user.username, password).password_hash
    user.session_version += 1
    user.reauthenticated_at = None
    db.session.commit()
    establish_session(user)


def _record_failure(user: User, now: datetime) -> None:
    user.failed_login_count += 1
    if user.failed_login_count >= LOCK_FAILURES:
        user.locked_until = now + LOCK_WINDOW


def _verify_dummy(password: str) -> None:
    try:
        _ = PasswordHasher().verify(_DUMMY_HASH, password)
    except (InvalidHashError, VerifyMismatchError):
        return
