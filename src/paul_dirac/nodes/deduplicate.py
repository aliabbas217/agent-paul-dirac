from __future__ import annotations

from typing import Any

import structlog

from paul_dirac.db.queries import get_existing_arxiv_ids
from paul_dirac.state import AgentState

log = structlog.get_logger()


async def deduplicate(state: AgentState) -> dict[str, Any]:
    """Filter out papers that already exist in the database."""
    raw_papers = state.get("raw_papers", [])
    if not raw_papers:
        log.info("dedup_skipped_no_papers")
        return {"new_papers": []}

    arxiv_ids = [p["arxiv_id"] for p in raw_papers]
    existing = await get_existing_arxiv_ids(arxiv_ids)

    new_papers = [p for p in raw_papers if p["arxiv_id"] not in existing]

    log.info(
        "deduplication_complete",
        total=len(raw_papers),
        existing=len(existing),
        new=len(new_papers),
    )
    return {"new_papers": new_papers}
