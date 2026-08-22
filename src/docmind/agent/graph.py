"""Self-correcting agentic RAG graph (corrective RAG) built with LangGraph + Claude."""

from __future__ import annotations

import re
import sys
from functools import lru_cache
from typing import TypedDict

from langchain_anthropic import ChatAnthropic
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from docmind.config import settings
from docmind.retrieval.retriever import Result, hybrid_search, hybrid_search_with_scores

MODEL_NAME = "claude-sonnet-4-6"
MAX_REWRITES = 2

CITATION_PATTERN = re.compile(r"\[[^\[\]]+?\.pdf p\d+\]")


class GradeResult(BaseModel):
    relevant: bool = Field(description="Whether the retrieved chunks are relevant enough to answer the question")
    reason: str = Field(description="Short explanation for the grade")


class HallucinationCheck(BaseModel):
    grounded: bool = Field(description="Whether every claim in the answer is supported by the retrieved context")
    unsupported: list[str] = Field(
        default_factory=list, description="Claims in the answer that are not supported by the retrieved context"
    )


class AgentState(TypedDict):
    question: str
    retrieved: list[Result]
    generation: str
    grade_relevant: bool
    rewrite_count: int
    hallucination_ok: bool
    citations: list[str]
    trace: list[str]


@lru_cache(maxsize=1)
def _get_llm() -> ChatAnthropic:
    return ChatAnthropic(model=MODEL_NAME, api_key=settings.anthropic_api_key)


def _format_context(retrieved: list[Result]) -> str:
    return "\n\n".join(f"[{r.source} p{r.page}] {r.text}" for r in retrieved)


def _generate_answer(question: str, retrieved: list[Result]) -> tuple[str, list[str]]:
    llm = _get_llm()
    prompt = (
        "Answer the question using ONLY the retrieved context below. Do not use "
        "any outside knowledge or prior training. Every factual claim must be "
        "followed by an inline citation in the form [source.pdf pN] naming the "
        "chunk it came from. If the context does not contain enough information "
        "to answer, say so explicitly instead of guessing.\n\n"
        f"Question: {question}\n\n"
        f"Retrieved context:\n{_format_context(retrieved)}"
    )
    answer = llm.invoke(prompt).content
    citations = sorted(set(CITATION_PATTERN.findall(answer)))
    return answer, citations


def retrieve(state: AgentState) -> AgentState:
    results = hybrid_search(state["question"], k=settings.top_k)
    return {**state, "retrieved": results, "trace": [*state["trace"], "retrieve"]}


def grade_documents(state: AgentState) -> AgentState:
    grader = _get_llm().with_structured_output(GradeResult)
    prompt = (
        "You are grading whether retrieved document chunks are relevant enough "
        "to answer a question.\n\n"
        f"Question: {state['question']}\n\n"
        f"Retrieved chunks:\n{_format_context(state['retrieved'])}\n\n"
        "Judge whether these chunks, taken together, contain enough information "
        "to answer the question."
    )
    grade: GradeResult = grader.invoke(prompt)
    return {
        **state,
        "grade_relevant": grade.relevant,
        "trace": [*state["trace"], f"grade_documents(relevant={grade.relevant})"],
    }


def rewrite_query(state: AgentState) -> AgentState:
    llm = _get_llm()
    prompt = (
        "The following question did not retrieve relevant enough documents from "
        "a technical knowledge base about RAG systems, LangGraph agents, MCP, "
        "vector databases, and LLM evaluation. Rewrite it to be more specific "
        "and more retrievable, using terminology likely to appear verbatim in "
        "the source documents. Return ONLY the rewritten question, with no "
        "preamble.\n\n"
        f"Original question: {state['question']}"
    )
    rewritten = llm.invoke(prompt).content.strip()
    return {
        **state,
        "question": rewritten,
        "rewrite_count": state["rewrite_count"] + 1,
        "trace": [*state["trace"], f"rewrite_query -> '{rewritten}'"],
    }


def generate(state: AgentState) -> AgentState:
    answer, citations = _generate_answer(state["question"], state["retrieved"])
    return {
        **state,
        "generation": answer,
        "citations": citations,
        "trace": [*state["trace"], "generate"],
    }


