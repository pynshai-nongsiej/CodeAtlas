from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_repository, page_meta, pagination, split_csv
from app.api.serializers import symbol_payload, symbol_ref
from app.database.session import get_db
from app.models import (
    ApiEndpoint,
    DatabaseModel,
    FunctionCall,
    RepoFile,
    Symbol,
)
from app.schemas.common import Page
from app.schemas.symbol import SymbolDetail, SymbolFilterOptions, SymbolOut
from app.services.repository_service import read_repository_file

router = APIRouter(tags=["Symbols"])


@router.get("/repositories/{repository_id}/symbols", response_model=Page[SymbolOut])
def list_symbols(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    page: tuple[int, int] = Depends(pagination),
    q: str | None = Query(default=None, max_length=256),
    types: str | None = Query(default=None, description="Comma-separated symbol types"),
    language: str | None = Query(default=None),
    file_id: str | None = Query(default=None, alias="fileId"),
    sort: str = Query(default="name", pattern="^(name|line|complexity)$"),
):
    page_number, page_size = page
    query = (
        db.query(Symbol, RepoFile)
        .join(RepoFile, Symbol.file_id == RepoFile.id)
        .filter(Symbol.repository_id == repository.id)
    )
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Symbol.name.ilike(like),
                Symbol.qualified_name.ilike(like),
                Symbol.signature.ilike(like),
            )
        )
    type_list = split_csv(types)
    if type_list:
        query = query.filter(Symbol.symbol_type.in_(type_list))
    if language:
        query = query.filter(Symbol.language == language)
    if file_id:
        query = query.filter(Symbol.file_id == file_id)
    total = query.count()
    if sort == "line":
        query = query.order_by(RepoFile.path, Symbol.start_line)
    elif sort == "complexity":
        query = query.order_by((Symbol.end_line - Symbol.start_line).desc())
    else:
        query = query.order_by(Symbol.name, RepoFile.path)
    rows = (
        query.offset((page_number - 1) * page_size).limit(page_size).all()
    )
    items = []
    for symbol, file in rows:
        items.append(symbol_payload(symbol, file))
    return {"items": items, "meta": page_meta(total, page_number, page_size)}


@router.get(
    "/repositories/{repository_id}/symbols/filters",
    response_model=SymbolFilterOptions,
)
def symbol_filters(repository=Depends(get_repository), db: Session = Depends(get_db)):
    type_rows = (
        db.query(Symbol.symbol_type, func.count(Symbol.id))
        .filter(Symbol.repository_id == repository.id)
        .group_by(Symbol.symbol_type)
        .order_by(func.count(Symbol.id).desc())
        .all()
    )
    language_rows = (
        db.query(Symbol.language, func.count(Symbol.id))
        .filter(Symbol.repository_id == repository.id)
        .group_by(Symbol.language)
        .order_by(func.count(Symbol.id).desc())
        .all()
    )
    total = db.query(Symbol).filter(Symbol.repository_id == repository.id).count()
    return {
        "types": [{"name": name, "count": count} for name, count in type_rows],
        "languages": [
            {"name": name, "count": count} for name, count in language_rows
        ],
        "total": total,
    }


