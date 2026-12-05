from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.parsers.registry import SUPPORTED_LANGUAGES
from app.schemas.settings import (
    AISettingsIn,
    AISettingsOut,
    AnalysisSettingsIn,
    AnalysisSettingsOut,
    TestProviderRequest,
    TestProviderResponse,
    UserSettingsOut,
)
from app.services.ai_providers import OllamaProvider, OpenAIProvider, ProviderError
from app.services.settings_service import (
    AIRuntimeConfig,
    get_ai_config,
    get_analysis_settings,
    save_ai_config,
    save_analysis_settings,
)

router = APIRouter(tags=["Settings"])


def _ai_payload(config: AIRuntimeConfig) -> dict:
    return {
        "provider": config.provider,
        "model": config.model,
        "base_url": config.base_url,
        "has_api_key": bool(config.api_key),
        "temperature": config.temperature,
        "max_context_chars": config.max_context_chars,
        "embedding_provider": config.embedding_provider,
        "embedding_model": config.embedding_model,
        "source": config.source,
    }


def _analysis_payload(settings_value: dict) -> dict:
    return {
        "excluded_patterns": settings_value["excluded_patterns"],
        "default_excluded_dirs": settings.excluded_dirs,
        "max_file_bytes": int(settings_value["max_file_bytes"]),
        "supported_languages": [
            {"language": name, **meta} for name, meta in SUPPORTED_LANGUAGES.items()
        ],
    }


@router.get("/settings", response_model=UserSettingsOut)
def get_settings(db: Session = Depends(get_db)):
    return {
        "ai": _ai_payload(get_ai_config(db)),
        "analysis": _analysis_payload(get_analysis_settings(db)),
    }


@router.put("/settings/ai", response_model=AISettingsOut)
def update_ai_settings(payload: AISettingsIn, db: Session = Depends(get_db)):
    provider = (payload.provider or "none").lower()
    embedding_provider = (payload.embedding_provider or "none").lower()
    allowed = {"none", "ollama", "openai"}
    if provider not in allowed:
        raise HTTPException(
            status_code=422,
            detail="provider must be one of: none, ollama, openai.",
        )
    if embedding_provider not in allowed:
        raise HTTPException(
            status_code=422,
            detail="embedding_provider must be one of: none, ollama, openai.",
        )
    if provider == "openai" and not payload.api_key:
        existing = get_ai_config(db)
        if not existing.api_key:
            raise HTTPException(
                status_code=422,
                detail="An API key is required for OpenAI-compatible providers.",
            )
    config = save_ai_config(
        db,
        {
            "provider": provider,
            "model": payload.model,
            "base_url": payload.base_url,
            "api_key": payload.api_key,
            "temperature": payload.temperature,
            "max_context_chars": payload.max_context_chars,
            "embedding_provider": embedding_provider,
            "embedding_model": payload.embedding_model,
        },
    )
    return _ai_payload(config)


@router.put("/settings/analysis", response_model=AnalysisSettingsOut)
def update_analysis_settings(payload: AnalysisSettingsIn, db: Session = Depends(get_db)):
    cleaned = [pattern.strip() for pattern in payload.excluded_patterns if pattern.strip()]
    if len(cleaned) > 100:
        raise HTTPException(status_code=422, detail="At most 100 exclusion patterns are allowed.")
    value = save_analysis_settings(
        db,
        {
            "excluded_patterns": cleaned,
            "max_file_bytes": payload.max_file_bytes,
        },
    )
    return _analysis_payload(value)


@router.post("/settings/ai/test", response_model=TestProviderResponse)
async def test_ai_provider(
    payload: TestProviderRequest, db: Session = Depends(get_db)
):
    existing = get_ai_config(db)
    provider_name = (payload.provider or "none").lower()
    config = AIRuntimeConfig(
        provider=provider_name,
        model=payload.model or existing.model,
        base_url=payload.base_url or existing.base_url,
        api_key=payload.api_key or existing.api_key,
        temperature=existing.temperature,
        max_context_chars=existing.max_context_chars,
        embedding_provider=existing.embedding_provider,
        embedding_model=existing.embedding_model,
    )
    if provider_name == "none":
        return {
            "ok": True,
            "message": "AI is disabled. Structural analysis and search remain available.",
            "models": [],
        }
    if provider_name == "ollama":
        provider = OllamaProvider(config)
    elif provider_name == "openai":
        provider = OpenAIProvider(config)
    else:
        raise HTTPException(status_code=422, detail="Unsupported provider.")
    try:
        models = await provider.list_models()
    except ProviderError as exc:
        return {"ok": False, "message": str(exc), "models": []}
    except Exception as exc:
        return {"ok": False, "message": f"Connection failed: {exc}", "models": []}
    return {
        "ok": True,
        "message": f"Connected. {len(models)} model(s) available."
        if models
        else "Connected, but the provider reported no models.",
        "models": models[:100],
    }
