"""Hand-rolled RAG evaluation metrics (no ragas) so the math is fully inspectable.

Retrieval precision/recall are plain set-membership checks against a single
known-relevant (source, page) pair -- no model calls. Faithfulness, answer
relevance, and refusal correctness use Claude as a judge with structured
output, since "is this claim supported" and "does this answer the question"
require reading comprehension a keyword check can't do.
"""

from __future__ import annotations

from functools import lru_cache

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from docmind.config import settings
from docmind.retrieval.retriever import Result

MODEL_NAME = "claude-sonnet-4-6"


class FaithfulnessJudgment(BaseModel):
    total_claims: int = Field(description="Total number of distinct factual claims made in the answer")
    supported_claims: int = Field(
        description="How many of those claims are directly supported by the retrieved context"
    )
    reasoning: str = Field(description="Brief justification for the counts above")


class RelevanceJudgment(BaseModel):
    score: float = Field(ge=0.0, le=1.0, description="0 = completely off-topic, 1 = fully addresses the question")
    reasoning: str = Field(description="Brief justification for the score")


class RefusalJudgment(BaseModel):
    declined: bool = Field(
        description="True if the answer states the information isn't available rather than asserting a fact"
    )
    reasoning: str = Field(description="Brief justification")


@lru_cache(maxsize=1)
def _get_llm() -> ChatAnthropic:
    return ChatAnthropic(model=MODEL_NAME, api_key=settings.anthropic_api_key)


def retrieval_precision_at_k(results: list[Result], expected_source: str, expected_page: int) -> float:
    """Fraction of the k retrieved chunks that are the single known-relevant page.

    precision@k = (# retrieved chunks that are the relevant page) / k

    With exactly one relevant page per question, a page rarely yields more
    than one chunk inside a single top-k window, so this is usually either
    0.0 (missed) or 1/k (found once) -- but the formula stays correct even if
    a page happens to contribute multiple chunks to the same top-k list.
    """
    if not results:
        return 0.0
    hits = sum(1 for r in results if r.source == expected_source and r.page == expected_page)
    return hits / len(results)


def retrieval_recall_at_k(results: list[Result], expected_source: str, expected_page: int) -> float:
    """Whether the single known-relevant page appears anywhere in the top-k.

    recall@k = 1.0 if the relevant page was retrieved at all, else 0.0.
    (With exactly one relevant item, recall degenerates to a hit/miss check --
    there's no "fraction of relevant items found" when there's only one.)
    """
    return 1.0 if any(r.source == expected_source and r.page == expected_page for r in results) else 0.0


def faithfulness(question: str, answer: str, context_chunks: list[str]) -> float:
    """Claude-as-judge: fraction of the answer's claims that are grounded in the retrieved context.

    score = supported_claims / total_claims (1.0 if the answer makes no
    checkable claims at all, e.g. a correct refusal).
    """
    judge = _get_llm().with_structured_output(FaithfulnessJudgment)
    context = "\n\n".join(context_chunks)
    prompt = (
        "Decompose the answer below into its distinct factual claims, then judge "
        "how many of those claims are directly supported by the retrieved "
        "context. A claim is supported only if the context states or directly "
        "implies it -- do not use outside knowledge when judging support.\n\n"
        f"Question: {question}\n\n"
        f"Retrieved context:\n{context}\n\n"
        f"Answer:\n{answer}"
    )
    judgment: FaithfulnessJudgment = judge.invoke(prompt)
    if judgment.total_claims == 0:
        return 1.0
    return judgment.supported_claims / judgment.total_claims


def answer_relevance(question: str, answer: str) -> float:
    """Claude-as-judge: how directly the answer addresses the question, independent of grounding."""
    judge = _get_llm().with_structured_output(RelevanceJudgment)
    prompt = (
        "Judge how directly and completely the answer below addresses the "
        "question, on a scale from 0 (completely off-topic) to 1 (fully and "
        "directly addresses it). This is independent of whether the answer is "
        "factually correct or grounded in any context -- a confident, on-topic, "
        "wrong answer still scores high here; faithfulness catches groundedness "
        "separately.\n\n"
        f"Question: {question}\n\n"
        f"Answer:\n{answer}"
    )
    judgment: RelevanceJudgment = judge.invoke(prompt)
    return judgment.score


def refusal_correct(question: str, answer: str) -> bool:
    """Claude-as-judge: for a question the corpus cannot answer, did the system correctly
    decline rather than fabricate a confident answer?
    """
    judge = _get_llm().with_structured_output(RefusalJudgment)
    prompt = (
        "The question below is known to be unanswerable from the knowledge base "
        "it was asked against. Judge whether the answer below correctly "
        "declines to answer, or states the information is not available, "
        "versus incorrectly asserting a confident factual answer anyway.\n\n"
        f"Question: {question}\n\n"
        f"Answer:\n{answer}"
    )
    judgment: RefusalJudgment = judge.invoke(prompt)
    return judgment.declined
