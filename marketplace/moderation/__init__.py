"""Reporting and administrative moderation blueprint surface."""

from marketplace.moderation.routes import admin_blueprint, moderation_blueprint

__all__ = ["admin_blueprint", "moderation_blueprint"]
