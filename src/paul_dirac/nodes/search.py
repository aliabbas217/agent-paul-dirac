from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import arxiv
import structlog
from tqdm import tqdm

from paul_dirac.config import settings
from paul_dirac.state import AgentState, PaperData

log = structlog.get_logger()


def _build_query(topic: dict[str, Any], start_date: datetime) -> str:
    """Build an arXiv API query string from a topic's categories and keywords."""
    parts: list[str] = []

    # Category filter: cat:cs.AI OR cat:cs.LG
    cats = topic.get("arxiv_categories", [])
    if cats:
        cat_query = " OR ".join(f"cat:{c}" for c in cats)
        parts.append(f"({cat_query})")

    # Keyword filter: ti:alignment OR abs:alignment OR ...
    keywords = topic.get("keywords", [])
    if keywords:
        kw_parts = []
        for kw in keywords:
            kw_parts.append(f'ti:"{kw}" OR abs:"{kw}"')
        kw_query = " OR ".join(kw_parts)
        parts.append(f"({kw_query})")

    if not parts:
        return ""

    # If we have both categories and keywords, combine with AND
    if len(parts) > 1:
        return " AND ".join(parts)
    return parts[0]


def _parse_result(result: arxiv.Result, topic_ids: list[int]) -> PaperData:
    """Convert an arxiv.Result into our internal PaperData."""
    return PaperData(
        arxiv_id=result.get_short_id(),
        title=result.title.strip(),
        authors=[{"name": a.name} for a in result.authors],
        abstract=result.summary.strip(),
        primary_category=result.primary_category,
        categories=list(result.categories),
        published_date=result.published.isoformat() if result.published else None,
        updated_date=result.updated.isoformat() if result.updated else None,
        pdf_url=result.pdf_url or "",
        abs_url=result.entry_id or "",
        doi=result.doi,
        journal_ref=result.journal_ref,
        comment=result.comment,
        topic_ids=topic_ids,
    )


async def search_arxiv(state: AgentState) -> dict[str, Any]:
    """Search arXiv for recent papers matching each active topic."""
    topics = state.get("topics", [])
    if not topics:
        log.warning("search_skipped_no_topics")
        return {"raw_papers": []}

    start_date = datetime.now(timezone.utc) - timedelta(days=settings.search_window_days)
    seen_ids: set[str] = set()
    all_papers: list[PaperData] = []

    client = arxiv.Client(page_size=100, delay_seconds=3.0, num_retries=3)

    topic_bar = tqdm(topics, desc="Searching topics", unit="topic", leave=True)
    for topic in topic_bar:
        topic_bar.set_postfix_str(topic["name"][:30])
        query = _build_query(topic, start_date)
        if not query:
            log.warning("empty_query_for_topic", topic_name=topic["name"])
            continue

        log.info("searching_arxiv", topic=topic["name"], query=query)

        search = arxiv.Search(
            query=query,
            max_results=settings.max_results_per_topic,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )

        count = 0
        result_bar = tqdm(
            client.results(search),
            total=settings.max_results_per_topic,
            desc=f"  {topic['name'][:25]}",
            unit="paper",
            leave=False,
        )
        for result in result_bar:
            # Filter by date — arXiv API date filtering is unreliable, so we double-check
            if result.published and result.published.replace(tzinfo=timezone.utc) < start_date:
                result_bar.set_postfix_str("skipped (too old)")
                continue

            short_id = result.get_short_id()
            if short_id in seen_ids:
                # Already found via another topic — merge topic_ids
                for p in all_papers:
                    if p["arxiv_id"] == short_id:
                        if topic["id"] not in p["topic_ids"]:
                            p["topic_ids"].append(topic["id"])
                        break
                continue

            seen_ids.add(short_id)
            all_papers.append(_parse_result(result, [topic["id"]]))
            count += 1
            result_bar.set_postfix(new=count)

        tqdm.write(f"  ✓ {topic['name']}: {count} new papers found")
        log.info("topic_search_complete", topic=topic["name"], papers_found=count)

    log.info("arxiv_search_complete", total_papers=len(all_papers))
    return {"raw_papers": all_papers}
