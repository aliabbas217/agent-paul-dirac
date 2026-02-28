from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import structlog

from paul_dirac.db.pool import get_pool

log = structlog.get_logger()

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


async def init_schema() -> None:
    """Execute schema.sql to create tables and indexes."""
    pool = await get_pool()
    sql = SCHEMA_PATH.read_text()
    async with pool.acquire() as conn:
        await conn.execute(sql)
    log.info("schema_initialized")


async def get_active_topics() -> list[dict[str, Any]]:
    """Fetch all active topics."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, name, arxiv_categories, keywords FROM topics WHERE is_active = TRUE"
        )
    return [dict(row) for row in rows]


async def paper_exists(arxiv_id: str) -> bool:
    """Check if a paper with the given arxiv_id already exists."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchval("SELECT 1 FROM papers WHERE arxiv_id = $1", arxiv_id)
    return row is not None


async def get_existing_arxiv_ids(arxiv_ids: list[str]) -> set[str]:
    """Return the subset of arxiv_ids that already exist in the database."""
    if not arxiv_ids:
        return set()
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT arxiv_id FROM papers WHERE arxiv_id = ANY($1::text[])",
            arxiv_ids,
        )
    return {row["arxiv_id"] for row in rows}


async def insert_paper(paper: dict[str, Any]) -> int:
    """Insert a paper and return its id. Skips on conflict."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO papers (
                arxiv_id, title, authors, abstract, primary_category, categories,
                published_date, updated_date, pdf_url, abs_url,
                doi, journal_ref, comment, relevance_summary, relevance_score
            ) VALUES ($1, $2, $3::jsonb, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
            ON CONFLICT (arxiv_id) DO NOTHING
            RETURNING id
            """,
            paper["arxiv_id"],
            paper["title"],
            json.dumps(paper["authors"]),
            paper["abstract"],
            paper["primary_category"],
            paper["categories"],
            paper["published_date"],
            paper["updated_date"],
            paper["pdf_url"],
            paper["abs_url"],
            paper.get("doi"),
            paper.get("journal_ref"),
            paper.get("comment"),
            paper.get("relevance_summary", ""),
            paper.get("relevance_score", 0.0),
        )
    if row is None:
        log.debug("paper_already_exists", arxiv_id=paper["arxiv_id"])
        return -1
    return row["id"]


async def link_paper_topic(paper_id: int, topic_id: int) -> None:
    """Create a paper↔topic association."""
    if paper_id < 0:
        return
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO paper_topics (paper_id, topic_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            paper_id,
            topic_id,
        )


# ── Topic management ──────────────────────────────────────────────


async def get_all_topics() -> list[dict[str, Any]]:
    """Fetch all topics with paper counts."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT t.id, t.name, t.arxiv_categories, t.keywords, t.is_active, t.created_at,
                   COUNT(pt.paper_id) AS paper_count
            FROM topics t
            LEFT JOIN paper_topics pt ON pt.topic_id = t.id
            GROUP BY t.id
            ORDER BY t.created_at DESC
            """
        )
    return [dict(row) for row in rows]


async def get_topic_by_id(topic_id: int) -> dict[str, Any] | None:
    """Fetch a single topic by id."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM topics WHERE id = $1", topic_id)
    return dict(row) if row else None


async def create_topic(name: str, arxiv_categories: list[str], keywords: list[str]) -> dict[str, Any]:
    """Insert a new topic and return it."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO topics (name, arxiv_categories, keywords)
            VALUES ($1, $2, $3)
            RETURNING *
            """,
            name,
            arxiv_categories,
            keywords,
        )
    return dict(row)


async def update_topic(topic_id: int, **fields: Any) -> dict[str, Any] | None:
    """Update a topic's fields dynamically. Only updates provided fields."""
    if not fields:
        return await get_topic_by_id(topic_id)

    allowed = {"name", "arxiv_categories", "keywords", "is_active"}
    filtered = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if not filtered:
        return await get_topic_by_id(topic_id)

    set_clauses = [f"{k} = ${i + 2}" for i, k in enumerate(filtered)]
    values = list(filtered.values())

    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"UPDATE topics SET {', '.join(set_clauses)} WHERE id = $1 RETURNING *",  # noqa: S608
            topic_id,
            *values,
        )
    return dict(row) if row else None


