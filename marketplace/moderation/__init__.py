"""신고 및 관리자 운영 블루프린트 인터페이스."""

from marketplace.moderation.routes import admin_blueprint, moderation_blueprint

__all__ = ["admin_blueprint", "moderation_blueprint"]
