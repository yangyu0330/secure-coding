"""Strict parsers for untrusted chat event payloads."""

from __future__ import annotations

import unicodedata
import uuid
from dataclasses import dataclass
from typing import Final

type JsonValue = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)
MAX_BODY_LENGTH: Final = 500


@dataclass(frozen=True, slots=True)
class GlobalMessage:
    """Parsed global message input."""

    body: str


@dataclass(frozen=True, slots=True)
class DirectMessage:
    """Parsed direct message input."""

    body: str
    recipient_id: uuid.UUID


def _body(value: JsonValue) -> str | None:
    if not isinstance(value, str):
        return None
    body = value.strip()
    if not 1 <= len(body) <= MAX_BODY_LENGTH:
        return None
    if any(unicodedata.category(character).startswith("C") for character in body):
        return None
    return body


def parse_global(payload: JsonValue) -> GlobalMessage | None:
    """Parse an exact global-message schema."""
    if not isinstance(payload, dict) or set(payload) != {"body"}:
        return None
    body = _body(payload["body"])
    return GlobalMessage(body) if body is not None else None


def parse_direct(payload: JsonValue) -> DirectMessage | None:
    """Parse an exact direct-message schema."""
    if not isinstance(payload, dict) or set(payload) != {"body", "recipient_id"}:
        return None
    body = _body(payload["body"])
    raw_recipient = payload["recipient_id"]
    if body is None or not isinstance(raw_recipient, str):
        return None
    try:
        recipient_id = uuid.UUID(raw_recipient)
    except ValueError:
        return None
    return DirectMessage(body=body, recipient_id=recipient_id)
