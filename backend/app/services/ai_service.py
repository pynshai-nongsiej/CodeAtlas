from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models import (
    ApiEndpoint,
    ArchitectureComponent,
    Conversation,
    ConversationMessage,
    DatabaseModel,
    Embedding,
    FunctionCall,
    ImportRecord,
    RepoFile,
    Repository,
    Symbol,
)
from app.services.ai_providers import get_chat_provider, get_embedding_provider, ProviderError
from app.services.repository_service import read_repository_file
from app.services.search_service import SearchHit, structural_search, _cosine
from app.services.settings_service import AIRuntimeConfig, get_ai_config

SYSTEM_PROMPT = """You are CodeAtlas, a codebase intelligence assistant.
Rules:
1. Answer only from the repository context provided. Never invent files, symbols, dependencies, endpoints, or behavior.
2. Cite evidence inline using the context marker format [n] (for example [2]) or [path:start-end].
3. Cite the specific file path and line range for every claim about the codebase.
4. If the context is insufficient, say exactly what is missing instead of guessing.
5. Distinguish confirmed static analysis (imports, symbols, decorators) from inferred relationships.
6. Be concise and technical. Use short paragraphs or bullet lists. Do not use emojis.
"""


@dataclass
class ContextChunk:
    path: str
    file_id: str
    start_line: int
    end_line: int
    content: str
    symbol: str | None = None
    kind: str = "code"
    reason: str = ""
    score: float = 0


@dataclass
class RetrievalResult:
    chunks: list[ContextChunk]
    summary_lines: list[str]
    relation_lines: list[str] = field(default_factory=list)


def _clip_lines(content: str, start: int, end: int, max_lines: int = 100) -> str:
    lines = content.splitlines()
    start_index = max(0, start - 1)
    end_index = min(len(lines), end, start_index + max_lines)
    numbered = [f"{index + 1:>5}  {lines[index]}" for index in range(start_index, end_index)]
    return "\n".join(numbered)


def _file_content(repository, file: RepoFile, max_bytes: int = 400_000) -> str | None:
    if file.is_binary or file.is_secret:
        return None
    try:
        content, _truncated, _size, _lines = read_repository_file(
            repository.storage_path, file.path, max_bytes=max_bytes
        )
        return content
    except Exception:
        return None


def _repo_summary(db: Session, repository: Repository) -> list[str]:
    lines = [
        f"Repository: {repository.name}",
        f"Primary language: {repository.primary_language or 'unknown'}",
        f"Languages: {', '.join(repository.languages.keys()) or 'unknown'}",
        f"Frameworks: {', '.join(repository.frameworks) or 'none detected'}",
        f"Files: {repository.file_count}, symbols: {repository.symbol_count}, API endpoints: {repository.endpoint_count}",
    ]
    if repository.summary:
        lines.append(repository.summary)
    components = (
        db.query(ArchitectureComponent)
        .filter(ArchitectureComponent.repository_id == repository.id)
        .order_by(ArchitectureComponent.id)
        .limit(8)
        .all()
    )
    if components:
        lines.append(
            "Architecture components: "
            + ", ".join(f"{c.name} ({len(c.file_ids or [])} files)" for c in components)
        )
    return lines


def _selected_context(
    db: Session, repository: Repository, file_id: str | None, symbol_id: str | None
) -> list[ContextChunk]:
    chunks: list[ContextChunk] = []
    symbol = None
    file = None
    if symbol_id:
        symbol = (
            db.query(Symbol)
            .filter(Symbol.id == symbol_id, Symbol.repository_id == repository.id)
            .first()
        )
        if symbol:
            file = db.query(RepoFile).filter(RepoFile.id == symbol.file_id).first()
    if file is None and file_id:
        file = (
            db.query(RepoFile)
            .filter(RepoFile.id == file_id, RepoFile.repository_id == repository.id)
            .first()
        )
    if file is None:
        return chunks
    content = _file_content(repository, file)
    if content is None:
        return chunks
    if symbol:
        snippet = _clip_lines(content, symbol.start_line, symbol.end_line, max_lines=120)
        chunks.append(
            ContextChunk(
                path=file.path,
                file_id=file.id,
                start_line=symbol.start_line,
                end_line=symbol.end_line,
                content=snippet,
                symbol=symbol.name,
                reason="selected symbol",
                score=1000,
            )
        )
    else:
        snippet = _clip_lines(content, 1, min(file.line_count or 120, 120))
        chunks.append(
            ContextChunk(
                path=file.path,
                file_id=file.id,
                start_line=1,
                end_line=min(file.line_count or 120, 120),
                content=snippet,
                reason="selected file",
                score=1000,
            )
        )
    return chunks


