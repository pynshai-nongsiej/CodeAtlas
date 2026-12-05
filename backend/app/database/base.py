from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class IdMixin:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)


class RepositoryBase(Base, IdMixin, TimestampMixin):
    """Shared columns for repository-scoped analysis entities."""

    __abstract__ = True

    repository_id: Mapped[str] = mapped_column(
        String(36), index=True, nullable=False
    )
    analysis_id: Mapped[str | None] = mapped_column(String(36), index=True)
    language: Mapped[str | None] = mapped_column(String(32))
    confidence: Mapped[str] = mapped_column(String(16), default="confirmed")
    evidence: Mapped[dict] = mapped_column(default=dict)
    notes: Mapped[str | None] = mapped_column(Text)
