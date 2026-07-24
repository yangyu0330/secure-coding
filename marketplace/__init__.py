"""Secure marketplace application factory."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final, Protocol

from flask import Flask, redirect, render_template, url_for

from marketplace.auth import auth_bp, register_auth_cli
from marketplace.chat import chat_blueprint, register_chat_handlers
from marketplace.cli import register_cli
from marketplace.config import (
    ConfigError,
    Environment,
    RuntimeOverrides,
    build_config,
    parse_environment,
)
from marketplace.errors import register_error_handlers
from marketplace.extensions import csrf, db, login_manager, migrate, socketio
from marketplace.moderation import admin_blueprint, moderation_blueprint
from marketplace.products import blueprint as products_blueprint
from marketplace.security import (
    configure_logging,
    register_security_headers,
    register_session_hooks,
)
from marketplace.wallet import wallet_bp

if TYPE_CHECKING:
    from collections.abc import Callable

    from werkzeug.wrappers import Response

COOKIE_SAMESITE: Final = "Lax"


class _AppInitializer(Protocol):
    """Typed boundary for extensions whose upstream stubs are incomplete."""

    def init_app(self, app: Flask) -> None:
        """Bind the extension to a Flask application."""
        ...


class _LoginManagerBoundary(_AppInitializer, Protocol):
    """Typed boundary for the Flask-Login APIs used by the factory."""

    def unauthorized_handler(
        self,
        callback: Callable[[], Response],
    ) -> Callable[[], Response]:
        """Register and return the unauthorized callback."""
        ...


def _initialize_extension(extension: _AppInitializer, app: Flask) -> None:
    """Initialize an extension through a typed local boundary."""
    extension.init_app(app)


def _register_unauthorized_handler(
    manager: _LoginManagerBoundary,
    callback: Callable[[], Response],
) -> None:
    """Register Flask-Login's unauthorized callback through a typed boundary."""
    _ = manager.unauthorized_handler(callback)


def create_app(
    environment_name: str | None = None,
    overrides: RuntimeOverrides | None = None,
) -> Flask:
    """Create a configured Flask application with fail-closed defaults."""
    environment = parse_environment(environment_name or os.getenv("APP_ENV"))
    app = Flask(__name__)
    runtime_config = build_config(environment, overrides)
    secret_key = runtime_config.get("SECRET_KEY")
    database_uri = runtime_config.get("SQLALCHEMY_DATABASE_URI")
    testing = runtime_config.get("TESTING")
    if secret_key is None or database_uri is None or testing is None:
        raise ConfigError(detail="runtime configuration is incomplete")
    app.config["SECRET_KEY"] = secret_key
    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
    app.config["TESTING"] = testing
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = COOKIE_SAMESITE
    app.config["SESSION_COOKIE_SECURE"] = environment is Environment.PRODUCTION
    app.config["REMEMBER_COOKIE_HTTPONLY"] = True
    app.config["REMEMBER_COOKIE_SECURE"] = environment is Environment.PRODUCTION
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["WTF_CSRF_ENABLED"] = environment is not Environment.TESTING

    db.init_app(app)
    migrate.init_app(app, db)
    _initialize_extension(login_manager, app)
    _initialize_extension(csrf, app)
    socketio.init_app(app)
    configure_logging()
    register_security_headers(app, enable_hsts=environment is Environment.PRODUCTION)
    register_error_handlers(app)
    register_session_hooks(app)
    register_cli(app)
    register_auth_cli(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(products_blueprint)
    app.register_blueprint(chat_blueprint)
    app.register_blueprint(wallet_bp)
    app.register_blueprint(moderation_blueprint)
    app.register_blueprint(admin_blueprint)
    register_chat_handlers(socketio)

    def redirect_unauthorized_user() -> Response:
        return redirect(url_for("auth.login"))

    _register_unauthorized_handler(login_manager, redirect_unauthorized_user)

    @app.get("/health")
    def health() -> tuple[dict[str, str], int]:
        return {"status": "healthy"}, 200

    @app.get("/")
    def index() -> str:
        return render_template("home.html")

    return app
