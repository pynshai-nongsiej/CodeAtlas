from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, IdMixin, TimestampMixin


class RepoFile(Base, IdMixin, TimestampMixin):
    __tablename__ = "files"
    __table_args__ = (UniqueConstraint("repository_id", "path", name="uq_file_repo_path"),)

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    path: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(512), index=True)
    directory: Mapped[str] = mapped_column(Text, default="")
    extension: Mapped[str] = mapped_column(String(32), default="")
    language: Mapped[str | None] = mapped_column(String(32), index=True)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    line_count: Mapped[int] = mapped_column(Integer, default=0)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    is_binary: Mapped[bool] = mapped_column(default=False)
    is_excluded: Mapped[bool] = mapped_column(default=False)
    is_secret: Mapped[bool] = mapped_column(default=False)
    parse_status: Mapped[str] = mapped_column(String(24), default="pending")
    parse_error: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class Symbol(Base, IdMixin, TimestampMixin):
    __tablename__ = "symbols"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    analysis_id: Mapped[str | None] = mapped_column(String(36), index=True)
    file_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    parent_symbol_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("symbols.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(512), index=True)
    qualified_name: Mapped[str] = mapped_column(String(1024), index=True)
    symbol_type: Mapped[str] = mapped_column(String(32), index=True)
    language: Mapped[str] = mapped_column(String(32), index=True)
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    start_col: Mapped[int] = mapped_column(Integer, default=0)
    end_col: Mapped[int] = mapped_column(Integer, default=0)
    signature: Mapped[str | None] = mapped_column(Text)
    docstring: Mapped[str | None] = mapped_column(Text)
    decorators: Mapped[list] = mapped_column(JSON, default=list)
    parameters: Mapped[list] = mapped_column(JSON, default=list)
    return_type: Mapped[str | None] = mapped_column(String(512))
    modifiers: Mapped[list] = mapped_column(JSON, default=list)
    bases: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[str] = mapped_column(String(16), default="confirmed")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ImportRecord(Base, IdMixin):
    __tablename__ = "imports"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    file_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    module: Mapped[str] = mapped_column(String(1024), index=True)
    imported_names: Mapped[list] = mapped_column(JSON, default=list)
    alias: Mapped[str | None] = mapped_column(String(256))
    line: Mapped[int] = mapped_column(Integer, default=1)
    is_relative: Mapped[bool] = mapped_column(default=False)
    is_external: Mapped[bool] = mapped_column(default=False)
    resolved_file_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="SET NULL"), index=True
    )
    resolution: Mapped[str] = mapped_column(String(24), default="unresolved")
    source_text: Mapped[str | None] = mapped_column(Text)


class Dependency(Base, IdMixin):
    __tablename__ = "dependencies"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    source_file_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    target_file_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="SET NULL"), index=True
    )
    target_module: Mapped[str] = mapped_column(String(1024), index=True)
    dependency_type: Mapped[str] = mapped_column(String(32), default="import")
    is_external: Mapped[bool] = mapped_column(default=False)
    weight: Mapped[int] = mapped_column(Integer, default=1)
    confidence: Mapped[str] = mapped_column(String(16), default="confirmed")
    evidence_line: Mapped[int | None] = mapped_column(Integer)


class FunctionCall(Base, IdMixin):
    __tablename__ = "function_calls"

    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    file_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("files.id", ondelete="CASCADE"), index=True
    )
    caller_symbol_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("symbols.id", ondelete="CASCADE"), index=True
    )
    callee_symbol_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("symbols.id", ondelete="SET NULL"), index=True
    )
    callee_name: Mapped[str] = mapped_column(String(512), index=True)
    receiver: Mapped[str | None] = mapped_column(String(512))
    kind: Mapped[str] = mapped_column(String(24), default="call")
    line: Mapped[int] = mapped_column(Integer)
    column: Mapped[int] = mapped_column(Integer, default=0)
    is_resolved: Mapped[bool] = mapped_column(default=False)
    confidence: Mapped[str] = mapped_column(String(16), default="inferred")
    resolution_strategy: Mapped[str | None] = mapped_column(String(32))
