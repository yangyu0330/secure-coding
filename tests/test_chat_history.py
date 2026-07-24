from __future__ import annotations

import uuid
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient
from marketplace.chat import chat_blueprint
from marketplace.extensions import db
from marketplace.models import ChatKind, ChatMessage, User, UserStatus


def _login(client: FlaskClient, user_id: uuid.UUID) -> None:
    with client.session_transaction() as client_session:
        client_session["_user_id"] = str(user_id)
        client_session["_fresh"] = True
        client_session["session_version"] = 1


def test_direct_history_when_requested_contains_only_authenticated_thread(app: Flask) -> None:
    # Given
    if "chat" not in app.blueprints:
        app.register_blueprint(chat_blueprint)
    with app.app_context():
        alice = User.with_password("Alice", "valid-password")
        bob = User.with_password("Bob", "valid-password")
        carol = User.with_password("Carol", "valid-password")
        db.session.add_all([alice, bob, carol])
        db.session.flush()
        messages = []
        for sender_id, recipient_id, body in (
            (alice.id, bob.id, "alice-to-bob"),
            (bob.id, alice.id, "bob-to-alice"),
            (bob.id, carol.id, "bob-to-carol"),
        ):
            message = ChatMessage()
            message.sender_id = sender_id
            message.recipient_id = recipient_id
            message.kind = ChatKind.DIRECT
            message.body = body
            messages.append(message)
        db.session.add_all(messages)
        db.session.commit()
        alice_id, bob_id = alice.id, bob.id
    client = app.test_client()
    _login(client, alice_id)

    # When
    response = client.get(f"/chat/history/direct/{bob_id}")

    # Then
    assert response.status_code == 200
    payload = response.get_json()
    assert [message["body"] for message in payload["messages"]] == [
        "alice-to-bob",
        "bob-to-alice",
    ]
    assert "bob-to-carol" not in response.get_data(as_text=True)


def test_chat_page_when_authenticated_loads_same_origin_client_without_identity_fields(
    app: Flask,
) -> None:
    # Given
    if "chat" not in app.blueprints:
        app.register_blueprint(chat_blueprint)
    with app.app_context():
        alice = User.with_password("Alice", "valid-password")
        bob = User.with_password("Bob", "valid-password")
        suspended = User.with_password("Suspended", "valid-password")
        suspended.status = UserStatus.SUSPENDED
        db.session.add_all([alice, bob, suspended])
        db.session.commit()
        alice_id, bob_id, suspended_id = alice.id, bob.id, suspended.id
    client = app.test_client()
    _login(client, alice_id)

    # When
    response = client.get("/chat")

    # Then
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "/static/vendor/socket.io.min.js" in body
    assert "/static/js/chat.js" in body
    assert "/socket.io/socket.io.js" not in body
    assert "sender" not in body.casefold()
    assert "data-chat-scope" in body
    assert "data-chat-recipient" in body
    assert f'value="{bob_id}"' in body
    assert f'value="{alice_id}"' not in body
    assert f'value="{suspended_id}"' not in body


def test_chat_page_when_real_factory_is_used_renders_registered_template(app: Flask) -> None:
    # Given
    assert "chat" in app.blueprints
    with app.app_context():
        alice = User.with_password("FactoryAlice", "valid-password")
        bob = User.with_password("FactoryBob", "valid-password")
        db.session.add_all([alice, bob])
        db.session.commit()
        alice_id = alice.id
    client = app.test_client()
    _login(client, alice_id)

    # When
    response = client.get("/chat")

    # Then
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b"data-chat-scope" in response.data
    assert b"FactoryBob" in response.data


def test_chat_socket_io_client_asset_is_served_locally_as_javascript(app: Flask) -> None:
    # When
    response = app.test_client().get("/static/vendor/socket.io.min.js")

    # Then
    assert response.status_code == 200
    assert response.mimetype in {"application/javascript", "text/javascript"}
    assert b"Socket.IO v4.8.1" in response.data
    assert b"function" in response.data


def test_chat_client_when_loaded_supports_direct_history_and_uses_text_only_dom_sinks() -> None:
    # Given / When
    script = Path("marketplace/static/js/chat.js").read_text(encoding="utf-8")

    # Then
    assert '"send_direct"' in script
    assert "socket.emit(eventName" in script
    assert "/chat/history/direct/" in script
    assert ".textContent" in script
    assert "innerHTML" not in script
    assert "insertAdjacentHTML" not in script
