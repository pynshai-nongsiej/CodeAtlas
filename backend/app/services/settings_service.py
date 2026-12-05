from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import UserSetting

AI_SETTING_KEY = "ai"


@dataclass
class AIRuntimeConfig:
    provider: str = "none"
    model: str = "llama3.2:3b"
    base_url: str | None = None
    api_key: str | None = None
    temperature: float = 0.1
    max_context_chars: int = 12000
    embedding_provider: str = "none"
    embedding_model: str = "nomic-embed-text"
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None
    source: str = "environment"

    @property
    def chat_configured(self) -> bool:
        if self.provider == "none":
            return False
        if self.provider == "openai" and not self.api_key:
            return False
        return bool(self.model)

    @property
    def embeddings_configured(self) -> bool:
        if self.embedding_provider == "none":
            return False
        if self.embedding_provider == "openai" and not self.embedding_api_key:
            return False
        return bool(self.embedding_model)


def get_ai_config(db: Session | None = None) -> AIRuntimeConfig:
    config = AIRuntimeConfig(
        provider=settings.ai_provider or "none",
        model=settings.ai_model or "llama3.2:3b",
        base_url=settings.ai_base_url,
        api_key=settings.ai_api_key,
        temperature=settings.ai_temperature,
        max_context_chars=settings.ai_max_context_chars,
        embedding_provider=settings.embedding_provider or "none",
        embedding_model=settings.embedding_model or "nomic-embed-text",
        embedding_base_url=settings.embedding_base_url,
        embedding_api_key=settings.embedding_api_key,
        source="environment",
    )
    if db is None:
        return config
    record = db.query(UserSetting).filter(UserSetting.key == AI_SETTING_KEY).first()
    if record and isinstance(record.value, dict):
        value = record.value
        config.provider = value.get("provider", config.provider)
        config.model = value.get("model") or config.model
        config.base_url = value.get("base_url") or config.base_url
        if value.get("api_key"):
            config.api_key = value["api_key"]
        config.temperature = value.get("temperature", config.temperature)
        config.max_context_chars = value.get("max_context_chars", config.max_context_chars)
        config.embedding_provider = value.get("embedding_provider", config.embedding_provider)
        config.embedding_model = value.get("embedding_model") or config.embedding_model
        config.embedding_base_url = value.get("embedding_base_url") or config.embedding_base_url
        if value.get("embedding_api_key"):
            config.embedding_api_key = value["embedding_api_key"]
        config.source = "database"
    return config


def save_ai_config(db: Session, payload: dict) -> AIRuntimeConfig:
    record = db.query(UserSetting).filter(UserSetting.key == AI_SETTING_KEY).first()
    current = record.value if record and isinstance(record.value, dict) else {}
    merged = {**current}
    for key in (
        "provider",
        "model",
        "base_url",
        "temperature",
        "max_context_chars",
        "embedding_provider",
        "embedding_model",
        "embedding_base_url",
    ):
        if key in payload and payload[key] is not None:
            merged[key] = payload[key]
    api_key = payload.get("api_key")
    if api_key:
        merged["api_key"] = api_key
    elif payload.get("clear_api_key"):
        merged.pop("api_key", None)
    embedding_key = payload.get("embedding_api_key")
    if embedding_key:
        merged["embedding_api_key"] = embedding_key
    if record is None:
        record = UserSetting(key=AI_SETTING_KEY, value=merged)
        db.add(record)
    else:
        record.value = merged
    db.commit()
    return get_ai_config(db)


def get_analysis_settings(db: Session) -> dict:
    record = db.query(UserSetting).filter(UserSetting.key == "analysis").first()
    value = record.value if record and isinstance(record.value, dict) else {}
    return {
        "excluded_patterns": value.get("excluded_patterns", []),
        "max_file_bytes": value.get("max_file_bytes", settings.max_file_bytes),
    }


def save_analysis_settings(db: Session, payload: dict) -> dict:
    record = db.query(UserSetting).filter(UserSetting.key == "analysis").first()
    current = record.value if record and isinstance(record.value, dict) else {}
    merged = {
        "excluded_patterns": payload.get("excluded_patterns", current.get("excluded_patterns", [])),
        "max_file_bytes": payload.get("max_file_bytes", current.get("max_file_bytes", settings.max_file_bytes)),
    }
    if record is None:
        db.add(UserSetting(key="analysis", value=merged))
    else:
        record.value = merged
    db.commit()
    return merged