def _symbol_with_file(db: Session, repository_id: str, symbol_id: str):
    row = (
        db.query(Symbol, RepoFile)
        .join(RepoFile, Symbol.file_id == RepoFile.id)
        .filter(Symbol.id == symbol_id, Symbol.repository_id == repository_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Symbol not found in this repository.")
    return row


@router.get("/repositories/{repository_id}/symbols/{symbol_id}", response_model=SymbolDetail)
def symbol_detail(
    symbol_id: str, repository=Depends(get_repository), db: Session = Depends(get_db)
):
    symbol, file = _symbol_with_file(db, repository.id, symbol_id)
    parent = (
        db.query(Symbol).filter(Symbol.id == symbol.parent_symbol_id).first()
        if symbol.parent_symbol_id
        else None
    )
    children = (
        db.query(Symbol)
        .filter(Symbol.parent_symbol_id == symbol.id)
        .order_by(Symbol.start_line)
        .all()
    )

    outgoing = (
        db.query(FunctionCall, Symbol, RepoFile)
        .outerjoin(Symbol, FunctionCall.callee_symbol_id == Symbol.id)
        .outerjoin(RepoFile, Symbol.file_id == RepoFile.id)
        .filter(
            FunctionCall.caller_symbol_id == symbol.id,
            FunctionCall.repository_id == repository.id,
        )
        .order_by(FunctionCall.line)
        .limit(120)
        .all()
    )
    incoming = (
        db.query(FunctionCall, Symbol, RepoFile)
        .join(Symbol, FunctionCall.caller_symbol_id == Symbol.id)
        .join(RepoFile, Symbol.file_id == RepoFile.id)
        .filter(
            FunctionCall.callee_symbol_id == symbol.id,
            FunctionCall.repository_id == repository.id,
        )
        .order_by(FunctionCall.line)
        .limit(120)
        .all()
    )

    code = None
    if not file.is_binary and not file.is_secret:
        try:
            content, _truncated, _size, _lines = read_repository_file(
                repository.storage_path, file.path, max_bytes=800_000
            )
            lines = content.splitlines()
            start = max(1, symbol.start_line)
            end = min(len(lines), symbol.end_line)
            code = {
                "content": "\n".join(lines[start - 1 : end]),
                "start_line": start,
                "end_line": end,
            }
        except Exception:
            code = None

    related = []
    if symbol.symbol_type in ("class", "struct", "interface", "trait"):
        related_rows = (
            db.query(Symbol, RepoFile)
            .join(RepoFile, Symbol.file_id == RepoFile.id)
            .filter(
                Symbol.repository_id == repository.id,
                Symbol.symbol_type.in_(["function", "method"]),
                Symbol.file_id == symbol.file_id,
                Symbol.start_line > symbol.start_line,
                Symbol.end_line <= symbol.end_line,
            )
            .limit(30)
            .all()
        )
        related = [symbol_ref(item, item_file) for item, item_file in related_rows]

    endpoint = (
        db.query(ApiEndpoint)
        .filter(
            ApiEndpoint.handler_symbol_id == symbol.id,
            ApiEndpoint.repository_id == repository.id,
        )
        .first()
    )
    database_model = (
        db.query(DatabaseModel)
        .filter(
            DatabaseModel.repository_id == repository.id,
            DatabaseModel.name == symbol.name,
        )
        .first()
    )

    payload = symbol_payload(symbol, file, parent)
    payload.update(
        {
            "code": code,
            "parent": symbol_ref(parent, file) if parent else None,
            "children": [symbol_ref(child, file) for child in children],
            "imports": [],
            "calls": [
                {
                    "caller": symbol_ref(symbol, file),
                    "callee": symbol_ref(callee, callee_file) if callee else None,
                    "callee_name": call.callee_name,
                    "line": call.line,
                    "file_path": file.path,
                    "resolved": call.is_resolved,
                    "confidence": call.confidence,
                    "strategy": call.resolution_strategy,
                }
                for call, callee, callee_file in outgoing
            ],
            "called_by": [
                {
                    "caller": symbol_ref(caller, caller_file),
                    "callee": symbol_ref(symbol, file),
                    "callee_name": symbol.name,
                    "line": call.line,
                    "file_path": caller_file.path,
                    "resolved": call.is_resolved,
                    "confidence": call.confidence,
                    "strategy": call.resolution_strategy,
                }
                for call, caller, caller_file in incoming
            ],
            "related": related,
            "endpoint": {
                "id": endpoint.id,
                "method": endpoint.method,
                "path": endpoint.path,
                "framework": endpoint.framework,
            }
            if endpoint
            else None,
            "database_model": {
                "id": database_model.id,
                "name": database_model.name,
                "orm": database_model.orm,
                "table_name": database_model.table_name,
            }
            if database_model
            else None,
        }
    )
    return payload


@router.get(
    "/repositories/{repository_id}/symbols/{symbol_id}/references",
)
def symbol_references(
    symbol_id: str, repository=Depends(get_repository), db: Session = Depends(get_db)
):
    symbol, file = _symbol_with_file(db, repository.id, symbol_id)
    references = (
        db.query(FunctionCall, Symbol, RepoFile)
        .join(Symbol, FunctionCall.caller_symbol_id == Symbol.id)
        .join(RepoFile, Symbol.file_id == RepoFile.id)
        .filter(
            FunctionCall.callee_symbol_id == symbol.id,
            FunctionCall.repository_id == repository.id,
        )
        .order_by(RepoFile.path, FunctionCall.line)
        .all()
    )
    return {
        "symbol": symbol_ref(symbol, file),
        "references": [
            {
                "caller": symbol_ref(caller, caller_file),
                "line": call.line,
                "confidence": call.confidence,
            }
            for call, caller, caller_file in references
        ],
        "count": len(references),
    }
