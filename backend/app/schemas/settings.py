from __future__ import annotations

from pydantic import Field

from app.schemas.common import CamelModel


class AISettingsIn(CamelModel):
    provider: str = "none"
    model: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    temperature: float = Field(default=0.1, ge=0, le=2)
    max_context_chars: int = Field(default=12000, ge=2000, le=100000)
    embedding_provider: str = "none"
    embedding_model: str | None = None


class AISettingsOut(CamelModel):
    provider: str
    model: str | None = None
    base_url: str | None = None
    has_api_key: bool = False
    temperature: float = 0.1
    max_context_chars: int = 12000
    embedding_provider: str = "none"
    embedding_model: str | None = None
    source: str = "environment"


class AnalysisSettingsIn(CamelModel):
    excluded_patterns: list[str] = []
    max_file_bytes: int | None = Field(default=None, ge=1024)


class AnalysisSettingsOut(CamelModel):
    excluded_patterns: list[str]
    default_excluded_dirs: list[str]
    max_file_bytes: int
    supported_languages: list[dict]


class UserSettingsOut(CamelModel):
    ai: AISettingsOut
    analysis: AnalysisSettingsOut


class TestProviderRequest(CamelModel):
    provider: str = "ollama"
    model: str | None = None
    base_url: str | None = None
    api_key: str | None = None


class TestProviderResponse(CamelModel):
    ok: bool
    message: str
    models: list[str] = []