def _relationship_context(
    db: Session, repository: Repository, symbol_id: str | None, file_id: str | None
) -> list[str]:
    lines: list[str] = []
    if symbol_id:
        callers = (
            db.query(FunctionCall, Symbol, RepoFile)
            .join(Symbol, FunctionCall.caller_symbol_id == Symbol.id)
            .join(RepoFile, FunctionCall.file_id == RepoFile.id)
            .filter(
                FunctionCall.repository_id == repository.id,
                FunctionCall.callee_symbol_id == symbol_id,
            )
            .limit(8)
            .all()
        )
        if callers:
            lines.append(
                "Direct callers: "
                + ", ".join(
                    f"{symbol.name} ({file.path}:{call.line})"
                    for call, symbol, file in callers
                )
            )
        callees = (
            db.query(FunctionCall, Symbol, RepoFile)
            .outerjoin(Symbol, FunctionCall.callee_symbol_id == Symbol.id)
            .join(RepoFile, FunctionCall.file_id == RepoFile.id)
            .filter(
                FunctionCall.repository_id == repository.id,
                FunctionCall.caller_symbol_id == symbol_id,
            )
            .limit(10)
            .all()
        )
        if callees:
            lines.append(
                "Called functions: "
                + ", ".join(
                    f"{symbol.name if symbol else call.callee_name} ({file.path}:{call.line}, {call.confidence})"
                    for call, symbol, file in callees
                )
            )
    if file_id:
        imports = (
            db.query(ImportRecord, RepoFile)
            .outerjoin(RepoFile, ImportRecord.resolved_file_id == RepoFile.id)
            .filter(
                ImportRecord.repository_id == repository.id,
                ImportRecord.file_id == file_id,
            )
            .limit(15)
            .all()
        )
        if imports:
            lines.append(
                "Imports: "
                + ", ".join(
                    (target.path if target else record.module)
                    for record, target in imports
                )
            )
        imported_by = (
            db.query(ImportRecord, RepoFile)
            .join(RepoFile, ImportRecord.file_id == RepoFile.id)
            .filter(
                ImportRecord.repository_id == repository.id,
                ImportRecord.resolved_file_id == file_id,
            )
            .limit(10)
            .all()
        )
        if imported_by:
            lines.append("Imported by: " + ", ".join(file.path for _record, file in imported_by))
    return lines


def _hit_to_chunk(db: Session, repository: Repository, hit: SearchHit) -> ContextChunk | None:
    if not hit.file_id or not hit.file_path:
        return None
    file = db.query(RepoFile).filter(RepoFile.id == hit.file_id).first()
    if file is None:
        return None
    if hit.result_type == "symbol":
        symbol = db.query(Symbol).filter(Symbol.id == hit.symbol_id).first()
        if symbol is None:
            return None
        content = _file_content(repository, file)
        if content is None:
            return None
        snippet = _clip_lines(content, symbol.start_line, symbol.end_line, max_lines=90)
        return ContextChunk(
            path=file.path,
            file_id=file.id,
            start_line=symbol.start_line,
            end_line=symbol.end_line,
            content=snippet,
            symbol=symbol.name,
            reason=f"symbol match ({symbol.symbol_type})",
            score=hit.score,
        )
    if hit.snippet and hit.start_line:
        return ContextChunk(
            path=file.path,
            file_id=file.id,
            start_line=hit.start_line,
            end_line=hit.end_line or hit.start_line,
            content=hit.snippet,
            reason=hit.result_type,
            score=hit.score,
        )
    content = _file_content(repository, file)
    if content is None:
        return None
    start = hit.start_line or 1
    end = hit.end_line or min(file.line_count, start + 80)
    return ContextChunk(
        path=file.path,
        file_id=file.id,
        start_line=start,
        end_line=end,
        content=_clip_lines(content, start, end, max_lines=80),
        reason=hit.result_type,
        score=hit.score,
    )


