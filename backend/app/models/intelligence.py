from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, IdMixin, TimestampMixin


class ArchitectureComponent(Base, IdMixin):
    __tablename__ = "architecture_components"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(256), index=True)
    component_type: Mapped[str] = mapped_column(String(48), index=True)
    layer: Mapped[str] = mapped_column(String(32), default="application")
    description: Mapped[str | None] = mapped_column(Text)
    file_ids: Mapped[list] = mapped_column(JSON, default=list)
    symbol_ids: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[str] = mapped_column(String(16), default="inferred")
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)


class ApiEndpoint(Base, IdMixin):
    __tablename__ = "api_endpoints"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    file_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    handler_symbol_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("symbols.id", ondelete="SET NULL")
    )
    method: Mapped[str] = mapped_column(String(12), index=True)
    path: Mapped[str] = mapped_column(String(1024), index=True)
    framework: Mapped[str] = mapped_column(String(48), index=True)
    line: Mapped[int] = mapped_column(Integer, default=1)
    handler_name: Mapped[str | None] = mapped_column(String(512))
    parameters: Mapped[list] = mapped_column(JSON, default=list)
    request_model: Mapped[str | None] = mapped_column(String(512))
    response_model: Mapped[str | None] = mapped_column(String(512))
    auth_required: Mapped[bool | None] = mapped_column()
    summary: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[str] = mapped_column(String(16), default="confirmed")
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)


class DatabaseModel(Base, IdMixin):
    __tablename__ = "database_models"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    file_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    symbol_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("symbols.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(String(256), index=True)
    table_name: Mapped[str | None] = mapped_column(String(256))
    orm: Mapped[str] = mapped_column(String(48), index=True)
    fields: Mapped[list] = mapped_column(JSON, default=list)
    line: Mapped[int] = mapped_column(Integer, default=1)
    confidence: Mapped[str] = mapped_column(String(16), default="confirmed")
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)


class DatabaseRelationship(Base, IdMixin):
    __tablename__ = "database_relationships"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    source_model_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("database_models.id", ondelete="CASCADE"), index=True
    )
    target_model_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("database_models.id", ondelete="CASCADE"), index=True
    )
    target_name: Mapped[str | None] = mapped_column(String(256))
    relationship_type: Mapped[str] = mapped_column(String(32), default="association")
    field_name: Mapped[str | None] = mapped_column(String(256))
    confidence: Mapped[str] = mapped_column(String(16), default="inferred")


class AnalysisFinding(Base, IdMixin):
    __tablename__ = "analysis_findings"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    analysis_id: Mapped[str | None] = mapped_column(String(36), index=True)
    finding_type: Mapped[str] = mapped_column(String(48), index=True)
    severity: Mapped[str] = mapped_column(String(16), default="info", index=True)
    title: Mapped[str] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text)
    file_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    symbol_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("symbols.id", ondelete="SET NULL")
    )
    line: Mapped[int | None] = mapped_column(Integer)
    metric: Mapped[float | None] = mapped_column()
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
