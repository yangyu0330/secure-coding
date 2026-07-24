"""Authorization decorators for account-sensitive routes."""

from __future__ import annotations

import uuid
from functools import wraps
from typing import TYPE_CHECKING

from flask import abort, redirect, session, url_for

from marketplace.auth.services import has_recent_reauthentication
from marketplace.extensions import db
from marketplace.models import User, UserRole, UserStatus

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask.typing import ResponseReturnValue


def session_user() -> User | None:
    """Load the active user bound to the current versioned session."""
    raw_user_id = session.get("_user_id")
    raw_version = session.get("session_version")
    if not isinstance(raw_user_id, str) or not isinstance(raw_version, int):
        return None
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError:
        return None
    user = db.session.get(User, user_id)
    if user is None or user.status is not UserStatus.ACTIVE or user.session_version != raw_version:
        return None
    return user


def active_login_required[**P](
    view: Callable[P, ResponseReturnValue],
) -> Callable[P, ResponseReturnValue]:
    """Require an active account with a current session version."""

    @wraps(view)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> ResponseReturnValue:
        if session_user() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def recent_reauth_required[**P](
    view: Callable[P, ResponseReturnValue],
) -> Callable[P, ResponseReturnValue]:
    """Require a password proof from the previous ten minutes."""

    @wraps(view)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> ResponseReturnValue:
        user = session_user()
        if user is None:
            return redirect(url_for("auth.login"))
        if not has_recent_reauthentication(user):
            return redirect(url_for("auth.reauth"))
        return view(*args, **kwargs)

    return wrapped


def admin_required[**P](
    view: Callable[P, ResponseReturnValue],
) -> Callable[P, ResponseReturnValue]:
    """Require an active administrator with a current session version."""

    @wraps(view)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> ResponseReturnValue:
        user = session_user()
        if user is None or user.role is not UserRole.ADMIN:
            abort(403)
        return view(*args, **kwargs)

    return wrapped
