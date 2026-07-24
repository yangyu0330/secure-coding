from __future__ import annotations

import pytest
from flask import Flask
from marketplace import create_app
from marketplace.config import ConfigError, RuntimeOverrides


def test_production_when_secret_is_missing_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    # Given
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # When / Then
    with pytest.raises(ConfigError, match="SECRET_KEY is required"):
        create_app("production")


def test_production_when_created_enables_secure_cookies_and_hsts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given
    monkeypatch.setenv("SECRET_KEY", "production-environment-secret")
    overrides: RuntimeOverrides = {
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    }

    # When
    app = create_app("production", overrides)
    response = app.test_client().get("/health")

    # Then
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["REMEMBER_COOKIE_SECURE"] is True
    assert response.headers["Strict-Transport-Security"].startswith("max-age=")


@pytest.mark.parametrize("environment", ["testing", "development"])
def test_nonproduction_when_serving_response_omits_hsts(
    environment: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given
    monkeypatch.setenv("SECRET_KEY", "nonproduction-environment-secret")
    overrides: RuntimeOverrides = {
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    }
    app = create_app(environment, overrides)

    # When
    response = app.test_client().get("/health")

    # Then
    assert "Strict-Transport-Security" not in response.headers


def test_production_when_secret_override_is_supplied_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given
    monkeypatch.setenv("SECRET_KEY", "production-environment-secret")
    overrides: RuntimeOverrides = {"SECRET_KEY": "literal-production-override"}

    # When / Then
    with pytest.raises(ConfigError, match="environment"):
        _ = create_app("production", overrides)


def test_testing_when_secret_override_is_supplied_accepts_test_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given
    monkeypatch.delenv("SECRET_KEY", raising=False)
    overrides: RuntimeOverrides = {
        "SECRET_KEY": "test-only-override",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    }

    # When
    app = create_app("testing", overrides)

    # Then
    assert app.config["SECRET_KEY"] == overrides["SECRET_KEY"]


def test_health_when_called_returns_hardened_healthy_response(app: Flask) -> None:
    # Given
    client = app.test_client()

    # When
    response = client.get("/health")

    # Then
    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_unknown_route_when_called_returns_generic_error(app: Flask) -> None:
    # Given
    client = app.test_client()

    # When
    response = client.get("/does-not-exist")

    # Then
    assert response.status_code == 404
    assert response.get_json() == {"error": "request_failed"}
    assert b"Not Found" not in response.data
