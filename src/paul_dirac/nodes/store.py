from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import structlog
from tqdm import tqdm

from paul_dirac.db.queries import insert_paper, link_paper_topic
from paul_dirac.state import AgentState

log = structlog.get_logger()


def _parse_iso_datetime(value: str | None) -> datetime | None:
    """Parse an ISO datetime string into a timezone-aware datetime."""
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


async def store_papers(state: AgentState) -> dict[str, Any]:
    """Insert evaluated papers into PostgreSQL and link them to topics."""
    papers = state.get("evaluated_papers", [])
    if not papers:
        log.info("store_skipped_no_papers")
        return {"stored_count": 0}

    stored = 0
    store_bar = tqdm(papers, desc="Storing papers", unit="paper", leave=True)
    for paper in store_bar:
        store_bar.set_postfix_str(paper["arxiv_id"])
        db_paper = {
            "arxiv_id": paper["arxiv_id"],
            "title": paper["title"],
            "authors": paper["authors"],
            "abstract": paper["abstract"],
            "primary_category": paper["primary_category"],
            "categories": paper["categories"],
            "published_date": _parse_iso_datetime(paper["published_date"]),
            "updated_date": _parse_iso_datetime(paper["updated_date"]),
            "pdf_url": paper["pdf_url"],
            "abs_url": paper["abs_url"],
            "doi": paper.get("doi"),
            "journal_ref": paper.get("journal_ref"),
            "comment": paper.get("comment"),
            "relevance_summary": paper.get("relevance_summary", ""),
            "relevance_score": paper.get("relevance_score", 0.0),
        }

        paper_id = await insert_paper(db_paper)
        if paper_id > 0:
            for topic_id in paper.get("topic_ids", []):
                await link_paper_topic(paper_id, topic_id)
            stored += 1
            store_bar.set_postfix(stored=stored)
            log.debug("paper_stored", arxiv_id=paper["arxiv_id"], paper_id=paper_id)

    log.info("storage_complete", stored=stored, total=len(papers))
    return {"stored_count": stored}
