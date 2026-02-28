from __future__ import annotations

import argparse
import asyncio
import signal
import sys

import structlog
import uvicorn
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from paul_dirac.config import settings
from paul_dirac.db.pool import close_pool, get_pool
from paul_dirac.db.queries import init_schema
from paul_dirac.graph import build_graph

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(structlog, settings.log_level.upper(), structlog.INFO)
        if hasattr(structlog, settings.log_level.upper())
        else 20
    ),
)

log = structlog.get_logger()


async def run_agent_cycle() -> None:
    """Execute one full agent cycle."""
    log.info("agent_cycle_start")
    graph = build_graph()
    result = await graph.ainvoke({
        "topics": [],
        "raw_papers": [],
        "new_papers": [],
        "evaluated_papers": [],
        "stored_count": 0,
    })
    log.info("agent_cycle_complete", stored=result.get("stored_count", 0))


async def main(once: bool = False) -> None:
    """Initialize database, optionally run once or start the scheduler."""
    log.info("paul_dirac_starting")

    # Initialize DB pool and schema
    await get_pool()
    await init_schema()
    log.info("database_ready")

    if once:
        await run_agent_cycle()
        await close_pool()
        return

    # Set up scheduler
    scheduler = AsyncIOScheduler()
    trigger = CronTrigger(**settings.cron_parts)
    scheduler.add_job(run_agent_cycle, trigger, id="arxiv_discovery", replace_existing=True)

    log.info("scheduler_starting", cron=settings.cron_schedule)
    scheduler.start()

    # Run one cycle immediately on startup
    await run_agent_cycle()

    # Keep running until interrupted
    stop_event = asyncio.Event()

    def _signal_handler() -> None:
        log.info("shutdown_signal_received")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _signal_handler)

    await stop_event.wait()

    scheduler.shutdown(wait=False)
    await close_pool()
    log.info("paul_dirac_stopped")


def serve(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Start FastAPI server with embedded scheduler."""
    from paul_dirac.api.app import create_app
    from paul_dirac.api.routers.agent import set_scheduler

    app = create_app()

    # Attach scheduler to the FastAPI lifespan
    original_lifespan = app.router.lifespan_context

    from collections.abc import AsyncIterator
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def lifespan_with_scheduler(app_instance: object) -> AsyncIterator[None]:
        async with original_lifespan(app_instance):
            scheduler = AsyncIOScheduler()
            trigger = CronTrigger(**settings.cron_parts)
            scheduler.add_job(run_agent_cycle, trigger, id="arxiv_discovery", replace_existing=True)
            scheduler.start()
            set_scheduler(scheduler)
            log.info("scheduler_started_with_api", cron=settings.cron_schedule)
            yield
            scheduler.shutdown(wait=False)

    app.router.lifespan_context = lifespan_with_scheduler

    log.info("paul_dirac_api_starting", host=host, port=port)
    uvicorn.run(app, host=host, port=port, log_level=settings.log_level.lower())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Paul Dirac — arXiv paper discovery agent")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit (no scheduler)")
    parser.add_argument("--serve", action="store_true", help="Start API server with scheduler")
    parser.add_argument("--host", default="0.0.0.0", help="API host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="API port (default: 8000)")
    args = parser.parse_args()

    try:
        if args.serve:
            serve(host=args.host, port=args.port)
        else:
            asyncio.run(main(once=args.once))
    except KeyboardInterrupt:
        sys.exit(0)
