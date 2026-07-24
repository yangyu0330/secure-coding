from __future__ import annotations

import logging

import pytest
from flask import Flask
from marketplace.extensions import db
from marketplace.models import User
from marketplace.security.logging import configure_logging


def test_child_logger_when_record_propagates_redacts_sensitive_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Given
    caplog.set_level(logging.INFO)
    configure_logging()

    # When
    logging.getLogger("marketplace.child").error(
        "password=plain-secret session=session-value csrf_token=csrf-value"
    )

    # Then
    assert "plain-secret" not in caplog.text
    assert "session-value" not in caplog.text
    assert "csrf-value" not in caplog.text
    assert "[REDACTED]" in caplog.text


def test_child_logger_when_authorization_and_suffixed_keys_are_logged_redacts_full_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Given
    caplog.set_level(logging.INFO)
    configure_logging()
    authorization = "authorization: Bearer actual-secret"
    session_and_csrf = "session_id=session-secret csrf_token=csrf-secret"
    hashed_field = "password_hash=password-secret"
    sensitive_message = f"{authorization} {session_and_csrf} {hashed_field}"

    # When
    logging.getLogger("marketplace.child").error("%s", sensitive_message)

    # Then
    assert "actual-secret" not in caplog.text
    assert "session-secret" not in caplog.text
    assert "csrf-secret" not in caplog.text
    assert "password-secret" not in caplog.text
    assert "Bearer" not in caplog.text


@pytest.mark.parametrize(
    "session_version",
    [
        pytest.param(None, id="missing"),
        pytest.param("1", id="non-integer"),
    ],
)
def test_authenticated_session_when_version_is_invalid_is_cleared(
    app: Flask,
    session_version: str | None,
) -> None:
    # Given
    with app.app_context():
        user = User.with_password("ForgedSession", "valid-password")
        db.session.add(user)
        db.session.commit()
        user_id = str(user.id)
    client = app.test_client()
    with client.session_transaction() as client_session:
        client_session["_user_id"] = user_id
        if session_version is not None:
            client_session["session_version"] = session_version

    # When
    response = client.get("/health")

    # Then
    assert response.status_code == 200
    with client.session_transaction() as client_session:
        assert "_user_id" not in client_session
        assert "session_version" not in client_session
