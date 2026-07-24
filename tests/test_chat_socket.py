from __future__ import annotations

import uuid
from collections.abc import Generator
from dataclasses import dataclass

import pytest
from flask import Flask
from flask.testing import FlaskClient
from flask_socketio import SocketIOTestClient
from marketplace.chat import register_chat_handlers
from marketplace.extensions import db, socketio
from marketplace.models import ChatMessage, User, UserStatus


@dataclass(slots=True)
class ManualClock:
    """Mutable deterministic clock used to drive the sliding window."""

    now: float = 1_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@dataclass(frozen=True, slots=True)
class ChatUsers:
    alice_id: uuid.UUID
    bob_id: uuid.UUID
    carol_id: uuid.UUID
    suspended_id: uuid.UUID


def _login(client: FlaskClient, user_id: uuid.UUID, session_version: int = 1) -> None:
    with client.session_transaction() as client_session:
        client_session["_user_id"] = str(user_id)
        client_session["_fresh"] = True
        client_session["session_version"] = session_version


@pytest.fixture
def chat_users(app: Flask) -> ChatUsers:
    # Given
    with app.app_context():
        alice = User.with_password("Alice", "valid-password")
        bob = User.with_password("Bob", "valid-password")
        carol = User.with_password("Carol", "valid-password")
        suspended = User.with_password("Suspended", "valid-password")
        suspended.status = UserStatus.SUSPENDED
        db.session.add_all([alice, bob, carol, suspended])
        db.session.commit()
        return ChatUsers(alice.id, bob.id, carol.id, suspended.id)


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock()


@pytest.fixture
def clients(
    app: Flask,
    chat_users: ChatUsers,
    clock: ManualClock,
) -> Generator[tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient]]:
    # Given
    register_chat_handlers(socketio, clock=clock)
    http_clients = [app.test_client() for _ in range(3)]
    for http_client, user_id in zip(
        http_clients,
        (chat_users.alice_id, chat_users.bob_id, chat_users.carol_id),
        strict=True,
    ):
        _login(http_client, user_id)
    socket_clients = tuple(
        socketio.test_client(app, flask_test_client=http_client) for http_client in http_clients
    )
    assert len(socket_clients) == 3
    alice, bob, carol = socket_clients
    try:
        yield alice, bob, carol
    finally:
        for socket_client in socket_clients:
            if socket_client.is_connected():
                socket_client.disconnect()


def test_connect_when_anonymous_or_suspended_is_rejected(
    app: Flask,
    chat_users: ChatUsers,
    clock: ManualClock,
) -> None:
    # Given
    register_chat_handlers(socketio, clock=clock)
    anonymous_http = app.test_client()
    suspended_http = app.test_client()
    _login(suspended_http, chat_users.suspended_id)

    # When
    anonymous = socketio.test_client(app, flask_test_client=anonymous_http)
    suspended = socketio.test_client(app, flask_test_client=suspended_http)

    # Then
    assert anonymous.is_connected() is False
    assert suspended.is_connected() is False


def test_global_when_client_supplies_sender_field_is_rejected_without_delivery_or_write(
    app: Flask,
    chat_users: ChatUsers,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
) -> None:
    # Given
    alice, bob, carol = clients
    payload = {"body": " hello everyone ", "sender": str(chat_users.carol_id)}

    # When
    ack = alice.emit("send_global", payload, callback=True)

    # Then
    assert ack == {"ok": False, "error": "invalid_payload"}
    assert alice.get_received() == []
    assert bob.get_received() == []
    assert carol.get_received() == []
    with app.app_context():
        assert db.session.query(ChatMessage).count() == 0


def test_global_when_valid_reaches_global_room_and_preserves_xss_as_text(
    app: Flask,
    chat_users: ChatUsers,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
) -> None:
    # Given
    alice, bob, carol = clients
    body = "<img src=x onerror=alert(1)>"

    # When
    ack = alice.emit("send_global", {"body": body}, callback=True)

    # Then
    assert ack == {"ok": True}
    for socket_client in (alice, bob, carol):
        received = socket_client.get_received()
        assert [event["name"] for event in received] == ["chat_message"]
        assert received[0]["args"][0]["body"] == body
        assert received[0]["args"][0]["sender_id"] == str(chat_users.alice_id)
    with app.app_context():
        row = db.session.query(ChatMessage).one()
        assert row.sender_id == chat_users.alice_id
        assert row.body == body


