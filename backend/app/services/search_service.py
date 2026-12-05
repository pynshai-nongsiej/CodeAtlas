from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import ApiEndpoint, Embedding, RepoFile, Symbol
from app.services.ai_providers import get_embedding_provider
from app.services.repository_service import read_repository_file
from app.services.settings_service import get_ai_config


@dataclass
class SearchHit:
    result_type: str
    title: str
    subtitle: str | None = None
    file_id: str | None = None
    file_path: str | None = None
    symbol_id: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    snippet: str | None = None
    score: float = 0
    language: str | None = None
    symbol_type: str | None = None
    match: str | None = None


def _make_snippet(lines: list[str], line_index: int, radius: int = 2, max_chars: int = 500) -> tuple[str, int, int]:
    start = max(0, line_index - radius)
    end = min(len(lines), line_index + radius + 1)
    snippet = "\n".join(f"{i + 1:>5}  {lines[i]}" for i in range(start, end))
    return snippet[:max_chars], start + 1, end


def content_matches(repository, files: list[RepoFile], query: str, limit: int = 30) -> list[SearchHit]:
    from pathlib import Path

    if not query.strip():
        return []
    terms = [t for t in re.split(r"\s+", query.strip()) if len(t) > 1]
    patterns = []
    try:
        patterns.append(re.compile(re.escape(query.strip()), re.IGNORECASE))
        if terms:
            patterns.append(
                re.compile("|".join(re.escape(term) for term in terms), re.IGNORECASE)
            )
    except re.error:
        return []
    root = Path(repository.storage_path)
    hits: list[SearchHit] = []
    scanned = 0
    for file in files:
        if scanned > 2500 or len(hits) >= limit:
            break
        if file.is_binary or not file.language or file.size_bytes > 400_000:
            continue
        scanned += 1
        try:
            content, _truncated, _size, _lines = read_repository_file(
                str(root), file.path, max_bytes=400_000
            )
        except Exception:
            continue
        lines = content.splitlines()
        found_for_file = 0
        for pattern in patterns:
            for index, line in enumerate(lines):
                if pattern.search(line):
                    snippet, start, end = _make_snippet(lines, index)
                    hits.append(
                        SearchHit(
                            result_type="code",
                            title=file.path,
                            subtitle=f"line {start + (index - max(0, index - 2))}",
                            file_id=file.id,
                            file_path=file.path,
                            start_line=index + 1,
                            end_line=index + 1,
                            snippet=snippet,
                            score=40 - (index / max(len(lines), 1)) * 5 - found_for_file,
                            language=file.language,
                            match=query,
                        )
                    )
                    found_for_file += 1
                    break
            if found_for_file >= 2 or len(hits) >= limit:
                break
    return hits


def structural_search(
    db: Session,
    repository,
    query: str,
    result_types: list[str] | None = None,
    language: str | None = None,
    limit: int = 40,
) -> list[SearchHit]:
    q = query.strip()
    if not q:
        return []
    like = f"%{q}%"
    prefix = f"{q}%"
    allowed = set(result_types or ["symbol", "file", "code", "endpoint"])
    hits: list[SearchHit] = []

    if "symbol" in allowed:
        symbol_query = (
            db.query(Symbol, RepoFile)
            .join(RepoFile, Symbol.file_id == RepoFile.id)
            .filter(Symbol.repository_id == repository.id)
            .filter(
                or_(
                    Symbol.name.ilike(like),
                    Symbol.qualified_name.ilike(like),
                    Symbol.docstring.ilike(like),
                )
            )
        )
        if language:
            symbol_query = symbol_query.filter(Symbol.language == language)
        for symbol, file in symbol_query.limit(40).all():
            lowered = symbol.name.lower()
            score = 100 if lowered == q.lower() else (80 if lowered.startswith(q.lower()) else 55)
            if symbol.docstring and q.lower() in symbol.docstring.lower():
                score = max(score, 45)
            hits.append(
                SearchHit(
                    result_type="symbol",
                    title=symbol.name,
                    subtitle=symbol.qualified_name,
                    file_id=file.id,
                    file_path=file.path,
                    symbol_id=symbol.id,
                    start_line=symbol.start_line,
                    end_line=symbol.end_line,
                    score=score,
                    language=symbol.language,
                    symbol_type=symbol.symbol_type,
                    match=q,
                )
            )

    if "file" in allowed:
        file_query = (
            db.query(RepoFile)
            .filter(RepoFile.repository_id == repository.id)
            .filter(RepoFile.path.ilike(like))
        )
        if language:
            file_query = file_query.filter(RepoFile.language == language)
        for file in file_query.limit(25).all():
            lowered = file.path.lower()
            score = 70 if lowered.endswith(q.lower()) else 50
            hits.append(
                SearchHit(
                    result_type="file",
                    title=file.path,
                    subtitle=file.language or "file",
                    file_id=file.id,
                    file_path=file.path,
                    start_line=1,
                    end_line=min(file.line_count, 50),
                    score=score,
                    language=file.language,
                    match=q,
                )
            )

    if "endpoint" in allowed:
        endpoint_query = (
            db.query(ApiEndpoint, RepoFile)
            .join(RepoFile, ApiEndpoint.file_id == RepoFile.id)
            .filter(ApiEndpoint.repository_id == repository.id)
            .filter(or_(ApiEndpoint.path.ilike(like), ApiEndpoint.handler_name.ilike(like)))
        )
        for endpoint, file in endpoint_query.limit(20).all():
            hits.append(
                SearchHit(
                    result_type="endpoint",
                    title=f"{endpoint.method} {endpoint.path}",
                    subtitle=file.path,
                    file_id=file.id,
                    file_path=file.path,
                    symbol_id=endpoint.handler_symbol_id,
                    start_line=endpoint.line,
                    end_line=endpoint.line,
                    score=60,
                    language=file.language,
                    match=q,
                )
            )

    if "code" in allowed:
        files = (
            db.query(RepoFile)
            .filter(RepoFile.repository_id == repository.id)
            .filter(RepoFile.is_binary.is_(False))
            .filter(RepoFile.language.isnot(None))
        )
        if language:
            files = files.filter(RepoFile.language == language)
        hits.extend(content_matches(repository, files.all(), q, limit=25))

    dedup: dict[tuple, SearchHit] = {}
    for hit in hits:
        key = (hit.result_type, hit.file_id, hit.symbol_id, hit.start_line)
        existing = dedup.get(key)
        if existing is None or hit.score > existing.score:
            dedup[key] = hit
    return sorted(dedup.values(), key=lambda h: (-h.score, h.result_type, h.title))[:limit]


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


