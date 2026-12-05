from __future__ import annotations

import platform
import sys
import time

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import settings
from app.database.session import SessionLocal
from app.parsers.registry import SUPPORTED_LANGUAGES, registry

router = APIRouter(tags=["System"])

_STARTED = time.time()


@router.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "uptimeSeconds": round(time.time() - _STARTED, 1),
    }


@router.get("/system")
def system_info():
    database_ok = True
    database_error = None
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
    except Exception as exc:
        database_ok = False
        database_error = str(exc)[:300]
    grammar_problems = registry.validate_grammars()
    return {
        "app": settings.app_name,
        "environment": settings.environment,
        "database": {
            "url": settings.database_url.split("://")[0] if "://" in settings.database_url else settings.database_url,
            "ok": database_ok,
            "error": database_error,
        },
        "queue": {
            "mode": "redis" if settings.use_redis_queue and settings.redis_url else "in-process",
            "redisConfigured": bool(settings.redis_url),
        },
        "ai": {
            "provider": settings.ai_provider,
            "configured": settings.ai_provider != "none",
        },
        "parsers": {
            "supportedLanguages": list(SUPPORTED_LANGUAGES.keys()),
            "problems": grammar_problems,
        },
        "runtime": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
        },
        "limits": {
            "maxUploadBytes": settings.max_upload_bytes,
            "maxExtractedBytes": settings.max_extracted_bytes,
            "maxFileBytes": settings.max_file_bytes,
            "maxFiles": settings.max_files,
        },
    }