async def _embedding_context(
    db: Session, repository: Repository, question: str, config: AIRuntimeConfig
) -> list[ContextChunk]:
    provider = get_embedding_provider(config)
    if provider is None:
        return []
    embeddings = (
        db.query(Embedding)
        .filter(Embedding.repository_id == repository.id)
        .filter(Embedding.model == config.embedding_model)
        .limit(1000)
        .all()
    )
    if not embeddings:
        return []
    try:
        vector = (await provider.embed([question]))[0]
    except Exception:
        return []
    file_map = {
        file.id: file
        for file in db.query(RepoFile).filter(RepoFile.repository_id == repository.id).all()
    }
    scored = []
    for embedding in embeddings:
        score = _cosine(vector, embedding.vector or [])
        if score > 0:
            scored.append((score, embedding))
    scored.sort(key=lambda item: item[0], reverse=True)
    chunks = []
    for score, embedding in scored[:5]:
        file = file_map.get(embedding.file_id)
        if file is None:
            continue
        chunks.append(
            ContextChunk(
                path=file.path,
                file_id=file.id,
                start_line=embedding.start_line,
                end_line=embedding.end_line,
                content=embedding.content[:3000],
                reason="semantic match",
                score=score * 100,
            )
        )
    return chunks


async def retrieve(
    db: Session,
    repository: Repository,
    question: str,
    file_id: str | None = None,
    symbol_id: str | None = None,
    config: AIRuntimeConfig | None = None,
    max_chars: int = 12000,
) -> RetrievalResult:
    config = config or get_ai_config(db)
    summary_lines = _repo_summary(db, repository)
    relation_lines = _relationship_context(db, repository, symbol_id, file_id)
    chunks: list[ContextChunk] = []
    chunks.extend(_selected_context(db, repository, file_id, symbol_id))

    lowered = question.lower()
    if any(token in lowered for token in ("endpoint", "api", "route", "request")):
        endpoints = (
            db.query(ApiEndpoint, RepoFile)
            .join(RepoFile, ApiEndpoint.file_id == RepoFile.id)
            .filter(ApiEndpoint.repository_id == repository.id)
            .limit(15)
            .all()
        )
        if endpoints:
            summary_lines.append(
                "Detected endpoints: "
                + ", ".join(f"{e.method} {e.path} ({f.path}:{e.line})" for e, f in endpoints)
            )
    if any(token in lowered for token in ("database", "schema", "model", "table", "orm")):
        models = (
            db.query(DatabaseModel, RepoFile)
            .join(RepoFile, DatabaseModel.file_id == RepoFile.id)
            .filter(DatabaseModel.repository_id == repository.id)
            .limit(20)
            .all()
        )
        if models:
            summary_lines.append(
                "Detected database models: "
                + ", ".join(
                    f"{model.name} [{model.orm}] ({file.path}:{model.line})"
                    for model, file in models
                )
            )
    if any(token in lowered for token in ("architecture", "structure", "organiz", "project")):
        summary_lines.extend(relation_lines)

    hits = structural_search(
        db, repository, question, result_types=["symbol", "file", "code", "endpoint"], limit=14
    )
    for hit in hits:
        chunk = _hit_to_chunk(db, repository, hit)
        if chunk is not None:
            chunks.append(chunk)

    chunks.extend(await _embedding_context(db, repository, question, config))

    if not chunks:
        readme = (
            db.query(RepoFile)
            .filter(RepoFile.repository_id == repository.id)
            .filter(
                or_(
                    RepoFile.path.ilike("%readme%"),
                    RepoFile.path.ilike("%main.py"),
                    RepoFile.path.ilike("%index.ts"),
                    RepoFile.path.ilike("%app.py"),
                )
            )
            .limit(4)
            .all()
        )
        for file in readme:
            content = _file_content(repository, file)
            if content:
                chunks.append(
                    ContextChunk(
                        path=file.path,
                        file_id=file.id,
                        start_line=1,
                        end_line=min(file.line_count or 80, 100),
                        content=_clip_lines(content, 1, min(file.line_count or 80, 100)),
                        reason="repository orientation",
                        score=10,
                    )
                )

    dedup: dict[tuple, ContextChunk] = {}
    for chunk in chunks:
        key = (chunk.file_id, chunk.start_line, chunk.end_line)
        if key not in dedup or chunk.score > dedup[key].score:
            dedup[key] = chunk
    ranked = sorted(dedup.values(), key=lambda c: c.score, reverse=True)
    selected: list[ContextChunk] = []
    used = 0
    for chunk in ranked:
        cost = len(chunk.content)
        if selected and used + cost > max_chars:
            continue
        selected.append(chunk)
        used += cost
        if len(selected) >= 10 or used >= max_chars:
            break
    return RetrievalResult(chunks=selected, summary_lines=summary_lines, relation_lines=relation_lines)


