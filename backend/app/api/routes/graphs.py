from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_repository
from app.database.session import get_db
from app.models import RepoFile, Symbol
from app.schemas.graph import CallGraph, DependencyGraph
from app.schemas.impact import ImpactResponse
from app.services.graph_service import build_call_graph, build_dependency_graph, build_impact

router = APIRouter(tags=["Graphs"])


@router.get(
    "/repositories/{repository_id}/graph/dependencies",
    response_model=DependencyGraph,
)
def dependency_graph(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    view: str = Query(default="file", pattern="^(file|module|package)$"),
    focus: str | None = Query(default=None),
    depth: int = Query(default=2, ge=1, le=6),
    q: str | None = Query(default=None),
    language: str | None = Query(default=None),
    limit: int = Query(default=250, ge=10, le=1500),
    include_external: bool = Query(default=False, alias="includeExternal"),
):
    payload = build_dependency_graph(
        db,
        repository.id,
        view=view,
        focus=focus,
        depth=depth,
        query=q,
        language=language,
        limit=limit,
        include_external=include_external,
    )
    return payload


@router.get("/repositories/{repository_id}/graph/calls", response_model=CallGraph)
def call_graph(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    root_symbol_id: str | None = Query(default=None, alias="rootSymbolId"),
    depth: int = Query(default=2, ge=1, le=6),
    direction: str = Query(default="both", pattern="^(both|callers|callees)$"),
    limit: int = Query(default=200, ge=10, le=800),
):
    if root_symbol_id:
        exists = (
            db.query(Symbol)
            .filter(Symbol.id == root_symbol_id, Symbol.repository_id == repository.id)
            .first()
        )
        if exists is None:
            raise HTTPException(status_code=404, detail="Root symbol not found.")
    return build_call_graph(
        db,
        repository.id,
        root_symbol_id=root_symbol_id,
        depth=depth,
        direction=direction,
        limit=limit,
    )


@router.get("/repositories/{repository_id}/impact", response_model=ImpactResponse)
def impact_analysis(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    symbol_id: str | None = Query(default=None, alias="symbolId"),
    file_id: str | None = Query(default=None, alias="fileId"),
    depth: int = Query(default=3, ge=1, le=6),
):
    if not symbol_id and not file_id:
        raise HTTPException(
            status_code=422, detail="Provide either symbolId or fileId for impact analysis."
        )
    payload = build_impact(
        db, repository.id, symbol_id=symbol_id, file_id=file_id, depth=depth
    )
    if payload is None:
        raise HTTPException(
            status_code=404,
            detail="The requested symbol or file was not found in this repository.",
        )
    return payload


@router.get("/repositories/{repository_id}/files/{file_id}/impact", response_model=ImpactResponse)
def file_impact(
    file_id: str,
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    depth: int = Query(default=3, ge=1, le=6),
):
    file = (
        db.query(RepoFile)
        .filter(RepoFile.id == file_id, RepoFile.repository_id == repository.id)
        .first()
    )
    if file is None:
        raise HTTPException(status_code=404, detail="File not found.")
    payload = build_impact(db, repository.id, file_id=file_id, depth=depth)
    if payload is None:
        raise HTTPException(status_code=404, detail="File not found.")
    return payload
