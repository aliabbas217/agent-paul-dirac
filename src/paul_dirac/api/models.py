from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# ── Topics ────────────────────────────────────────────────


class TopicCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, examples=["AI Safety"])
    arxiv_categories: list[str] = Field(default_factory=list, examples=[["cs.AI", "cs.LG"]])
    keywords: list[str] = Field(default_factory=list, examples=[["alignment", "RLHF"]])


class TopicUpdate(BaseModel):
    name: str | None = None
    arxiv_categories: list[str] | None = None
    keywords: list[str] | None = None
    is_active: bool | None = None


class TopicOut(BaseModel):
    id: int
    name: str
    arxiv_categories: list[str]
    keywords: list[str]
    is_active: bool
    created_at: datetime
    paper_count: int = 0


# ── Papers ────────────────────────────────────────────────


class PaperOut(BaseModel):
    id: int
    arxiv_id: str
    title: str
    authors: list[dict]
    abstract: str
    primary_category: str
    categories: list[str]
    published_date: datetime | None
    updated_date: datetime | None
    pdf_url: str
    abs_url: str
    doi: str | None = None
    journal_ref: str | None = None
    comment: str | None = None
    relevance_summary: str
    relevance_score: float
    is_read: bool
    read_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    topic_ids: list[int] = []


class PaperList(BaseModel):
    papers: list[PaperOut]
    total: int
    limit: int
    offset: int


class ReadStatusUpdate(BaseModel):
    is_read: bool


class NotesUpdate(BaseModel):
    notes: str = Field(..., max_length=5000)


# ── Stats ─────────────────────────────────────────────────


class TopicStat(BaseModel):
    id: int
    name: str
    paper_count: int
    unread_count: int


class CategoryStat(BaseModel):
    primary_category: str
    count: int


class PaperStats(BaseModel):
    total_papers: int
    unread_papers: int
    read_papers: int
    avg_relevance: float | None
    earliest_paper: datetime | None
    latest_paper: datetime | None
    by_topic: list[TopicStat]
    by_category: list[CategoryStat]


# ── Agent ─────────────────────────────────────────────────


class AgentRunResponse(BaseModel):
    status: str
    message: str


class AgentStatus(BaseModel):
    scheduler_running: bool
    cron_schedule: str
    next_run: datetime | None
    last_run: datetime | None
