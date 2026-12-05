from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    assistant,
    files,
    graphs,
    intelligence,
    overview,
    repositories,
    search,
    settings as settings_routes,
    symbols,
    system,
)
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.security import UnsafePathError
from app.database.session import SessionLocal, init_db
from app.models import AnalysisRun, Repository

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


def _recover_interrupted_runs() -> None:
    """Mark runs left running by a previous process as failed."""
    db = SessionLocal()
    try:
        stale = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.status.in_(["pending", "running"]))
            .all()
        )
        for run in stale:
            run.status = "failed"
            run.error = "Analysis was interrupted by a server restart. Run analysis again."
            repository = db.get(Repository, run.repository_id)
            if repository is not None and repository.status in ("pending", "analyzing"):
                repository.status = "failed"
        if stale:
            db.commit()
            logger.warning("Marked %s interrupted analysis run(s) as failed.", len(stale))
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings.ensure_dirs()
    init_db()
    _recover_interrupted_runs()
    logger.info(
        "CodeAtlas API started environment=%s database=%s",
        settings.environment,
        settings.database_url.split("://")[0],
    )
    yield


app = FastAPI(
    title="CodeAtlas API",
    version="1.0.0",
    description=(
        "CodeAtlas is a codebase intelligence platform. The API exposes repository "
        "import, static analysis, dependency and call graphs, API/database inventories, "
        "structural and semantic search, impact analysis and an optional grounded AI assistant."
    ),
    lifespan=lifespan,
    docs_url=f"{settings.api_prefix}/docs",
    redoc_url=f"{settings.api_prefix}/redoc",
    openapi_url=f"{settings.api_prefix}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(UnsafePathError)
async def unsafe_path_handler(_request: Request, exc: UnsafePathError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


api_routers = [
    system.router,
    repositories.router,
    overview.router,
    files.router,
    symbols.router,
    graphs.router,
    intelligence.router,
    search.router,
    assistant.router,
    settings_routes.router,
]

for router in api_routers:
    app.include_router(router, prefix=settings.api_prefix)


if FRONTEND_DIST.exists():
    from starlette.exceptions import HTTPException as StarletteHTTPException

    class SPAStaticFiles(StaticFiles):
        """Serve built assets and fall back to index.html for client-side routes."""

        async def get_response(self, path: str, scope):  # type: ignore[override]
            try:
                return await super().get_response(path, scope)
            except StarletteHTTPException as exc:
                if exc.status_code == 404 and not path.startswith("api/"):
                    return await super().get_response("index.html", scope)
                raise

    app.mount("/", SPAStaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
else:
    @app.get("/", tags=["System"])
    def root():
        return {
            "name": settings.app_name,
            "version": "1.0.0",
            "docs": f"{settings.api_prefix}/docs",
            "message": (
                "CodeAtlas API is running. The frontend build was not found; run the "
                "Vite dev server (frontend) or build it to serve the UI from here."
            ),
        }
