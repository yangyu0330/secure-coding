"""인증 블루프린트와 CLI 등록 인터페이스."""

from marketplace.auth.cli import register_auth_cli
from marketplace.auth.routes import auth_bp

__all__ = ["auth_bp", "register_auth_cli"]
