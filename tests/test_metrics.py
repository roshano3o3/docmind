"""Unit tests for docmind.eval.metrics. All Claude judge calls are mocked --
no real API request happens here.
"""

import docmind.eval.metrics as metrics_module
from docmind.eval.metrics import (
    FaithfulnessJudgment,
    RefusalJudgment,
    RelevanceJudgment,
    answer_relevance,
    faithfulness,
    refusal_correct,
    retrieval_precision_at_k,
    retrieval_recall_at_k,
)
from docmind.retrieval.retriever import Result


def _result(source: str, page: int, chunk_id: str) -> Result:
    return Result(text=f"text for {chunk_id}", source=source, page=page, score=1.0, chunk_id=chunk_id)


class _FakeStructuredLLM:
    def __init__(self, output):
        self._output = output

    def invoke(self, prompt):
        return self._output


class _FakeLLM:
    def __init__(self, output):
        self._output = output

    def with_structured_output(self, schema):
        return _FakeStructuredLLM(self._output)


def _patch_llm(monkeypatch, output):
    monkeypatch.setattr(metrics_module, "_get_llm", lambda: _FakeLLM(output))


# --- retrieval metrics: pure functions, no model calls ---


def test_retrieval_precision_and_recall_hit():
    results = [
        _result("rag_systems.pdf", 1, "a"),
        _result("vector_databases.pdf", 1, "b"),
        _result("mcp_protocol.pdf", 2, "c"),
    ]

    precision = retrieval_precision_at_k(results, "vector_databases.pdf", 1)
    recall = retrieval_recall_at_k(results, "vector_databases.pdf", 1)

    assert precision == 1 / 3
    assert recall == 1.0


def test_retrieval_precision_and_recall_miss():
    results = [
        _result("rag_systems.pdf", 1, "a"),
        _result("mcp_protocol.pdf", 2, "c"),
    ]

    precision = retrieval_precision_at_k(results, "vector_databases.pdf", 1)
    recall = retrieval_recall_at_k(results, "vector_databases.pdf", 1)

    assert precision == 0.0
    assert recall == 0.0


def test_retrieval_metrics_handle_empty_results():
    assert retrieval_precision_at_k([], "rag_systems.pdf", 1) == 0.0
    assert retrieval_recall_at_k([], "rag_systems.pdf", 1) == 0.0


def test_retrieval_precision_counts_multiple_hits_in_topk():
    results = [
        _result("rag_systems.pdf", 1, "a"),
        _result("rag_systems.pdf", 1, "b"),  # same page, second chunk
        _result("mcp_protocol.pdf", 2, "c"),
        _result("mcp_protocol.pdf", 2, "d"),
    ]

    precision = retrieval_precision_at_k(results, "rag_systems.pdf", 1)

    assert precision == 2 / 4


# --- judge-backed metrics: LLM mocked ---


def test_faithfulness_computes_supported_over_total(monkeypatch):
    _patch_llm(monkeypatch, FaithfulnessJudgment(total_claims=4, supported_claims=3, reasoning="one unsupported"))

    score = faithfulness("what is RAG", "some answer", ["some context chunk"])

    assert score == 3 / 4


def test_faithfulness_returns_one_when_no_claims_made(monkeypatch):
    _patch_llm(monkeypatch, FaithfulnessJudgment(total_claims=0, supported_claims=0, reasoning="pure refusal"))

    score = faithfulness("unanswerable question", "I don't know", ["unrelated context"])

    assert score == 1.0


def test_answer_relevance_returns_judge_score(monkeypatch):
    _patch_llm(monkeypatch, RelevanceJudgment(score=0.75, reasoning="mostly on topic"))

    score = answer_relevance("what is HNSW", "HNSW is an ANN index...")

    assert score == 0.75


def test_refusal_correct_true_when_judge_says_declined(monkeypatch):
    _patch_llm(monkeypatch, RefusalJudgment(declined=True, reasoning="explicitly said not available"))

    assert refusal_correct("unanswerable q", "This isn't covered in the provided documents.") is True


def test_refusal_correct_false_when_judge_says_fabricated(monkeypatch):
    _patch_llm(monkeypatch, RefusalJudgment(declined=False, reasoning="asserted a specific fake fact"))

    assert refusal_correct("unanswerable q", "The answer is definitely 42.") is False
