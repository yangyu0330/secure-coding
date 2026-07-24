"""Authentication blueprint and CLI registration surface."""

from marketplace.auth.cli import register_auth_cli
from marketplace.auth.routes import auth_bp

__all__ = ["auth_bp", "register_auth_cli"]
