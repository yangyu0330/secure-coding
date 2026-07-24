"""Secure marketplace application factory."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final

from flask import Flask, redirect, render_template, url_for

from marketplace.auth import auth_bp, register_auth_cli
from marketplace.chat import chat_blueprint, register_chat_handlers
from marketplace.cli import register_cli
from marketplace.config import Environment, RuntimeOverrides, build_config, parse_environment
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
    from werkzeug.wrappers import Response

COOKIE_SAMESITE: Final = "Lax"


def create_app(
    environment_name: str | None = None,
    overrides: RuntimeOverrides | None = None,
) -> Flask:
    """Create a configured Flask application with fail-closed defaults."""
    environment = parse_environment(environment_name or os.getenv("APP_ENV"))
    app = Flask(__name__)
    app.config.update(build_config(environment, overrides))
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE=COOKIE_SAMESITE,
        SESSION_COOKIE_SECURE=environment is Environment.PRODUCTION,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SECURE=environment is Environment.PRODUCTION,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        WTF_CSRF_ENABLED=environment is not Environment.TESTING,
    )

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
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

    @login_manager.unauthorized_handler
    def redirect_unauthorized_user() -> Response:
        return redirect(url_for("auth.login"))

    @app.get("/health")
    def health() -> tuple[dict[str, str], int]:
        return {"status": "healthy"}, 200

    @app.get("/")
    def index() -> str:
        return render_template("home.html")

    return app
