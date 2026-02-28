from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from paul_dirac.api.models import NotesUpdate, PaperList, PaperOut, PaperStats, ReadStatusUpdate
from paul_dirac.db.queries import get_paper_by_id, get_paper_stats, get_papers, mark_paper_read, update_paper_notes

router = APIRouter(prefix="/papers", tags=["papers"])


@router.get("/stats", response_model=PaperStats)
async def paper_stats() -> dict:
    """Get aggregate statistics about stored papers."""
    return await get_paper_stats()


@router.get("", response_model=PaperList)
async def list_papers(
    topic_id: int | None = Query(None, description="Filter by topic ID"),
    is_read: bool | None = Query(None, description="Filter by read status"),
    category: str | None = Query(None, description="Filter by primary arXiv category"),
    min_score: float | None = Query(None, ge=0, le=1, description="Minimum relevance score"),
    search: str | None = Query(None, min_length=1, max_length=200, description="Search title/abstract"),
    limit: int = Query(50, ge=1, le=200, description="Results per page"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
) -> dict:
    """List papers with filtering, search, and pagination."""
    papers, total = await get_papers(
        topic_id=topic_id,
        is_read=is_read,
        category=category,
        min_score=min_score,
        search=search,
        limit=limit,
        offset=offset,
    )
    return {"papers": papers, "total": total, "limit": limit, "offset": offset}


@router.get("/{paper_id}", response_model=PaperOut)
async def get_paper(paper_id: int) -> dict:
    """Get a single paper by ID."""
    paper = await get_paper_by_id(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


@router.patch("/{paper_id}/read", response_model=PaperOut)
async def toggle_read(paper_id: int, body: ReadStatusUpdate) -> dict:
    """Mark a paper as read or unread."""
    paper = await mark_paper_read(paper_id, body.is_read)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


@router.patch("/{paper_id}/notes", response_model=PaperOut)
async def set_notes(paper_id: int, body: NotesUpdate) -> dict:
    """Add or update notes on a paper."""
    paper = await update_paper_notes(paper_id, body.notes)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper
