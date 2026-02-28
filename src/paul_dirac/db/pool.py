from __future__ import annotations

import json

import asyncpg
import structlog

from paul_dirac.config import settings

log = structlog.get_logger()

_pool: asyncpg.Pool | None = None


async def _init_connection(conn: asyncpg.Connection) -> None:
    """Register JSONB codec so asyncpg returns dicts/lists instead of strings."""
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")


async def get_pool() -> asyncpg.Pool:
    """Return the shared connection pool, creating it on first call."""
    global _pool
    if _pool is None:
        log.info("creating_db_pool", dsn=settings.database_url.split("@")[-1])
        _pool = await asyncpg.create_pool(dsn=settings.database_url, min_size=2, max_size=10, init=_init_connection)
    return _pool


async def close_pool() -> None:
    """Gracefully close the connection pool."""
    global _pool
    if _pool is not None:
        log.info("closing_db_pool")
        await _pool.close()
        _pool = None