def build_prompt(result: RetrievalResult, question: str) -> tuple[str, str]:
    blocks = []
    for index, chunk in enumerate(result.chunks, start=1):
        symbol = f" symbol={chunk.symbol}" if chunk.symbol else ""
        blocks.append(
            f"[{index}] {chunk.path}:{chunk.start_line}-{chunk.end_line}{symbol} ({chunk.reason})\n```\n{chunk.content}\n```"
        )
    context = "\n\n".join(blocks) if blocks else "No source context could be retrieved."
    summary = "\n".join(f"- {line}" for line in result.summary_lines)
    relations = "\n".join(f"- {line}" for line in result.relation_lines)
    user_prompt = (
        "Repository context overview:\n"
        f"{summary}\n\n"
        f"Structural relationships:\n{relations or '- none selected'}\n\n"
        f"Retrieved source context:\n{context}\n\n"
        f"Developer question: {question}\n\n"
        "Answer using only the context above. Cite each code claim as [n] or [path:start-end]."
    )
    return SYSTEM_PROMPT, user_prompt


def fallback_answer(result: RetrievalResult, question: str, reason: str) -> tuple[str, bool]:
    lines = [reason, ""]
    if result.chunks:
        lines.append("Relevant code retrieved from this repository:")
        for index, chunk in enumerate(result.chunks[:6], start=1):
            label = f" ({chunk.symbol})" if chunk.symbol else ""
            first_line = next(
                (line.strip() for line in chunk.content.splitlines() if line.strip()),
                "",
            )
            lines.append(
                f"{index}. {chunk.path}:{chunk.start_line}-{chunk.end_line}{label}"
                + (f" — {first_line[:120]}" if first_line else "")
            )
        if result.relation_lines:
            lines.append("")
            lines.append("Related structure:")
            lines.extend(f"- {line}" for line in result.relation_lines[:6])
        lines.append("")
        lines.append(
            "This response is a retrieval summary, not a generated explanation. Configure an AI provider in Settings to ask follow-up questions."
        )
        return "\n".join(lines), True
    return (
        reason
        + "\n\nNo matching source context was found for this question. Try naming a file, symbol, endpoint or module.",
        True,
    )


def _citations_from_answer(
    answer: str, chunks: list[ContextChunk]
) -> list[dict]:
    citations: list[dict] = []
    seen: set[tuple] = set()
    markers = {int(value) for value in re.findall(r"\[(\d{1,2})\]", answer)}
    for index in sorted(markers):
        if 1 <= index <= len(chunks):
            chunk = chunks[index - 1]
            key = (chunk.path, chunk.start_line, chunk.end_line)
            if key in seen:
                continue
            seen.add(key)
            citations.append(
                {
                    "file_id": chunk.file_id,
                    "path": chunk.path,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "symbol": chunk.symbol,
                    "snippet": "\n".join(chunk.content.splitlines()[:6])[:500],
                }
            )
    path_pattern = re.compile(r"([\w./\-]+\.\w+):(\d+)(?:-(\d+))?")
    for path, start, end in path_pattern.findall(answer):
        for chunk in chunks:
            if chunk.path == path:
                key = (chunk.path, chunk.start_line, chunk.end_line)
                if key in seen:
                    continue
                seen.add(key)
                citations.append(
                    {
                        "file_id": chunk.file_id,
                        "path": chunk.path,
                        "start_line": int(start),
                        "end_line": int(end or start),
                        "symbol": chunk.symbol,
                        "snippet": "\n".join(chunk.content.splitlines()[:6])[:500],
                    }
                )
                break
    if not citations and chunks:
        for chunk in chunks[:4]:
            citations.append(
                {
                    "file_id": chunk.file_id,
                    "path": chunk.path,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "symbol": chunk.symbol,
                    "snippet": "\n".join(chunk.content.splitlines()[:6])[:500],
                }
            )
    return citations


