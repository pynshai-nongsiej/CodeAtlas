from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_repository, split_csv
from app.database.session import get_db
from app.models import Conversation, Embedding, RepoFile, Symbol
from app.schemas.search import SearchResponse
from app.services.search_service import search as run_search
from app.services.settings_service import get_ai_config

router = APIRouter(tags=["Search"])

QUERY_SUGGESTIONS = [
    "authentication",
    "database model",
    "entry point",
    "API endpoint",
    "configuration",
]


@router.get(
    "/repositories/{repository_id}/search",
    response_model=SearchResponse,
)
def search_endpoint(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    q: str = Query(min_length=1, max_length=256),
    mode: str = Query(default="structural", pattern="^(structural|semantic)$"),
    types: str | None = Query(default=None),
    language: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
):
    result = run_search(
        db,
        repository,
        q,
        mode=mode,
        result_types=split_csv(types) or None,
        language=language,
        limit=limit,
    )
    config = get_ai_config(db)
    embedding_count = (
        db.query(Embedding).filter(Embedding.repository_id == repository.id).count()
    )
    return {
        "query": q,
        "mode": result["mode"],
        "results": result["results"],
        "total": len(result["results"]),
        "took_ms": result["took_ms"],
        "semantic_available": config.embeddings_configured and embedding_count > 0,
        "notice": result["notice"],
        "suggestions": QUERY_SUGGESTIONS,
    }


@router.get("/repositories/{repository_id}/search/suggestions")
def search_suggestions(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    q: str = Query(default="", max_length=128),
):
    suggestions: list[dict] = []
    if q.strip():
        like = f"%{q.strip()}%"
        symbols = (
            db.query(Symbol.name, Symbol.symbol_type)
            .filter(
                Symbol.repository_id == repository.id,
                Symbol.name.ilike(like),
            )
            .order_by(func.length(Symbol.name))
            .limit(6)
            .all()
        )
        for name, symbol_type in symbols:
            suggestions.append({"label": name, "kind": symbol_type, "value": name})
        files = (
            db.query(RepoFile.path, RepoFile.language)
            .filter(
                RepoFile.repository_id == repository.id,
                RepoFile.path.ilike(like),
            )
            .order_by(func.length(RepoFile.path))
            .limit(6)
            .all()
        )
        for path, language in files:
            suggestions.append(
                {"label": path, "kind": language or "file", "value": path}
            )
    else:
        suggestions = [
            {"label": label, "kind": "suggestion", "value": label}
            for label in QUERY_SUGGESTIONS
        ]
    return {"suggestions": suggestions}


@router.get("/repositories/{repository_id}/search/context")
def search_context(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
):
    file_count = (
        db.query(RepoFile)
        .filter(RepoFile.repository_id == repository.id, RepoFile.is_binary.is_(False))
        .count()
    )
    symbol_count = (
        db.query(Symbol).filter(Symbol.repository_id == repository.id).count()
    )
    embedding_count = (
        db.query(Embedding).filter(Embedding.repository_id == repository.id).count()
    )
    conversations = (
        db.query(Conversation)
        .filter(Conversation.repository_id == repository.id)
        .count()
    )
    config = get_ai_config(db)
    return {
        "searchableFiles": file_count,
        "symbols": symbol_count,
        "embeddings": embedding_count,
        "conversations": conversations,
        "semanticConfigured": config.embeddings_configured,
        "semanticAvailable": config.embeddings_configured and embedding_count > 0,
        "embeddingModel": config.embedding_model if config.embeddings_configured else None,
    }