def test_direct_when_sent_reaches_only_sender_and_recipient(
    app: Flask,
    chat_users: ChatUsers,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
) -> None:
    # Given
    alice, bob, carol = clients

    # When
    ack = alice.emit(
        "send_direct",
        {"body": "private", "recipient_id": str(chat_users.bob_id)},
        callback=True,
    )

    # Then
    assert ack == {"ok": True}
    assert [event["name"] for event in alice.get_received()] == ["chat_message"]
    assert [event["name"] for event in bob.get_received()] == ["chat_message"]
    assert carol.get_received() == []
    with app.app_context():
        row = db.session.query(ChatMessage).one()
        assert row.sender_id == chat_users.alice_id
        assert row.recipient_id == chat_users.bob_id


@pytest.mark.parametrize(
    ("event", "payload"),
    [
        ("send_global", None),
        ("send_global", []),
        ("send_global", {"body": ""}),
        ("send_global", {"body": "a" * 501}),
        ("send_global", {"body": "hello\x00world"}),
        ("send_direct", {"body": "hello", "recipient_id": "not-a-uuid"}),
        ("send_direct", {"body": "hello"}),
    ],
)
def test_message_when_schema_is_invalid_is_rejected_without_write(
    app: Flask,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
    event: str,
    payload: str | list[str] | dict[str, str] | None,
) -> None:
    # Given
    alice, _, _ = clients

    # When
    ack = alice.emit(event, payload, callback=True)

    # Then
    assert ack == {"ok": False, "error": "invalid_payload"}
    with app.app_context():
        assert db.session.query(ChatMessage).count() == 0


def test_direct_when_recipient_is_self_missing_or_suspended_is_rejected(
    app: Flask,
    chat_users: ChatUsers,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
) -> None:
    # Given
    alice, _, _ = clients
    recipient_ids = (
        chat_users.alice_id,
        uuid.uuid4(),
        chat_users.suspended_id,
    )

    # When
    acknowledgements = [
        alice.emit(
            "send_direct",
            {"body": "hello", "recipient_id": str(recipient_id)},
            callback=True,
        )
        for recipient_id in recipient_ids
    ]

    # Then
    assert acknowledgements == [
        {"ok": False, "error": "invalid_recipient"},
        {"ok": False, "error": "invalid_recipient"},
        {"ok": False, "error": "invalid_recipient"},
    ]
    with app.app_context():
        assert db.session.query(ChatMessage).count() == 0


def test_message_when_sixth_arrives_in_window_is_rate_limited_without_write(
    app: Flask,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
    clock: ManualClock,
) -> None:
    # Given
    alice, _, _ = clients

    # When
    acknowledgements = [
        alice.emit("send_global", {"body": f"message-{index}"}, callback=True)
        for index in range(6)
    ]

    # Then
    assert acknowledgements[:5] == [{"ok": True}] * 5
    assert acknowledgements[5] == {"ok": False, "error": "rate_limited"}
    with app.app_context():
        assert db.session.query(ChatMessage).count() == 5

    # Given / When
    clock.advance(10.001)
    retry_ack = alice.emit("send_global", {"body": "after-window"}, callback=True)

    # Then
    assert retry_ack == {"ok": True}


def test_message_when_connected_session_becomes_suspended_is_disconnected_without_write(
    app: Flask,
    chat_users: ChatUsers,
    clients: tuple[SocketIOTestClient, SocketIOTestClient, SocketIOTestClient],
) -> None:
    # Given
    alice, _, _ = clients
    with app.app_context():
        user = db.session.get(User, chat_users.alice_id)
        assert user is not None
        user.status = UserStatus.SUSPENDED
        db.session.commit()

    # When
    _ = alice.emit("send_global", {"body": "must not persist"})

    # Then
    assert alice.is_connected() is False
    with app.app_context():
        assert db.session.query(ChatMessage).count() == 0
