from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "CodeAtlas"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    # Storage
    data_dir: Path = Field(default=Path("./data"))
    max_upload_bytes: int = 512 * 1024 * 1024  # 512 MB
    max_extracted_bytes: int = 2 * 1024 * 1024 * 1024  # 2 GB
    max_file_bytes: int = 2 * 1024 * 1024  # skip parsing files > 2 MB
    max_files: int = 20000
    max_zip_entries: int = 50000
    git_clone_timeout_seconds: int = 180
    allow_local_import: bool = True

    # Database / cache
    database_url: str = "sqlite:///./data/codeatlas.db"
    redis_url: str | None = None
    use_redis_queue: bool = False

    # Analysis
    worker_threads: int = 2
    analysis_timeout_seconds: int = 1800
    excluded_dirs: list[str] = Field(
        default_factory=lambda: [
            "node_modules",
            ".git",
            ".hg",
            ".svn",
            ".venv",
            "venv",
            "env",
            "__pycache__",
            "dist",
            "build",
            ".next",
            ".nuxt",
            "coverage",
            ".coverage",
            "vendor",
            "target",
            "out",
            ".idea",
            ".vscode",
            "Pods",
            "DerivedData",
            ".mypy_cache",
            ".pytest_cache",
            ".ruff_cache",
            ".tox",
            "generated",
            "migrations/versions",
        ]
    )
    max_parse_depth: int = 500

    # AI (all optional)
    ai_provider: str = "none"  # none | ollama | openai
    ai_model: str = "llama3.2:3b"
    ai_base_url: str | None = None
    ai_api_key: str | None = None
    ai_temperature: float = 0.1
    ai_max_context_chars: int = 12000
    ai_timeout_seconds: float = 90.0
    embedding_provider: str = "none"  # none | ollama | openai
    embedding_model: str = "nomic-embed-text"
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None

    # Server
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ]
    )
    api_prefix: str = "/api"
    log_level: str = "INFO"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def repositories_dir(self) -> Path:
        return self.data_dir / "repositories"

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.uploads_dir, self.repositories_dir):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