def check_hallucination(state: AgentState) -> AgentState:
    context = _format_context(state["retrieved"])

    def _judge(answer: str) -> HallucinationCheck:
        judge = _get_llm().with_structured_output(HallucinationCheck)
        prompt = (
            "Verify whether every claim in the generated answer below is "
            "directly supported by the retrieved context. List any unsupported "
            "claims verbatim.\n\n"
            f"Retrieved context:\n{context}\n\n"
            f"Generated answer:\n{answer}"
        )
        return judge.invoke(prompt)

    check = _judge(state["generation"])
    trace = [*state["trace"], f"check_hallucination(grounded={check.grounded})"]

    if check.grounded:
        return {**state, "hallucination_ok": True, "trace": trace}

    # One regeneration attempt; finalize regardless of the retry's outcome and
    # let `hallucination_ok` (false) surface as a low-confidence flag to the caller.
    answer, citations = _generate_answer(state["question"], state["retrieved"])
    recheck = _judge(answer)
    trace = [*trace, "regenerate", f"check_hallucination(grounded={recheck.grounded})"]

    return {
        **state,
        "generation": answer,
        "citations": citations,
        "hallucination_ok": recheck.grounded,
        "trace": trace,
    }


def _route_after_grade(state: AgentState) -> str:
    if state["grade_relevant"] or state["rewrite_count"] >= MAX_REWRITES:
        return "generate"
    return "rewrite_query"


@lru_cache(maxsize=1)
def _get_graph():
    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("grade_documents", grade_documents)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("generate", generate)
    graph.add_node("check_hallucination", check_hallucination)

    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "grade_documents")
    graph.add_conditional_edges(
        "grade_documents",
        _route_after_grade,
        {"generate": "generate", "rewrite_query": "rewrite_query"},
    )
    graph.add_edge("rewrite_query", "retrieve")
    graph.add_edge("generate", "check_hallucination")
    graph.add_edge("check_hallucination", END)

    return graph.compile()


def run_agent(question: str) -> dict:
    """Run the corrective-RAG graph end to end and return the answer plus its trace."""
    initial_state: AgentState = {
        "question": question,
        "retrieved": [],
        "generation": "",
        "grade_relevant": False,
        "rewrite_count": 0,
        "hallucination_ok": False,
        "citations": [],
        "trace": [],
    }
    final_state = _get_graph().invoke(initial_state)
    return {
        "answer": final_state["generation"],
        "citations": final_state["citations"],
        "low_confidence": not final_state["hallucination_ok"],
        "rewrite_count": final_state["rewrite_count"],
        "trace": final_state["trace"],
        "retrieved": final_state["retrieved"],
        "final_query": final_state["question"],
    }


def stream_agent(question: str):
    """Yield one event per completed graph node, for real-time UI animation.

    Each node event is `{"type": "node", "node": name, ...node-specific fields}`.
    The final event is `{"type": "done", ...}` with the complete answer, and
    also carries `retrieved_chunks` with the full dense/sparse/fused/rerank
    score breakdown (recomputed once, locally -- no extra LLM cost -- against
    the final, possibly-rewritten query the agent actually retrieved with).
    """
    initial_state: AgentState = {
        "question": question,
        "retrieved": [],
        "generation": "",
        "grade_relevant": False,
        "rewrite_count": 0,
        "hallucination_ok": False,
        "citations": [],
        "trace": [],
    }
    accumulated: dict = dict(initial_state)

    for update in _get_graph().stream(initial_state, stream_mode="updates"):
        for node_name, node_state in update.items():
            accumulated.update(node_state)
            event = {"type": "node", "node": node_name}
            if "grade_relevant" in node_state:
                event["grade_relevant"] = node_state["grade_relevant"]
            if "rewrite_count" in node_state:
                event["rewrite_count"] = node_state["rewrite_count"]
            if "hallucination_ok" in node_state:
                event["hallucination_ok"] = node_state["hallucination_ok"]
            yield event

    retrieved_chunks = hybrid_search_with_scores(accumulated["question"], k=settings.top_k)
    yield {
        "type": "done",
        "answer": accumulated["generation"],
        "citations": accumulated["citations"],
        "low_confidence": not accumulated["hallucination_ok"],
        "rewrite_count": accumulated["rewrite_count"],
        "trace": accumulated["trace"],
        "retrieved_chunks": retrieved_chunks,
    }


def _main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print('Usage: python -m docmind.agent.graph "your question"')
        raise SystemExit(1)

    result = run_agent(sys.argv[1])

    print("Answer:")
    print(result["answer"])
    print()
    print("Citations:", ", ".join(result["citations"]) if result["citations"] else "(none)")
    print("Low confidence:", result["low_confidence"])
    print("Rewrite count:", result["rewrite_count"])
    print()
    print("Trace:")
    for step in result["trace"]:
        print(" -", step)


if __name__ == "__main__":
    _main()