async def semantic_search(
    db: Session,
    repository,
    query: str,
    language: str | None = None,
    limit: int = 20,
) -> tuple[list[SearchHit], str, str | None]:
    config = get_ai_config(db)
    embeddings = (
        db.query(Embedding)
        .filter(Embedding.repository_id == repository.id)
        .filter(Embedding.model == config.embedding_model)
        .all()
    )
    provider = get_embedding_provider(config)
    if not embeddings or provider is None:
        fallback = structural_search(
            db, repository, query, result_types=["code", "symbol", "endpoint"], language=language, limit=limit
        )
        if not embeddings:
            notice = (
                "Semantic index is not built for this repository. Showing keyword-based results. "
                "Configure an embedding provider in Settings and build the semantic index."
            )
        else:
            notice = (
                "Embedding provider is not configured for queries. Showing keyword-based results."
            )
        return fallback, "semantic-fallback", notice

    try:
        query_vector = (await provider.embed([query]))[0]
    except Exception as exc:
        fallback = structural_search(
            db, repository, query, result_types=["code", "symbol", "endpoint"], language=language, limit=limit
        )
        return fallback, "semantic-fallback", f"Embedding lookup failed: {exc}. Showing keyword results."

    file_map = {
        file.id: file
        for file in db.query(RepoFile).filter(RepoFile.repository_id == repository.id).all()
    }
    scored = []
    for embedding in embeddings:
        file = file_map.get(embedding.file_id)
        if language and file is not None and file.language != language:
            continue
        score = _cosine(query_vector, embedding.vector or [])
        if score <= 0:
            continue
        scored.append((score, embedding, file))
    scored.sort(key=lambda item: item[0], reverse=True)
    hits: list[SearchHit] = []
    for score, embedding, file in scored[:limit]:
        hits.append(
            SearchHit(
                result_type="code",
                title=file.path if file else "source chunk",
                subtitle=f"lines {embedding.start_line}-{embedding.end_line}",
                file_id=embedding.file_id,
                file_path=file.path if file else None,
                symbol_id=embedding.symbol_id,
                start_line=embedding.start_line,
                end_line=embedding.end_line,
                snippet=embedding.content[:1200],
                score=round(score * 100, 2),
                language=file.language if file else None,
                match=query,
            )
        )
    return hits, "semantic", None


def search(
    db: Session,
    repository,
    query: str,
    mode: str = "structural",
    result_types: list[str] | None = None,
    language: str | None = None,
    limit: int = 40,
) -> dict:
    started = time.perf_counter()
    if mode == "structural":
        hits = structural_search(db, repository, query, result_types, language, limit)
        resolved_mode = "structural"
        notice = None
    else:
        import asyncio

        try:
            asyncio.get_running_loop()
            hits, resolved_mode, notice = _semantic_sync(
                db, repository, query, language, limit
            )
        except RuntimeError:
            hits, resolved_mode, notice = asyncio.run(
                semantic_search(db, repository, query, language, limit)
            )
    took_ms = int((time.perf_counter() - started) * 1000)
    return {
        "results": hits,
        "mode": resolved_mode,
        "notice": notice,
        "took_ms": took_ms,
    }


def _semantic_sync(db, repository, query, language, limit):
    import asyncio

    return asyncio.run(semantic_search(db, repository, query, language, limit))
