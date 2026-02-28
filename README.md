# Paul Dirac

> Scheduled arXiv paper discovery agent powered by LangGraph and Google Gemini.

Paul Dirac automatically discovers relevant academic papers from [arXiv](https://arxiv.org). It runs on a configurable cron schedule, queries arXiv for recent papers matching your topics, uses Google Gemini to evaluate each paper's relevance, and stores everything in PostgreSQL. A built-in REST API lets you manage topics, browse discovered papers, and mark them as read.

## Features

- **Scheduled discovery** — Cron-based scheduling via APScheduler (default: daily at 8 AM)
- **Topic-based search** — Configure arXiv categories (`cs.AI`, `quant-ph`, ...) and free-text keywords per topic
- **LLM relevance scoring** — Gemini evaluates each paper against your topic and assigns a 0–1 score
- **Deduplication** — Batch-checks arXiv IDs before fetching; never re-processes a paper
- **Full metadata storage** — Title, authors, abstract, categories, PDF/DOI links, and more in PostgreSQL
- **REST API** — Manage topics and papers, filter/search, mark papers read, trigger runs manually
- **Progress visibility** — `tqdm` progress bars for search, evaluation, and storage phases

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Setup](#setup)
3. [Configuration](#configuration)
4. [Running](#running)
5. [REST API](#rest-api)
6. [Managing Topics](#managing-topics)
7. [Architecture](#architecture)
8. [Project Structure](#project-structure)
9. [Development](#development)

---

## Prerequisites

- Python 3.11+
- PostgreSQL 14+ (local or Docker)
- Google Gemini API key — [get one here](https://aistudio.google.com/app/apikey)
- [uv](https://docs.astral.sh/uv/) package manager

---

## Setup

### 1. Start PostgreSQL

```bash
docker run -d \
  --name postgres-db \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=paul_dirac \
  -p 5432:5432 \
  postgres:16
```

### 2. Install dependencies

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install all project dependencies
uv sync
```

### 3. Configure environment

```bash
cp .env.example .env
# Open .env and set DATABASE_URL and GEMINI_API_KEY at minimum
```

### 4. Seed initial topics

The schema is initialized automatically on first run. Add topics via the API (see [Managing Topics](#managing-topics)) or directly in SQL:

```sql
INSERT INTO topics (name, arxiv_categories, keywords)
VALUES
  ('AI Safety & Alignment', ARRAY['cs.AI', 'cs.LG', 'cs.CL'],
   ARRAY['alignment', 'safety', 'RLHF', 'reward model']),
  ('Quantum Computing', ARRAY['quant-ph', 'cs.ET'],
   ARRAY['quantum error correction', 'topological quantum']);
```

### 5. Run

```bash
# Run one discovery cycle and exit
uv run python main.py --once

# Run with the cron scheduler (blocks until interrupted)
uv run python main.py

# Start the REST API server (also runs the scheduler in the background)
uv run python main.py --serve
```

---

## Configuration

All settings are read from environment variables (or `.env`). See `.env.example` for a template.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/paul_dirac` | asyncpg connection string |
| `GEMINI_API_KEY` | *(required)* | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model name |
| `SEARCH_WINDOW_DAYS` | `3` | How many days back to search arXiv |
| `MAX_RESULTS_PER_TOPIC` | `50` | Maximum papers fetched per topic per run |
| `RELEVANCE_THRESHOLD` | `0.6` | Minimum score (0–1) to store a paper |
| `CRON_SCHEDULE` | `0 8 * * *` | Cron expression: daily at 8 AM |
| `LOG_LEVEL` | `INFO` | Structured log level (`DEBUG`, `INFO`, `WARNING`) |

---

## Running

Paul Dirac has three run modes:

### Single cycle (`--once`)

Initializes the database, runs one full discovery cycle, then exits. Useful for testing or running from an external scheduler (e.g. `cron`, Kubernetes CronJob).

```bash
uv run python main.py --once
```

### Scheduler mode (default)

Runs an immediate cycle on startup, then schedules subsequent runs via the cron expression in `CRON_SCHEDULE`. Blocks until `SIGINT`/`SIGTERM`.

```bash
uv run python main.py
```

### API server mode (`--serve`)

Starts a FastAPI + uvicorn server on `0.0.0.0:8000` **and** runs the scheduler in the same process. This is the recommended production mode.

```bash
uv run python main.py --serve
```

Interactive API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## REST API

The API is available when running with `--serve`. All endpoints are under `/api`.

### Health

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Returns `{"status": "ok"}` |

### Topics

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/topics` | List all topics with paper counts |
| `GET` | `/api/topics/{id}` | Get a single topic |
| `POST` | `/api/topics` | Create a new topic |
| `PATCH` | `/api/topics/{id}` | Update name, categories, keywords, or `is_active` |
| `DELETE` | `/api/topics/{id}` | Delete a topic (and unlinks papers) |

### Papers

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/papers` | List papers with filtering and pagination |
| `GET` | `/api/papers/stats` | Aggregate stats (counts, scores, by topic/category) |
| `GET` | `/api/papers/{id}` | Get a single paper |
| `PATCH` | `/api/papers/{id}/read` | Mark a paper as read or unread |
| `PATCH` | `/api/papers/{id}/notes` | Add or update notes on a paper |

#### Query parameters for `GET /api/papers`

| Parameter | Type | Description |
|---|---|---|
| `topic_id` | int | Filter by topic ID |
| `is_read` | bool | Filter by read status (`true` / `false`) |
| `category` | string | Filter by primary arXiv category (e.g. `cs.LG`) |
| `min_score` | float (0–1) | Minimum relevance score |
| `search` | string | Full-text search across title and abstract |
| `limit` | int (1–200) | Results per page, default `50` |
| `offset` | int | Pagination offset, default `0` |

### Agent

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/agent/run` | Trigger a discovery cycle manually (non-blocking) |
| `GET` | `/api/agent/status` | Scheduler status, cron schedule, next/last run times |

#### Example requests

```bash
# List unread papers scoring above 0.7
curl "http://localhost:8000/api/papers?is_read=false&min_score=0.7"

# Search for papers about transformers
curl "http://localhost:8000/api/papers?search=transformer&limit=20"

# Mark paper 42 as read
curl -X PATCH http://localhost:8000/api/papers/42/read \
  -H "Content-Type: application/json" \
  -d '{"is_read": true}'

# Add a note to paper 42
curl -X PATCH http://localhost:8000/api/papers/42/notes \
  -H "Content-Type: application/json" \
  -d '{"notes": "Good baseline for my experiment."}'

# Trigger a manual run
curl -X POST http://localhost:8000/api/agent/run
```

---

## Managing Topics

Topics can be managed via the API or SQL.

### Via API

```bash
# Create a topic
curl -X POST http://localhost:8000/api/topics \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Diffusion Models",
    "arxiv_categories": ["cs.LG", "cs.CV"],
    "keywords": ["diffusion", "score matching", "DDPM"]
  }'

# Deactivate a topic (stops discovery, keeps existing papers)
curl -X PATCH http://localhost:8000/api/topics/3 \
  -H "Content-Type: application/json" \
  -d '{"is_active": false}'

# Delete a topic
curl -X DELETE http://localhost:8000/api/topics/3
```

### Via SQL

```sql
-- Add a topic
INSERT INTO topics (name, arxiv_categories, keywords)
VALUES ('Diffusion Models', ARRAY['cs.LG', 'cs.CV'], ARRAY['diffusion', 'DDPM']);

-- Deactivate a topic
UPDATE topics SET is_active = FALSE WHERE name = 'Diffusion Models';
```

---

## Architecture

### LangGraph pipeline

```
START
  │
  ▼
load_topics        ← reads active topics from PostgreSQL
  │
  ▼
search_arxiv       ← queries arXiv API per topic (categories + keywords + date window)
  │
  ▼
deduplicate        ← batch-checks arXiv IDs already in the database
  │
  ├─(no new papers)─► END
  │
  ▼
evaluate_relevance ← sends title + abstract to Gemini; scores 0–1
  │
  ▼
store_papers       ← inserts papers and links them to topics
  │
  ▼
 END
```

### Node descriptions

| Node | File | Description |
|---|---|---|
| `load_topics` | `nodes/load_topics.py` | Fetches all active topics from the `topics` table |
| `search_arxiv` | `nodes/search.py` | Builds arXiv queries from categories + keywords; filters by date |
| `deduplicate` | `nodes/deduplicate.py` | Batch-queries `papers` table; removes already-seen arXiv IDs |
| `evaluate_relevance` | `nodes/evaluate.py` | Calls Gemini in batches of 10; parses JSON relevance score |
| `store_papers` | `nodes/store.py` | Inserts into `papers` and creates `paper_topics` join rows |

### Database schema

Three tables:

- **`topics`** — name, `arxiv_categories[]`, `keywords[]`, `is_active`
- **`papers`** — full arXiv metadata + `relevance_score`, `relevance_summary`, `is_read`, `read_at`, `notes`
- **`paper_topics`** — many-to-many join between papers and topics

---

## Project Structure

```
paul_dirac/
├── main.py                        # Entry point — --once / scheduler / --serve
├── pyproject.toml
├── .env.example
└── src/paul_dirac/
    ├── config.py                  # pydantic-settings — all env vars
    ├── state.py                   # LangGraph TypedDicts (PaperData, AgentState)
    ├── graph.py                   # StateGraph assembly
    ├── nodes/
    │   ├── load_topics.py
    │   ├── search.py
    │   ├── deduplicate.py
    │   ├── evaluate.py
    │   └── store.py
    ├── db/
    │   ├── schema.sql             # Table definitions + migrations
    │   ├── pool.py                # asyncpg connection pool
    │   └── queries.py             # All database operations
    └── api/
        ├── app.py                 # FastAPI factory + lifespan
        ├── models.py              # Pydantic request/response models
        └── routers/
            ├── topics.py          # /api/topics
            ├── papers.py          # /api/papers
            └── agent.py           # /api/agent
```

---

## Development

```bash
# Run all tests
uv run pytest -v

# Lint (ruff)
uv run ruff check src/ tests/

# Auto-fix lint issues
uv run ruff check --fix src/ tests/

# Format
uv run ruff format src/ tests/
```

Tests live in `tests/`. The project uses `pytest-asyncio` with `asyncio_mode = "auto"`.

---

## License

MIT
