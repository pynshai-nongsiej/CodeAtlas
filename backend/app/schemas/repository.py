from __future__ import annotations

from datetime import datetime

from pydantic import Field, field_validator

from app.schemas.common import CamelModel, CountItem, NamedCount, TimestampedOut


class GitImportRequest(CamelModel):
    git_url: str = Field(min_length=4, max_length=2048)
    name: str | None = Field(default=None, max_length=160)

    @field_validator("git_url")
    @classmethod
    def strip_url(cls, value: str) -> str:
        return value.strip()


class LocalImportRequest(CamelModel):
    path: str = Field(min_length=1, max_length=4096)
    name: str | None = Field(default=None, max_length=160)


class RepositoryUpdate(CamelModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    excluded_patterns: list[str] | None = None


class AnalysisRunOut(TimestampedOut):
    repository_id: str
    status: str
    stage: str
    progress: int
    stage_progress: dict = {}
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: int | None = None
    error: str | None = None
    warnings: list = []
    stats: dict = {}
    options: dict = {}


class RepositoryOut(TimestampedOut):
    name: str
    source_type: str
    source_url: str | None = None
    status: str
    primary_language: str | None = None
    languages: dict = {}
    frameworks: list = []
    file_count: int = 0
    directory_count: int = 0
    line_count: int = 0
    symbol_count: int = 0
    endpoint_count: int = 0
    dependency_count: int = 0
    summary: str | None = None
    description: str | None = None
    excluded_patterns: list = []
    import_metadata: dict = {}
    last_analysis_id: str | None = None
    last_analyzed_at: datetime | None = None


class RepositoryDetail(RepositoryOut):
    latest_analysis: AnalysisRunOut | None = None


class RepositoryCreated(CamelModel):
    repository: RepositoryOut
    analysis: AnalysisRunOut


class AnalysisTriggerResponse(CamelModel):
    analysis: AnalysisRunOut


class OverviewResponse(CamelModel):
    repository: RepositoryOut
    summary: str | None = None
    latest_analysis: AnalysisRunOut | None = None
    language_distribution: list[CountItem] = []
    top_modules: list[dict] = []
    important_symbols: list[dict] = []
    architecture_preview: list[dict] = []
    findings: list[dict] = []
    structure: list[dict] = []
    dependency_summary: dict = {}
    endpoint_summary: list[NamedCount] = []
    recent_files: list[dict] = []
