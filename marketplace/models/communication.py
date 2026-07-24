"""Chat and moderation domain entities."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from marketplace.models.base import Model, TimestampMixin
from marketplace.models.enums import ChatKind, ReportStatus, ReportTarget


class ChatMessage(TimestampMixin, Model):
    """Mutable ORM global or direct chat message."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint(
            "(kind = 'GLOBAL' AND recipient_id IS NULL) OR "
            + "(kind = 'DIRECT' AND recipient_id IS NOT NULL)",
            name="ck_chat_messages_recipient_by_kind",
        ),
        Index("ix_chat_messages_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sender_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    recipient_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    kind: Mapped[ChatKind] = mapped_column(Enum(ChatKind, native_enum=False), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)


class Report(TimestampMixin, Model):
    """Mutable ORM moderation report with polymorphic target identity."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("length(reason) <= 1000", name="ck_reports_reason_max_length"),
        Index("ix_reports_status_created", "status", "created_at"),
        Index("ix_reports_target", "target_type", "target_id"),
        Index(
            "uq_reports_open_reporter_target",
            "reporter_id",
            "target_type",
            "target_id",
            unique=True,
            sqlite_where=text("status = 'OPEN'"),
            postgresql_where=text("status = 'OPEN'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    reporter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    target_type: Mapped[ReportTarget] = mapped_column(
        Enum(ReportTarget, native_enum=False), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, native_enum=False), nullable=False, default=ReportStatus.OPEN
    )
    resolved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )


class AuditLog(Model):
    """Mutable append-only ORM audit event without secrets or raw credentials."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_actor_created", "actor_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
