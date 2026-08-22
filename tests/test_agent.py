"""Graph-routing tests for the corrective RAG agent.

All Claude calls are mocked via a fake LLM with pre-seeded response queues, so
no real API request ever happens here. `retrieve` still runs for real against
the local sample corpus (Chroma + sentence-transformers + BM25 are all local,
no Anthropic key required), which keeps these tests honest about how the
graph actually routes without depending on Claude at all.
"""

from types import SimpleNamespace

import docmind.agent.graph as graph_module
from docmind.agent.graph import GradeResult, HallucinationCheck, run_agent


class _FakeStructuredLLM:
    def __init__(self, outputs):
        self._outputs = outputs

    def invoke(self, prompt):
        return self._outputs.pop(0)


class _FakeLLM:
    """Shared, order-sensitive stand-in for ChatAnthropic.

    `structured_outputs` and `text_outputs` are consumed in the order nodes
    call them, matching the exact call sequence a given test scenario expects.
    """

    def __init__(self, structured_outputs=None, text_outputs=None):
        self._structured_outputs = list(structured_outputs or [])
        self._text_outputs = list(text_outputs or [])

    def invoke(self, prompt):
        return SimpleNamespace(content=self._text_outputs.pop(0))

    def with_structured_output(self, schema):
        return _FakeStructuredLLM(self._structured_outputs)


def _patch_llm(monkeypatch, structured_outputs=None, text_outputs=None):
    fake = _FakeLLM(structured_outputs=structured_outputs, text_outputs=text_outputs)
    monkeypatch.setattr(graph_module, "_get_llm", lambda: fake)
    # each run should build a fresh compiled graph bound to the freshly patched llm
    graph_module._get_graph.cache_clear()


def test_irrelevant_grade_triggers_rewrite_then_generates(monkeypatch):
    _patch_llm(
        monkeypatch,
        structured_outputs=[
            GradeResult(relevant=False, reason="not enough info"),
            GradeResult(relevant=True, reason="good match"),
            HallucinationCheck(grounded=True, unsupported=[]),
        ],
        text_outputs=[
            "what is retrieval augmented generation chunking",  # rewrite_query
            "Answer with a citation [rag_systems.pdf p1].",  # generate
        ],
    )

    result = run_agent("tell me about that RAG thing")

    assert result["rewrite_count"] == 1
    rewrite_index = next(i for i, step in enumerate(result["trace"]) if step.startswith("rewrite_query"))
    assert sum(1 for step in result["trace"] if step.startswith("rewrite_query")) == 1
    assert result["trace"].index("generate") > rewrite_index
    assert result["low_confidence"] is False
    assert result["answer"] == "Answer with a citation [rag_systems.pdf p1]."


def test_rewrite_loop_is_capped_at_two(monkeypatch):
    _patch_llm(
        monkeypatch,
        structured_outputs=[
            GradeResult(relevant=False, reason="no"),
            GradeResult(relevant=False, reason="still no"),
            GradeResult(relevant=False, reason="still no"),
            HallucinationCheck(grounded=True, unsupported=[]),
        ],
        text_outputs=[
            "rewritten question 1",
            "rewritten question 2",
            "final answer despite low-relevance grade",
        ],
    )

    result = run_agent("a vague question")

    assert result["rewrite_count"] == 2
    assert sum(1 for step in result["trace"] if step.startswith("rewrite_query")) == 2
    assert "generate" in result["trace"]
    assert result["answer"] == "final answer despite low-relevance grade"


def test_ungrounded_generation_triggers_one_regeneration_and_gates_confidence(monkeypatch):
    _patch_llm(
        monkeypatch,
        structured_outputs=[
            GradeResult(relevant=True, reason="relevant"),
            HallucinationCheck(grounded=False, unsupported=["a made up claim"]),
            HallucinationCheck(grounded=True, unsupported=[]),
        ],
        text_outputs=[
            "first answer with a hallucinated claim",
            "regenerated, grounded answer [vector_databases.pdf p1].",
        ],
    )

    result = run_agent("what is HNSW")

    assert "regenerate" in result["trace"]
    assert result["low_confidence"] is False
    assert result["answer"] == "regenerated, grounded answer [vector_databases.pdf p1]."


def test_still_ungrounded_after_retry_is_reported_low_confidence(monkeypatch):
    _patch_llm(
        monkeypatch,
        structured_outputs=[
            GradeResult(relevant=True, reason="relevant"),
            HallucinationCheck(grounded=False, unsupported=["claim A"]),
            HallucinationCheck(grounded=False, unsupported=["claim B"]),
        ],
        text_outputs=[
            "first ungrounded answer",
            "still ungrounded after regeneration",
        ],
    )

    result = run_agent("what is HNSW")

    assert "regenerate" in result["trace"]
    assert result["low_confidence"] is True
    assert result["answer"] == "still ungrounded after regeneration"