def _append_sources(answer: str, citations: list[dict]) -> str:
    if re.search(r"\[\d{1,2}\]", answer) or re.search(r"\.\w+:\d+", answer):
        return answer
    lines = [answer.rstrip(), "", "Sources:"]
    for citation in citations[:6]:
        lines.append(
            f"- {citation['path']}:{citation['start_line']}-{citation['end_line']}"
            + (f" ({citation['symbol']})" if citation.get("symbol") else "")
        )
    return "\n".join(lines)


def _uncertain(answer: str, chunks: list[ContextChunk]) -> bool:
    if not chunks:
        return True
    lowered = answer.lower()
    markers = (
        "insufficient", "not enough context", "cannot determine", "unable to determine",
        "could not find", "not found in the provided", "no evidence",
    )
    return any(marker in lowered for marker in markers)


async def chat(
    db: Session,
    repository: Repository,
    message: str,
    conversation_id: str | None,
    file_id: str | None,
    symbol_id: str | None,
) -> dict:
    config = get_ai_config(db)
    conversation = None
    if conversation_id:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id,
                Conversation.repository_id == repository.id,
            )
            .first()
        )
    if conversation is None:
        conversation = Conversation(
            repository_id=repository.id,
            title=message.strip()[:80] or "New conversation",
            provider=config.provider,
            model=config.model,
        )
        db.add(conversation)
        db.flush()

    user_message = ConversationMessage(
        conversation_id=conversation.id,
        role="user",
        content=message,
        context_used={"file_id": file_id, "symbol_id": symbol_id},
    )
    db.add(user_message)
    db.flush()

    result = await retrieve(
        db,
        repository,
        message,
        file_id=file_id,
        symbol_id=symbol_id,
        config=config,
        max_chars=config.max_context_chars,
    )
    provider = get_chat_provider(config)
    citations: list[dict] = []
    uncertain = False
    provider_name = config.provider
    model_name = config.model
    answer = ""

    if provider is None:
        answer, uncertain = fallback_answer(
            result,
            message,
            "AI provider is not configured. Set Ollama or an OpenAI-compatible provider in Settings.",
        )
        provider_name = "none"
        model_name = None
        citations = _citations_from_answer(answer, result.chunks)
    else:
        system, prompt = build_prompt(result, message)
        history = (
            db.query(ConversationMessage)
            .filter(
                ConversationMessage.conversation_id == conversation.id,
                ConversationMessage.role.in_(["user", "assistant"]),
            )
            .order_by(ConversationMessage.created_at.desc())
            .limit(8)
            .all()
        )
        messages = [
            {"role": item.role, "content": item.content[:5000]}
            for item in reversed(history[:-1])
        ]
        messages.append({"role": "user", "content": prompt})
        try:
            response = await provider.chat(system, messages)
            answer = response.content.strip()
            citations = _citations_from_answer(answer, result.chunks)
            answer = _append_sources(answer, citations)
            uncertain = _uncertain(answer, result.chunks)
        except ProviderError as exc:
            fallback, _ = fallback_answer(
                result,
                message,
                f"The AI provider could not complete the request: {exc}",
            )
            answer = fallback
            citations = _citations_from_answer(answer, result.chunks)
            uncertain = True
            provider_name = config.provider
        except Exception as exc:
            fallback, _ = fallback_answer(
                result,
                message,
                f"The AI provider failed unexpectedly: {exc}",
            )
            answer = fallback
            citations = _citations_from_answer(answer, result.chunks)
            uncertain = True

    assistant_message = ConversationMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        citations=citations,
        context_used={
            "chunks": [
                {
                    "path": chunk.path,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "symbol": chunk.symbol,
                    "reason": chunk.reason,
                }
                for chunk in result.chunks
            ],
            "summary": result.summary_lines,
        },
        provider=provider_name,
        model=model_name,
        uncertain=uncertain,
    )
    db.add(assistant_message)
    conversation.updated_at = utcnow()
    db.commit()

    return {
        "conversation_id": conversation.id,
        "message_id": assistant_message.id,
        "answer": answer,
        "citations": citations,
        "uncertain": uncertain,
        "provider": provider_name,
        "model": model_name,
        "context_sources": [
            {
                "file_id": chunk.file_id,
                "path": chunk.path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "symbol": chunk.symbol,
                "snippet": "\n".join(chunk.content.splitlines()[:4])[:400],
            }
            for chunk in result.chunks[:6]
        ],
        "suggested_followups": _suggestions(result, message),
        "grounded": bool(result.chunks),
    }


