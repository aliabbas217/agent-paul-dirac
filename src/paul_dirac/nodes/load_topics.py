from __future__ import annotations

from typing import Any

import structlog

from paul_dirac.db.queries import get_active_topics
from paul_dirac.state import AgentState

log = structlog.get_logger()


async def load_topics(state: AgentState) -> dict[str, Any]:
    """Load active topics from the database."""
    topics = await get_active_topics()
    log.info("topics_loaded", count=len(topics))
    if not topics:
        log.warning("no_active_topics")
    return {"topics": topics}
