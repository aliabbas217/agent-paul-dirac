# Copilot Instructions for Paul Dirac

## Code Style
- Python 3.11+ with modern syntax (match statements, `type` aliases, `X | Y` unions)
- Type hints on all function signatures and return types
- Use `async def` for all I/O-bound functions (DB, HTTP, LLM calls)
- Format with `ruff` (line length 120)
- Import sorting: stdlib → third-party → local (enforced by ruff isort)

## Architecture Rules
- All database operations go through `src/paul_dirac/db/queries.py`
- Database access uses raw `asyncpg` — no ORM, no SQLAlchemy
- Configuration loaded via `pydantic-settings` from `.env` — never hardcode secrets
- LangGraph nodes are pure functions: `(state: AgentState) -> dict`
- Each node lives in its own file under `src/paul_dirac/nodes/`
- Structured logging via `structlog` — no `print()` statements

## Database
- PostgreSQL accessed via `asyncpg` connection pool
- Schema defined in `src/paul_dirac/db/schema.sql`
- Use parameterized queries (`$1, $2, ...`) — never string-format SQL

## Dependencies
- Managed by `uv` via `pyproject.toml`
- LangGraph for agent orchestration
- `langchain-google-genai` for Gemini LLM
- `arxiv` package for arXiv API access
- `apscheduler` v3.x for scheduling

## Testing
- `pytest` + `pytest-asyncio` with `asyncio_mode = "auto"`
- Tests in `tests/` directory
