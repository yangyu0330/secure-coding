"""Authenticated Socket.IO chat event handlers."""

from __future__ import annotations

import uuid
from time import monotonic
from typing import Protocol, TypedDict

import flask_socketio
from flask import session
from flask_socketio import SocketIO

from marketplace.chat.rate_limit import MessageRateLimiter
from marketplace.chat.schemas import JsonValue, parse_direct, parse_global
from marketplace.chat.serialization import serialize_message
from marketplace.extensions import db
from marketplace.models import ChatKind, ChatMessage, User, UserStatus


class Clock(Protocol):
    """Return monotonic seconds for deterministic rate limiting."""

    def __call__(self) -> float:
        """Return the current monotonic instant."""
        ...


class Ack(TypedDict, total=False):
    """Safe event acknowledgement."""

    ok: bool
    error: str


def _user_room(user_id: uuid.UUID) -> str:
    return f"user:{user_id}"


def _active_session_user() -> User | None:
    raw_user_id = session.get("_user_id")
    raw_version = session.get("session_version")
    if not isinstance(raw_user_id, str) or not isinstance(raw_version, int):
        return None
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError:
        return None
    user = db.session.get(User, user_id)
    if (
        user is None
        or user.status is not UserStatus.ACTIVE
        or user.session_version != raw_version
    ):
        return None
    return user


class ChatHandlers:
    """Own event behavior and per-user rate state for one Socket.IO server."""

    def __init__(self, socketio: SocketIO, clock: Clock) -> None:
        """Create handlers with isolated rate state."""
        self._socketio = socketio
        self._limiter = MessageRateLimiter(clock)

    def connect(self, auth: JsonValue = None) -> bool | None:
        """Authenticate and join only server-derived rooms."""
        del auth
        user = _active_session_user()
        if user is None:
            return False
        flask_socketio.join_room("global")
        flask_socketio.join_room(_user_room(user.id))
        return None

    @staticmethod
    def _require_user() -> User | None:
        user = _active_session_user()
        if user is None:
            flask_socketio.disconnect()
        return user

    def send_global(self, payload: JsonValue = None) -> Ack:
        """Persist and publish a validated global message."""
        user = self._require_user()
        if user is None:
            return {"ok": False, "error": "unauthorized"}
        parsed = parse_global(payload)
        if parsed is None:
            return {"ok": False, "error": "invalid_payload"}
        if not self._limiter.allow(user.id):
            return {"ok": False, "error": "rate_limited"}
        message = ChatMessage()
        message.sender_id = user.id
        message.recipient_id = None
        message.kind = ChatKind.GLOBAL
        message.body = parsed.body
        db.session.add(message)
        db.session.commit()
        flask_socketio.emit("chat_message", serialize_message(message), to="global")
        return {"ok": True}

    def send_direct(self, payload: JsonValue = None) -> Ack:
        """Persist and publish a validated direct message."""
        user = self._require_user()
        if user is None:
            return {"ok": False, "error": "unauthorized"}
        parsed = parse_direct(payload)
        if parsed is None:
            return {"ok": False, "error": "invalid_payload"}
        recipient = db.session.get(User, parsed.recipient_id)
        if (
            parsed.recipient_id == user.id
            or recipient is None
            or recipient.status is not UserStatus.ACTIVE
        ):
            return {"ok": False, "error": "invalid_recipient"}
        if not self._limiter.allow(user.id):
            return {"ok": False, "error": "rate_limited"}
        message = ChatMessage()
        message.sender_id = user.id
        message.recipient_id = recipient.id
        message.kind = ChatKind.DIRECT
        message.body = parsed.body
        db.session.add(message)
        db.session.commit()
        serialized = serialize_message(message)
        flask_socketio.emit("chat_message", serialized, to=_user_room(user.id))
        flask_socketio.emit("chat_message", serialized, to=_user_room(recipient.id))
        return {"ok": True}

    def register(self) -> None:
        """Attach this handler set to the default namespace."""
        self._socketio.on_event("connect", self.connect)
        self._socketio.on_event("send_global", self.send_global)
        self._socketio.on_event("send_direct", self.send_direct)


def register_chat_handlers(
    socketio: SocketIO,
    *,
    clock: Clock | None = None,
) -> None:
    """Register authenticated chat handlers on a Socket.IO extension."""
    ChatHandlers(socketio, clock or monotonic).register()
