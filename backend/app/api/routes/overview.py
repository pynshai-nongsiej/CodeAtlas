from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_repository
from app.api.serializers import repository_payload
from app.database.session import get_db
from app.schemas.repository import OverviewResponse
from app.services.overview_service import build_overview

router = APIRouter(tags=["Overview"])


@router.get(
    "/repositories/{repository_id}/overview",
    response_model=OverviewResponse,
)
def repository_overview(
    repository=Depends(get_repository), db: Session = Depends(get_db)
):
    overview = build_overview(db, repository)
    latest = overview["latest_analysis"]
    return {
        "repository": repository_payload(repository),
        "summary": repository.summary,
        "latest_analysis": latest,
        "language_distribution": overview["language_distribution"],
        "top_modules": overview["top_modules"],
        "important_symbols": overview["important_symbols"],
        "architecture_preview": overview["architecture_preview"],
        "findings": overview["findings"],
        "structure": overview["structure"],
        "dependency_summary": overview["dependency_summary"],
        "endpoint_summary": overview["endpoint_summary"],
        "recent_files": overview["recent_files"],
    }
