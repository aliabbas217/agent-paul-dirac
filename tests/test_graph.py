from __future__ import annotations

from paul_dirac.state import AgentState, EvaluatedPaper, PaperData


def test_agent_state_creation() -> None:
    """Verify AgentState can be constructed with default-like values."""
    state: AgentState = {
        "topics": [],
        "raw_papers": [],
        "new_papers": [],
        "evaluated_papers": [],
        "stored_count": 0,
    }
    assert state["stored_count"] == 0
    assert isinstance(state["topics"], list)


def test_paper_data_construction() -> None:
    """Verify PaperData TypedDict can be built."""
    paper: PaperData = {
        "arxiv_id": "2403.12345v1",
        "title": "Test Paper",
        "authors": [{"name": "Alice"}],
        "abstract": "An abstract.",
        "primary_category": "cs.AI",
        "categories": ["cs.AI", "cs.LG"],
        "published_date": "2026-03-10T00:00:00+00:00",
        "updated_date": None,
        "pdf_url": "https://arxiv.org/pdf/2403.12345v1",
        "abs_url": "https://arxiv.org/abs/2403.12345v1",
        "doi": None,
        "journal_ref": None,
        "comment": None,
        "topic_ids": [1],
    }
    assert paper["arxiv_id"] == "2403.12345v1"


def test_evaluated_paper_construction() -> None:
    """Verify EvaluatedPaper TypedDict can be built."""
    paper: EvaluatedPaper = {
        "arxiv_id": "2403.12345v1",
        "title": "Test Paper",
        "authors": [{"name": "Alice"}],
        "abstract": "An abstract.",
        "primary_category": "cs.AI",
        "categories": ["cs.AI", "cs.LG"],
        "published_date": "2026-03-10T00:00:00+00:00",
        "updated_date": None,
        "pdf_url": "https://arxiv.org/pdf/2403.12345v1",
        "abs_url": "https://arxiv.org/abs/2403.12345v1",
        "doi": None,
        "journal_ref": None,
        "comment": None,
        "topic_ids": [1],
        "relevance_score": 0.85,
        "relevance_summary": "Highly relevant to AI safety research.",
    }
    assert paper["relevance_score"] == 0.85


def test_graph_builds() -> None:
    """Verify the graph compiles without errors."""
    from paul_dirac.graph import build_graph

    graph = build_graph()
    assert graph is not None
