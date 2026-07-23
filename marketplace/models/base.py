"""Common model types and UTC timestamps."""

from __future__ import annotations

from datetime import datetime
from typing import NewType
from uuid import UUID

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from marketplace.extensions import db

UserId = NewType("UserId", UUID)
ProductId = NewType("ProductId", UUID)


class TimestampMixin:
    """Mutable ORM timestamp columns maintained by the database."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class UuidPrimaryKeyMixin:
    """Mutable ORM UUID primary key generated in Python."""

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)


Model = db.Model
