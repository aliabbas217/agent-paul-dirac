from __future__ import annotations

from fastapi import APIRouter, HTTPException

from paul_dirac.api.models import TopicCreate, TopicOut, TopicUpdate
from paul_dirac.db.queries import create_topic, delete_topic, get_all_topics, get_topic_by_id, update_topic

router = APIRouter(prefix="/topics", tags=["topics"])


@router.get("", response_model=list[TopicOut])
async def list_topics() -> list[dict]:
    """List all topics with paper counts."""
    return await get_all_topics()


@router.get("/{topic_id}", response_model=TopicOut)
async def get_topic(topic_id: int) -> dict:
    """Get a single topic by ID."""
    topic = await get_topic_by_id(topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    # get_topic_by_id doesn't include paper_count, so default it
    topic.setdefault("paper_count", 0)
    return topic


@router.post("", response_model=TopicOut, status_code=201)
async def add_topic(body: TopicCreate) -> dict:
    """Create a new topic."""
    topic = await create_topic(
        name=body.name,
        arxiv_categories=body.arxiv_categories,
        keywords=body.keywords,
    )
    topic["paper_count"] = 0
    return topic


@router.patch("/{topic_id}", response_model=TopicOut)
async def patch_topic(topic_id: int, body: TopicUpdate) -> dict:
    """Update a topic's fields (name, categories, keywords, is_active)."""
    topic = await update_topic(topic_id, **body.model_dump(exclude_unset=True))
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    topic.setdefault("paper_count", 0)
    return topic


@router.delete("/{topic_id}", status_code=204)
async def remove_topic(topic_id: int) -> None:
    """Delete a topic."""
    deleted = await delete_topic(topic_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Topic not found")