def _suggestions(result: RetrievalResult, question: str) -> list[str]:
    suggestions = [
        "What would break if I changed this module?",
        "Explain the request flow for the most relevant endpoint.",
    ]
    paths = {chunk.path for chunk in result.chunks}
    if any(path.endswith(".py") for path in paths):
        suggestions.insert(0, "Explain the main functions in this Python module.")
    if any(path.endswith((".tsx", ".jsx", ".vue")) for path in paths):
        suggestions.insert(0, "How do these UI components fit together?")
    return suggestions[:3]


async def build_embeddings(db: Session, repository: Repository) -> tuple[int, str | None]:
    config = get_ai_config(db)
    provider = get_embedding_provider(config)
    if provider is None:
        return 0, "Embedding provider is not configured."
    files = (
        db.query(RepoFile)
        .filter(RepoFile.repository_id == repository.id)
        .filter(RepoFile.is_binary.is_(False))
        .filter(RepoFile.language.isnot(None))
        .filter(RepoFile.size_bytes <= 300_000)
        .order_by(RepoFile.path)
        .limit(300)
        .all()
    )
    from app.services.repository_service import read_repository_file

    pending: list[tuple[RepoFile, int, int, str]] = []
    for file in files:
        content = _file_content(repository, file)
        if not content:
            continue
        lines = content.splitlines()
        chunk_size = 80
        overlap = 10
        for start in range(0, len(lines), chunk_size - overlap):
            end = min(len(lines), start + chunk_size)
            chunk = "\n".join(lines[start:end])
            if len(chunk.strip()) < 80:
                continue
            pending.append((file, start + 1, end, chunk[:6000]))
            if len(pending) >= 600:
                break
        if len(pending) >= 600:
            break

    db.query(Embedding).filter(Embedding.repository_id == repository.id).delete()
    db.commit()
    total = 0
    batch_size = 8
    for index in range(0, len(pending), batch_size):
        batch = pending[index : index + batch_size]
        try:
            vectors = await provider.embed([item[3] for item in batch])
        except Exception as exc:
            return total, f"Embedding generation stopped after {total} chunks: {exc}"
        for (file, start, end, content), vector in zip(batch, vectors):
            db.add(
                Embedding(
                    repository_id=repository.id,
                    file_id=file.id,
                    chunk_index=start,
                    content=content,
                    start_line=start,
                    end_line=end,
                    vector=vector,
                    model=config.embedding_model,
                )
            )
            total += 1
        db.commit()
    repository.import_metadata = {
        **(repository.import_metadata or {}),
        "embeddingModel": config.embedding_model,
        "embeddingCount": total,
    }
    db.commit()
    return total, None


def assistant_status(db: Session, repository: Repository | None = None) -> dict:
    config = get_ai_config(db)
    count = 0
    if repository is not None:
        count = (
            db.query(Embedding)
            .filter(Embedding.repository_id == repository.id)
            .count()
        )
    if not config.chat_configured:
        message = (
            "AI is optional and not configured. Structural analysis and search work without it. "
            "Configure Ollama or an OpenAI-compatible endpoint in Settings to enable generated answers."
        )
    else:
        message = f"Connected provider configuration: {config.provider} / {config.model}."
    return {
        "configured": config.chat_configured,
        "provider": config.provider,
        "model": config.model if config.chat_configured else None,
        "base_url": config.base_url,
        "embeddings_configured": config.embeddings_configured,
        "embedding_model": config.embedding_model if config.embeddings_configured else None,
        "embedding_count": count,
        "message": message,
    }