async def delete_topic(topic_id: int) -> bool:
    """Delete a topic. Returns True if deleted."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute("DELETE FROM topics WHERE id = $1", topic_id)
    return result == "DELETE 1"


# ── Paper management ──────────────────────────────────────────────


async def get_papers(
    *,
    topic_id: int | None = None,
    is_read: bool | None = None,
    category: str | None = None,
    min_score: float | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch papers with filters. Returns (papers, total_count)."""
    conditions: list[str] = []
    params: list[Any] = []
    idx = 1

    if topic_id is not None:
        conditions.append(f"p.id IN (SELECT paper_id FROM paper_topics WHERE topic_id = ${idx})")
        params.append(topic_id)
        idx += 1

    if is_read is not None:
        conditions.append(f"p.is_read = ${idx}")
        params.append(is_read)
        idx += 1

    if category is not None:
        conditions.append(f"p.primary_category = ${idx}")
        params.append(category)
        idx += 1

    if min_score is not None:
        conditions.append(f"p.relevance_score >= ${idx}")
        params.append(min_score)
        idx += 1

    if search is not None:
        conditions.append(f"(p.title ILIKE ${idx} OR p.abstract ILIKE ${idx})")
        params.append(f"%{search}%")
        idx += 1

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    pool = await get_pool()
    async with pool.acquire() as conn:
        count = await conn.fetchval(f"SELECT COUNT(*) FROM papers p {where}", *params)  # noqa: S608

        rows = await conn.fetch(
            f"""
            SELECT p.*, array_agg(DISTINCT pt.topic_id) FILTER (WHERE pt.topic_id IS NOT NULL) AS topic_ids
            FROM papers p
            LEFT JOIN paper_topics pt ON pt.paper_id = p.id
            {where}
            GROUP BY p.id
            ORDER BY p.relevance_score DESC, p.published_date DESC
            LIMIT ${idx} OFFSET ${idx + 1}
            """,  # noqa: S608
            *params,
            limit,
            offset,
        )

    return [dict(row) for row in rows], count


async def get_paper_by_id(paper_id: int) -> dict[str, Any] | None:
    """Fetch a single paper with its topic ids."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT p.*, array_agg(DISTINCT pt.topic_id) FILTER (WHERE pt.topic_id IS NOT NULL) AS topic_ids
            FROM papers p
            LEFT JOIN paper_topics pt ON pt.paper_id = p.id
            WHERE p.id = $1
            GROUP BY p.id
            """,
            paper_id,
        )
    return dict(row) if row else None


async def mark_paper_read(paper_id: int, is_read: bool) -> dict[str, Any] | None:
    """Toggle read status of a paper."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE papers
            SET is_read = $2, read_at = CASE WHEN $2 THEN NOW() ELSE NULL END
            WHERE id = $1
            RETURNING *
            """,
            paper_id,
            is_read,
        )
    return dict(row) if row else None


async def update_paper_notes(paper_id: int, notes: str) -> dict[str, Any] | None:
    """Update notes on a paper."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE papers SET notes = $2 WHERE id = $1 RETURNING *",
            paper_id,
            notes,
        )
    return dict(row) if row else None


async def get_paper_stats() -> dict[str, Any]:
    """Get aggregate statistics about papers."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT
                COUNT(*) AS total_papers,
                COUNT(*) FILTER (WHERE NOT is_read) AS unread_papers,
                COUNT(*) FILTER (WHERE is_read) AS read_papers,
                ROUND(AVG(relevance_score)::numeric, 3) AS avg_relevance,
                MIN(published_date) AS earliest_paper,
                MAX(published_date) AS latest_paper
            FROM papers
            """
        )
        by_topic = await conn.fetch(
            """
            SELECT t.id, t.name, COUNT(pt.paper_id) AS paper_count,
                   COUNT(pt.paper_id) FILTER (WHERE NOT p.is_read) AS unread_count
            FROM topics t
            LEFT JOIN paper_topics pt ON pt.topic_id = t.id
            LEFT JOIN papers p ON p.id = pt.paper_id
            GROUP BY t.id
            ORDER BY paper_count DESC
            """
        )
        by_category = await conn.fetch(
            """
            SELECT primary_category, COUNT(*) AS count
            FROM papers
            GROUP BY primary_category
            ORDER BY count DESC
            LIMIT 20
            """
        )

    return {
        **dict(row),
        "by_topic": [dict(r) for r in by_topic],
        "by_category": [dict(r) for r in by_category],
    }
