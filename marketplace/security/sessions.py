"""Flask-Login account and session revocation hooks."""

from __future__ import annotations

import uuid

from flask import Flask, session
from flask_login import logout_user

from marketplace.extensions import db, login_manager
from marketplace.models import User, UserStatus


@login_manager.user_loader
def load_user(raw_user_id: str) -> User | None:
    """Load only active accounts into an authenticated request."""
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError:
        return None
    user = db.session.get(User, user_id)
    if user is None or user.status is UserStatus.SUSPENDED:
        return None
    return user


def register_session_hooks(app: Flask) -> None:
    """Invalidate sessions after security state changes."""

    @app.before_request
    def reject_stale_session() -> None:
        raw_user_id = session.get("_user_id")
        raw_version = session.get("session_version")
        if raw_user_id is None:
            return
        if not isinstance(raw_user_id, str) or type(raw_version) is not int:
            _ = logout_user()
            session.clear()
            return
        try:
            user_id = uuid.UUID(raw_user_id)
        except ValueError:
            _ = logout_user()
            session.clear()
            return
        user = db.session.get(User, user_id)
        session_is_current = (
            user is not None
            and user.status is UserStatus.ACTIVE
            and user.session_version == raw_version
        )
        if not session_is_current:
            _ = logout_user()
            session.clear()
