from __future__ import annotations

import asyncio
from datetime import UTC
from typing import Any

import structlog
from fastapi import APIRouter

from paul_dirac.api.models import AgentRunResponse, AgentStatus

log = structlog.get_logger()

router = APIRouter(prefix="/agent", tags=["agent"])

# Shared state — set by app lifespan
_scheduler: Any = None
_last_run: Any = None
_running = False


def set_scheduler(scheduler: Any) -> None:
    """Called by app lifespan to register the scheduler reference."""
    global _scheduler
    _scheduler = scheduler


def set_last_run(dt: Any) -> None:
    global _last_run
    _last_run = dt


@router.post("/run", response_model=AgentRunResponse)
async def trigger_run() -> dict:
    """Trigger an agent cycle manually (non-blocking)."""
    global _running
    if _running:
        return {"status": "already_running", "message": "An agent cycle is already in progress."}

    async def _run() -> None:
        global _running
        _running = True
        try:
            from paul_dirac.graph import build_graph

            graph = build_graph()
            result = await graph.ainvoke({
                "topics": [],
                "raw_papers": [],
                "new_papers": [],
                "evaluated_papers": [],
                "stored_count": 0,
            })
            log.info("manual_agent_cycle_complete", stored=result.get("stored_count", 0))
            from datetime import datetime

            set_last_run(datetime.now(UTC))
        finally:
            _running = False

    asyncio.create_task(_run())
    return {"status": "started", "message": "Agent cycle triggered. Check /api/agent/status for progress."}


@router.get("/status", response_model=AgentStatus)
async def agent_status() -> dict:
    """Get scheduler and agent status."""
    from paul_dirac.config import settings

    next_run = None
    scheduler_running = False
    if _scheduler is not None:
        scheduler_running = _scheduler.running
        jobs = _scheduler.get_jobs()
        if jobs:
            next_run = jobs[0].next_run_time

    return {
        "scheduler_running": scheduler_running,
        "cron_schedule": settings.cron_schedule,
        "next_run": next_run,
        "last_run": _last_run,
    }
