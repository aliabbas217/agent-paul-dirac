from __future__ import annotations

import json
from typing import Any

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from tqdm import tqdm

from paul_dirac.config import settings
from paul_dirac.state import AgentState, EvaluatedPaper

log = structlog.get_logger()

SYSTEM_PROMPT = """You are an academic paper relevance evaluator. \
Given a list of papers (title + abstract) and the user's research topics, evaluate each paper's relevance.

For each paper, return a JSON object with:
- "arxiv_id": the paper's arXiv ID (exactly as provided)
- "relevance_score": a float from 0.0 to 1.0 (1.0 = highly relevant)
- "relevance_summary": a 1-2 sentence explanation of why this paper is or isn't relevant

Return a JSON array of these objects. Only return valid JSON, no markdown formatting."""

BATCH_SIZE = 10


def _build_evaluation_prompt(papers: list[dict[str, Any]], topics: list[dict[str, Any]]) -> str:
    """Build the user prompt for the LLM with papers and topics."""
    topic_desc = "\n".join(
        f"- {t['name']} (categories: {', '.join(t.get('arxiv_categories', []))}, "
        f"keywords: {', '.join(t.get('keywords', []))})"
        for t in topics
    )

    paper_desc = "\n\n".join(
        f"[{p['arxiv_id']}] {p['title']}\nAbstract: {p['abstract'][:1000]}"
        for p in papers
    )

    return f"""## Research Topics of Interest
{topic_desc}

## Papers to Evaluate
{paper_desc}

Evaluate each paper's relevance to the research topics above. Return a JSON array."""


async def evaluate_relevance(state: AgentState) -> dict[str, Any]:
    """Use Gemini to score paper relevance and generate summaries."""
    new_papers = state.get("new_papers", [])
    topics = state.get("topics", [])

    if not new_papers:
        log.info("evaluation_skipped_no_papers")
        return {"evaluated_papers": []}

    llm = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0.1,
    )

    evaluated: list[EvaluatedPaper] = []
    total_batches = (len(new_papers) + BATCH_SIZE - 1) // BATCH_SIZE

    # Process in batches to avoid token limits
    batch_bar = tqdm(
        range(0, len(new_papers), BATCH_SIZE), total=total_batches, desc="Evaluating", unit="batch", leave=True
    )
    for i in batch_bar:
        batch = new_papers[i : i + BATCH_SIZE]
        batch_bar.set_postfix(papers=f"{i + 1}-{min(i + BATCH_SIZE, len(new_papers))}/{len(new_papers)}")
        log.info("evaluating_batch", batch_start=i, batch_size=len(batch))

        prompt = _build_evaluation_prompt(batch, topics)
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]

        try:
            response = await llm.ainvoke(messages)
            content = response.content.strip()

            # Strip markdown code fences if present
            if content.startswith("```"):
                content = content.split("\n", 1)[1]
            if content.endswith("```"):
                content = content.rsplit("```", 1)[0]
            content = content.strip()

            evaluations = json.loads(content)
            eval_map = {e["arxiv_id"]: e for e in evaluations}

            for paper in batch:
                eval_data = eval_map.get(paper["arxiv_id"], {})
                score = float(eval_data.get("relevance_score", 0.0))
                summary = eval_data.get("relevance_summary", "")

                if score >= settings.relevance_threshold:
                    evaluated.append(
                        EvaluatedPaper(
                            **paper,
                            relevance_score=score,
                            relevance_summary=summary,
                        )
                    )
                else:
                    log.debug(
                        "paper_below_threshold",
                        arxiv_id=paper["arxiv_id"],
                        score=score,
                    )

            batch_bar.set_postfix(
                papers=f"{i + 1}-{min(i + BATCH_SIZE, len(new_papers))}/{len(new_papers)}",
                relevant=len(evaluated),
            )
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            log.error("evaluation_parse_error", error=str(exc), batch_start=i)
            # On parse failure, keep all papers in batch with zero score rather than losing them
            for paper in batch:
                evaluated.append(
                    EvaluatedPaper(
                        **paper,
                        relevance_score=0.0,
                        relevance_summary="Evaluation failed — kept for manual review.",
                    )
                )
        except Exception as exc:
            log.error("evaluation_api_error", error=str(exc), batch_start=i)
            # On API failure (rate limit, network, etc.), keep papers for manual review
            for paper in batch:
                evaluated.append(
                    EvaluatedPaper(
                        **paper,
                        relevance_score=0.0,
                        relevance_summary="LLM evaluation unavailable — kept for manual review.",
                    )
                )

    log.info("evaluation_complete", total_evaluated=len(new_papers), relevant=len(evaluated))
    return {"evaluated_papers": evaluated}
