from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import repository_name_from_url
from app.database.base import new_id
from app.database.session import get_db
from app.models import AnalysisRun, Repository
from app.schemas.repository import (
    AnalysisRunOut,
    AnalysisTriggerResponse,
    GitImportRequest,
    LocalImportRequest,
    RepositoryCreated,
    RepositoryDetail,
    RepositoryOut,
    RepositoryUpdate,
)
from app.services.repository_service import (
    clone_git_repository,
    copy_local_repository,
    import_zip,
    normalize_repository_name,
    remove_repository_storage,
    repository_storage_root,
)
from app.workers.queue import enqueue_analysis

router = APIRouter(prefix="/repositories", tags=["Repositories"])


def _latest_run(db: Session, repository_id: str) -> AnalysisRun | None:
    return (
        db.query(AnalysisRun)
        .filter(AnalysisRun.repository_id == repository_id)
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )


def _create_repository(
    db: Session,
    *,
    name: str,
    source_type: str,
    storage_path: Path,
    source_url: str | None = None,
    metadata: dict | None = None,
) -> Repository:
    repository = Repository(
        id=new_id(),
        name=normalize_repository_name(name),
        source_type=source_type,
        source_url=source_url,
        storage_path=str(storage_path.resolve()),
        status="pending",
        excluded_patterns=[],
        import_metadata=metadata or {},
    )
    db.add(repository)
    db.flush()
    run = AnalysisRun(
        id=new_id(),
        repository_id=repository.id,
        status="pending",
        stage="queued",
        progress=0,
        options={},
    )
    db.add(run)
    repository.last_analysis_id = run.id
    db.commit()
    db.refresh(repository)
    db.refresh(run)
    enqueue_analysis(repository.id, run.id, {})
    return repository, run


@router.get("", response_model=list[RepositoryOut])
def list_repositories(db: Session = Depends(get_db)):
    return (
        db.query(Repository)
        .order_by(Repository.updated_at.desc())
        .limit(200)
        .all()
    )


@router.post("/git", response_model=RepositoryCreated, status_code=status.HTTP_201_CREATED)
def import_git_repository(payload: GitImportRequest, db: Session = Depends(get_db)):
    repository_id = new_id()
    storage = repository_storage_root(repository_id)
    try:
        clone_info = clone_git_repository(payload.git_url, storage)
    except HTTPException:
        shutil.rmtree(storage.parent, ignore_errors=True)
        raise
    name = payload.name or repository_name_from_url(payload.git_url)
    try:
        repository, run = _create_repository(
            db,
            name=name,
            source_type="git",
            storage_path=storage,
            source_url=clone_info["url"],
            metadata={
                "branch": clone_info["branch"],
                "cloneSeconds": clone_info["clone_seconds"],
                "originalUrl": payload.git_url,
            },
        )
    except Exception:
        shutil.rmtree(storage.parent, ignore_errors=True)
        raise
    repository.default_branch = clone_info.get("branch")
    db.commit()
    return {"repository": repository, "analysis": run}


@router.post("/upload", response_model=RepositoryCreated, status_code=status.HTTP_201_CREATED)
def import_uploaded_repository(
    file: UploadFile = File(...), db: Session = Depends(get_db)
):
    filename = file.filename or "repository.zip"
    repository_id = new_id()
    storage = repository_storage_root(repository_id)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            delete=False, dir=settings.uploads_dir, suffix=".zip"
        ) as temp:
            temp_path = Path(temp.name)
            total = 0
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Upload exceeds the {settings.max_upload_bytes // (1024 * 1024)} MB limit.",
                    )
                temp.write(chunk)
        with open(temp_path, "rb") as handle:
            extracted = import_zip(handle, filename, repository_id, storage)
        repository, run = _create_repository(
            db,
            name=filename.removesuffix(".zip"),
            source_type="zip",
            storage_path=extracted,
            source_url=None,
            metadata={"archive": filename, "uploadBytes": total},
        )
        return {"repository": repository, "analysis": run}
    except HTTPException:
        shutil.rmtree(storage.parent, ignore_errors=True)
        raise
    except Exception:
        shutil.rmtree(storage.parent, ignore_errors=True)
        raise
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@router.post("/local", response_model=RepositoryCreated, status_code=status.HTTP_201_CREATED)
def import_local_repository(payload: LocalImportRequest, db: Session = Depends(get_db)):
    repository_id = new_id()
    storage = repository_storage_root(repository_id)
    try:
        copy_local_repository(Path(payload.path), storage)
        repository, run = _create_repository(
            db,
            name=payload.name or Path(payload.path).name or "local-repository",
            source_type="local",
            storage_path=storage,
            source_url=None,
            metadata={"originalPath": str(Path(payload.path).expanduser())},
        )
        return {"repository": repository, "analysis": run}
    except HTTPException:
        shutil.rmtree(storage.parent, ignore_errors=True)
        raise
    except Exception:
        shutil.rmtree(storage.parent, ignore_errors=True)
        raise


