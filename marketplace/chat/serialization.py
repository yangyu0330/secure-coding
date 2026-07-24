"""Safe public chat message serialization."""

from __future__ import annotations

from datetime import UTC
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from marketplace.models import ChatMessage


class MessagePayload(TypedDict):
    """Non-sensitive message fields exposed to clients."""
    id: str
    sender_id: str
    recipient_id: str | None
    scope: str
    body: str
    created_at: str


def serialize_message(message: ChatMessage) -> MessagePayload:
    """Expose only fields required by chat clients."""
    timestamp = message.created_at
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    return {
        "id": str(message.id),
        "sender_id": str(message.sender_id),
        "recipient_id": (
            str(message.recipient_id) if message.recipient_id is not None else None
        ),
        "scope": message.kind.value,
        "body": message.body,
        "created_at": timestamp.astimezone(UTC).isoformat(),
    }
