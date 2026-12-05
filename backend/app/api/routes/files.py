from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_repository, page_meta, pagination
from app.api.serializers import file_payload, symbol_payload, symbol_ref
from app.database.session import get_db
from app.models import (
    AnalysisFinding,
    ApiEndpoint,
    ImportRecord,
    RepoFile,
    Symbol,
)
from app.schemas.common import Page
from app.schemas.file import FileContent, FileDetail, FileOut, FileTreeResponse
from app.schemas.symbol import SymbolOut
from app.services.overview_service import build_file_tree, count_tree
from app.services.repository_service import read_repository_file

router = APIRouter(tags=["Files"])


@router.get("/repositories/{repository_id}/files", response_model=Page[FileOut])
def list_files(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    page: tuple[int, int] = Depends(pagination),
    q: str | None = Query(default=None, max_length=256),
    language: str | None = Query(default=None),
    directory: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    page_number, page_size = page
    query = db.query(RepoFile).filter(RepoFile.repository_id == repository.id)
    if q:
        query = query.filter(RepoFile.path.ilike(f"%{q}%"))
    if language:
        query = query.filter(RepoFile.language == language)
    if directory:
        query = query.filter(RepoFile.path.like(f"{directory.rstrip('/')}%"))
    if status == "binary":
        query = query.filter(RepoFile.is_binary.is_(True))
    elif status == "source":
        query = query.filter(RepoFile.is_binary.is_(False), RepoFile.language.isnot(None))
    elif status == "unsupported":
        query = query.filter(RepoFile.is_binary.is_(False), RepoFile.language.is_(None))
    elif status == "partial":
        query = query.filter(RepoFile.parse_status.in_(["partial", "failed"]))
    total = query.count()
    files = (
        query.order_by(RepoFile.path)
        .offset((page_number - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [file_payload(file) for file in files],
        "meta": page_meta(total, page_number, page_size),
    }


@router.get("/repositories/{repository_id}/files/tree", response_model=FileTreeResponse)
def file_tree(repository=Depends(get_repository), db: Session = Depends(get_db)):
    files = (
        db.query(RepoFile)
        .filter(RepoFile.repository_id == repository.id)
        .order_by(RepoFile.path)
        .all()
    )
    nodes = build_file_tree(files)
    total_files, total_directories = count_tree(nodes)
    return {
        "nodes": nodes,
        "total_files": total_files,
        "total_directories": total_directories,
    }


def _get_file(db: Session, repository_id: str, file_id: str) -> RepoFile:
    file = (
        db.query(RepoFile)
        .filter(RepoFile.id == file_id, RepoFile.repository_id == repository_id)
        .first()
    )
    if file is None:
        raise HTTPException(status_code=404, detail="File not found in this repository.")
    return file


@router.get(
    "/repositories/{repository_id}/files/{file_id}", response_model=FileDetail
)
def file_detail(
    file_id: str, repository=Depends(get_repository), db: Session = Depends(get_db)
):
    file = _get_file(db, repository.id, file_id)
    symbols = (
        db.query(Symbol)
        .filter(Symbol.file_id == file.id, Symbol.repository_id == repository.id)
        .order_by(Symbol.start_line)
        .all()
    )
    imports = (
        db.query(ImportRecord, RepoFile)
        .outerjoin(RepoFile, ImportRecord.resolved_file_id == RepoFile.id)
        .filter(
            ImportRecord.file_id == file.id,
            ImportRecord.repository_id == repository.id,
        )
        .order_by(ImportRecord.line)
        .all()
    )
    imported_by = (
        db.query(ImportRecord, RepoFile)
        .join(RepoFile, ImportRecord.file_id == RepoFile.id)
        .filter(
            ImportRecord.resolved_file_id == file.id,
            ImportRecord.repository_id == repository.id,
        )
        .limit(80)
        .all()
    )
    endpoints = (
        db.query(ApiEndpoint)
        .filter(
            ApiEndpoint.file_id == file.id,
            ApiEndpoint.repository_id == repository.id,
        )
        .count()
    )
    findings = (
        db.query(AnalysisFinding)
        .filter(
            AnalysisFinding.file_id == file.id,
            AnalysisFinding.repository_id == repository.id,
        )
        .order_by(AnalysisFinding.severity)
        .limit(30)
        .all()
    )
    first_lines = None
    if not file.is_binary and not file.is_secret:
        try:
            content, _truncated, _size, _lines = read_repository_file(
                repository.storage_path, file.path, max_bytes=4000
            )
            first_lines = "\n".join(content.splitlines()[:24])
        except Exception:
            first_lines = None
    payload = file_payload(file)
    payload.update(
        {
            "imports": [
                {
                    "path": target.path if target else record.module,
                    "file_id": record.resolved_file_id,
                    "module": record.module,
                    "external": record.is_external,
                    "line": record.line,
                    "confidence": "confirmed" if record.resolved_file_id else "inferred",
                }
                for record, target in imports
            ],
            "imported_by": [
                {
                    "path": source.path,
                    "file_id": source.id,
                    "module": record.module,
                    "external": False,
                    "line": record.line,
                    "confidence": "confirmed",
                }
                for record, source in imported_by
            ],
            "symbols": [
                symbol_ref(symbol, file) for symbol in symbols
            ],
            "endpoint_count": endpoints,
            "findings": [
                {
                    "id": finding.id,
                    "findingType": finding.finding_type,
                    "severity": finding.severity,
                    "title": finding.title,
                    "line": finding.line,
                }
                for finding in findings
            ],
            "first_lines": first_lines,
        }
    )
    return payload


@router.get(
    "/repositories/{repository_id}/files/{file_id}/content",
    response_model=FileContent,
)
def file_content(
    file_id: str,
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    start_line: int | None = Query(default=None, ge=1, alias="startLine"),
    end_line: int | None = Query(default=None, ge=1, alias="endLine"),
):
    file = _get_file(db, repository.id, file_id)
    if file.is_binary:
        raise HTTPException(status_code=415, detail="Binary files cannot be previewed.")
    if file.is_secret:
        raise HTTPException(
            status_code=403,
            detail="This file matches secret-file patterns and is not readable through the API.",
        )
    try:
        content, truncated, size, line_count = read_repository_file(
            repository.storage_path, file.path, max_bytes=800_000
        )
    except HTTPException:
        raise
    if start_line or end_line:
        lines = content.splitlines()
        start = (start_line or 1) - 1
        end = end_line or len(lines)
        content = "\n".join(lines[start:end])
    return {
        "id": file.id,
        "path": file.path,
        "language": file.language,
        "content": content,
        "line_count": line_count,
        "size_bytes": size,
        "truncated": truncated,
        "is_binary": file.is_binary,
        "readme": file.name.lower().startswith("readme"),
    }


@router.get(
    "/repositories/{repository_id}/files/{file_id}/symbols",
    response_model=list[SymbolOut],
)
def file_symbols(
    file_id: str, repository=Depends(get_repository), db: Session = Depends(get_db)
):
    file = _get_file(db, repository.id, file_id)
    symbols = (
        db.query(Symbol)
        .filter(Symbol.file_id == file.id, Symbol.repository_id == repository.id)
        .order_by(Symbol.start_line)
        .all()
    )
    parent_map = {symbol.id: symbol for symbol in symbols}
    return [
        symbol_payload(symbol, file, parent_map.get(symbol.parent_symbol_id))
        for symbol in symbols
    ]


@router.get("/repositories/{repository_id}/languages")
def language_summary(repository=Depends(get_repository), db: Session = Depends(get_db)):
    rows = (
        db.query(
            RepoFile.language,
            func.count(RepoFile.id),
            func.coalesce(func.sum(RepoFile.line_count), 0),
        )
        .filter(
            RepoFile.repository_id == repository.id,
            RepoFile.language.isnot(None),
        )
        .group_by(RepoFile.language)
        .order_by(func.count(RepoFile.id).desc())
        .all()
    )
    return [
        {"name": language, "files": count, "lines": int(lines)}
        for language, count, lines in rows
    ]