@router.get("/{repository_id}", response_model=RepositoryDetail)
def get_repository_detail(repository_id: str, db: Session = Depends(get_db)):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    latest = _latest_run(db, repository_id)
    return {
        "id": repository.id,
        "name": repository.name,
        "source_type": repository.source_type,
        "source_url": repository.source_url,
        "status": repository.status,
        "primary_language": repository.primary_language,
        "languages": repository.languages,
        "frameworks": repository.frameworks,
        "file_count": repository.file_count,
        "directory_count": repository.directory_count,
        "line_count": repository.line_count,
        "symbol_count": repository.symbol_count,
        "endpoint_count": repository.endpoint_count,
        "dependency_count": repository.dependency_count,
        "summary": repository.summary,
        "description": repository.description,
        "excluded_patterns": repository.excluded_patterns or [],
        "import_metadata": repository.import_metadata or {},
        "last_analysis_id": repository.last_analysis_id,
        "last_analyzed_at": repository.last_analyzed_at,
        "created_at": repository.created_at,
        "updated_at": repository.updated_at,
        "latest_analysis": latest,
    }


@router.patch("/{repository_id}", response_model=RepositoryOut)
def update_repository(
    repository_id: str, payload: RepositoryUpdate, db: Session = Depends(get_db)
):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    if payload.name is not None:
        repository.name = normalize_repository_name(payload.name)
    if payload.excluded_patterns is not None:
        cleaned = [item.strip() for item in payload.excluded_patterns if item.strip()]
        repository.excluded_patterns = cleaned[:100]
    db.commit()
    db.refresh(repository)
    return repository


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_repository(repository_id: str, db: Session = Depends(get_db)):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    active = (
        db.query(AnalysisRun)
        .filter(
            AnalysisRun.repository_id == repository_id,
            AnalysisRun.status.in_(["pending", "running"]),
        )
        .count()
    )
    if active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Analysis is currently running. Wait for it to finish before deleting the repository.",
        )
    storage_path = repository.storage_path
    db.delete(repository)
    db.commit()
    remove_repository_storage(storage_path)
    return None


@router.post("/{repository_id}/analyze", response_model=AnalysisTriggerResponse, status_code=status.HTTP_202_ACCEPTED)
def trigger_analysis(repository_id: str, db: Session = Depends(get_db)):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    active = (
        db.query(AnalysisRun)
        .filter(
            AnalysisRun.repository_id == repository_id,
            AnalysisRun.status.in_(["pending", "running"]),
        )
        .first()
    )
    if active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An analysis is already queued or running for this repository.",
        )
    run = AnalysisRun(
        id=new_id(),
        repository_id=repository_id,
        status="pending",
        stage="queued",
        progress=0,
        options={},
    )
    db.add(run)
    repository.status = "pending"
    repository.last_analysis_id = run.id
    db.commit()
    enqueue_analysis(repository_id, run.id, {})
    db.refresh(run)
    return {"analysis": run}


@router.get("/{repository_id}/analysis", response_model=AnalysisRunOut)
def latest_analysis(repository_id: str, db: Session = Depends(get_db)):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    run = _latest_run(db, repository_id)
    if run is None:
        raise HTTPException(status_code=404, detail="No analysis has been started for this repository.")
    return run


@router.get("/{repository_id}/analysis/history", response_model=list[AnalysisRunOut])
def analysis_history(repository_id: str, db: Session = Depends(get_db)):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    return (
        db.query(AnalysisRun)
        .filter(AnalysisRun.repository_id == repository_id)
        .order_by(AnalysisRun.created_at.desc())
        .limit(25)
        .all()
    )
