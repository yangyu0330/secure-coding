"""Authorized chat page and history queries."""

from __future__ import annotations

import uuid

from flask import Blueprint, Response, abort, jsonify, render_template, session
from sqlalchemy import and_, or_, select

from marketplace.chat.serialization import MessagePayload, serialize_message
from marketplace.extensions import db
from marketplace.models import ChatKind, ChatMessage, User, UserStatus

chat_blueprint = Blueprint("chat", __name__, url_prefix="/chat")


def _active_user() -> User:
    raw_user_id = session.get("_user_id")
    raw_version = session.get("session_version")
    if not isinstance(raw_user_id, str) or not isinstance(raw_version, int):
        abort(401)
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError:
        abort(401)
    user = db.session.get(User, user_id)
    if (
        user is None
        or user.status is not UserStatus.ACTIVE
        or user.session_version != raw_version
    ):
        abort(401)
    return user


def _response(messages: list[ChatMessage]) -> Response:
    payload: list[MessagePayload] = [serialize_message(message) for message in messages]
    return jsonify({"messages": payload})


@chat_blueprint.get("")
def index() -> str:
    """Render the same-origin authenticated chat client."""
    user = _active_user()
    peers = db.session.scalars(
        select(User)
        .where(
            User.status == UserStatus.ACTIVE,
            User.id != user.id,
        )
        .order_by(User.username.asc(), User.id)
        .limit(100)
    ).all()
    return render_template("chat/index.html", peers=peers)


@chat_blueprint.get("/history/global")
def global_history() -> Response:
    """Return recent global messages."""
    _ = _active_user()
    messages = db.session.scalars(
        select(ChatMessage)
        .where(ChatMessage.kind == ChatKind.GLOBAL)
        .order_by(ChatMessage.created_at.asc())
        .limit(100)
    ).all()
    return _response(list(messages))


@chat_blueprint.get("/history/direct/<uuid:other_id>")
def direct_history(other_id: uuid.UUID) -> Response:
    """Return only the current user's direct thread with another active user."""
    user = _active_user()
    other = db.session.get(User, other_id)
    if other is None or other.status is not UserStatus.ACTIVE or other.id == user.id:
        abort(404)
    messages = db.session.scalars(
        select(ChatMessage)
        .where(
            ChatMessage.kind == ChatKind.DIRECT,
            or_(
                and_(
                    ChatMessage.sender_id == user.id,
                    ChatMessage.recipient_id == other.id,
                ),
                and_(
                    ChatMessage.sender_id == other.id,
                    ChatMessage.recipient_id == user.id,
                ),
            ),
        )
        .order_by(ChatMessage.created_at.asc())
        .limit(100)
    ).all()
    return _response(list(messages))
