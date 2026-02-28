from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from paul_dirac.db.pool import close_pool, get_pool
from paul_dirac.db.queries import init_schema

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage DB pool and scheduler lifecycle."""
    # Startup
    await get_pool()
    await init_schema()
    log.info("api_database_ready")
    yield
    # Shutdown
    await close_pool()
    log.info("api_shutdown_complete")


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    app = FastAPI(
        title="Paul Dirac",
        description="arXiv paper discovery agent — management API",
        version="0.1.0",
        lifespan=lifespan,
    )

    from paul_dirac.api.routers.agent import router as agent_router
    from paul_dirac.api.routers.papers import router as papers_router
    from paul_dirac.api.routers.topics import router as topics_router

    app.include_router(topics_router, prefix="/api")
    app.include_router(papers_router, prefix="/api")
    app.include_router(agent_router, prefix="/api")

    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok"}

    return app
