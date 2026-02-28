from __future__ import annotations

import structlog
from langgraph.graph import END, START, StateGraph

from paul_dirac.nodes.deduplicate import deduplicate
from paul_dirac.nodes.evaluate import evaluate_relevance
from paul_dirac.nodes.load_topics import load_topics
from paul_dirac.nodes.search import search_arxiv
from paul_dirac.nodes.store import store_papers
from paul_dirac.state import AgentState

log = structlog.get_logger()


def _has_new_papers(state: AgentState) -> str:
    """Route after deduplication: evaluate if there are new papers, otherwise end."""
    if state.get("new_papers"):
        return "evaluate_relevance"
    log.info("no_new_papers_skipping_evaluation")
    return END


def build_graph() -> StateGraph:
    """Construct and compile the arXiv discovery agent graph."""
    graph = StateGraph(AgentState)

    graph.add_node("load_topics", load_topics)
    graph.add_node("search_arxiv", search_arxiv)
    graph.add_node("deduplicate", deduplicate)
    graph.add_node("evaluate_relevance", evaluate_relevance)
    graph.add_node("store_papers", store_papers)

    graph.add_edge(START, "load_topics")
    graph.add_edge("load_topics", "search_arxiv")
    graph.add_edge("search_arxiv", "deduplicate")
    graph.add_conditional_edges("deduplicate", _has_new_papers)
    graph.add_edge("evaluate_relevance", "store_papers")
    graph.add_edge("store_papers", END)

    return graph.compile()
