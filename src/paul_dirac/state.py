from __future__ import annotations

from typing import Any, TypedDict


class PaperData(TypedDict):
    """Raw paper metadata from arXiv, before evaluation."""
    arxiv_id: str
    title: str
    authors: list[dict[str, str]]
    abstract: str
    primary_category: str
    categories: list[str]
    published_date: str | None
    updated_date: str | None
    pdf_url: str
    abs_url: str
    doi: str | None
    journal_ref: str | None
    comment: str | None
    topic_ids: list[int]


class EvaluatedPaper(TypedDict):
    """Paper after LLM relevance evaluation."""
    arxiv_id: str
    title: str
    authors: list[dict[str, str]]
    abstract: str
    primary_category: str
    categories: list[str]
    published_date: str | None
    updated_date: str | None
    pdf_url: str
    abs_url: str
    doi: str | None
    journal_ref: str | None
    comment: str | None
    topic_ids: list[int]
    relevance_score: float
    relevance_summary: str


class AgentState(TypedDict):
    """LangGraph state flowing through the graph."""
    topics: list[dict[str, Any]]
    raw_papers: list[PaperData]
    new_papers: list[PaperData]
    evaluated_papers: list[EvaluatedPaper]
    stored_count: int
