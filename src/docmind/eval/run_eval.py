"""Evaluation harness: run the corrective-RAG agent (or a naive dense-only
baseline) over the hand-built test set and report retrieval + generation
quality metrics.

Usage:
    python -m docmind.eval.run_eval              # full corrective agent
    python -m docmind.eval.run_eval --baseline    # naive dense-only RAG, no agent loop
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import UTC, datetime
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from docmind.agent.graph import run_agent
from docmind.config import settings
from docmind.eval.metrics import (
    answer_relevance,
    faithfulness,
    refusal_correct,
    retrieval_precision_at_k,
    retrieval_recall_at_k,
)
from docmind.retrieval.retriever import Result, dense_search

TESTSET_PATH = Path("data/eval/testset.json")
RESULTS_DIR = Path("data/eval")
REPORT_PATH = RESULTS_DIR / "REPORT.md"

MODEL_NAME = "claude-sonnet-4-6"

BASELINE_PROMPT = (
    "Answer the question using ONLY the retrieved context below. Do not use "
    "outside knowledge. Cite sources inline as [source.pdf pN]. If the context "
    "does not contain enough information, say so explicitly instead of "
    "guessing.\n\n"
    "Question: {question}\n\n"
    "Retrieved context:\n{context}"
)

SUMMARY_METRICS = [
    "retrieval_precision_at_k",
    "retrieval_recall_at_k",
    "faithfulness",
    "answer_relevance",
    "refusal_accuracy",
]


def _naive_generate(question: str, retrieved: list[Result]) -> str:
    llm = ChatAnthropic(model=MODEL_NAME, api_key=settings.anthropic_api_key)
    context = "\n\n".join(f"[{r.source} p{r.page}] {r.text}" for r in retrieved)
    return llm.invoke(BASELINE_PROMPT.format(question=question, context=context)).content


def run_baseline(question: str) -> dict:
    """Naive RAG: dense-only retrieval, single generation call, no correction loop."""
    retrieved = dense_search(question, k=settings.top_k)
    answer = _naive_generate(question, retrieved)
    return {"answer": answer, "retrieved": retrieved, "trace": ["dense_search", "generate"], "rewrite_count": 0}


def load_testset() -> list[dict]:
    return json.loads(TESTSET_PATH.read_text(encoding="utf-8"))


def evaluate_entry(entry: dict, mode: str) -> dict:
    question = entry["question"]
    is_adversarial = entry["expected_source"] is None

    result = run_baseline(question) if mode == "baseline" else run_agent(question)
    retrieved: list[Result] = result["retrieved"]
    answer: str = result["answer"]
    context_chunks = [r.text for r in retrieved]

    row = {
        "id": entry["id"],
        "type": entry["type"],
        "question": question,
        "expected_source": entry["expected_source"],
        "expected_page": entry["expected_page"],
        "ground_truth_answer": entry["ground_truth_answer"],
        "answer": answer,
        "trace": result["trace"],
        "rewrite_count": result.get("rewrite_count", 0),
    }

    if is_adversarial:
        row["refusal_correct"] = refusal_correct(question, answer)
    else:
        row["retrieval_precision_at_k"] = retrieval_precision_at_k(
            retrieved, entry["expected_source"], entry["expected_page"]
        )
        row["retrieval_recall_at_k"] = retrieval_recall_at_k(
            retrieved, entry["expected_source"], entry["expected_page"]
        )
        row["faithfulness"] = faithfulness(question, answer, context_chunks)
        row["answer_relevance"] = answer_relevance(question, answer)

    return row


def summarize(rows: list[dict]) -> dict:
    non_adversarial = [r for r in rows if "faithfulness" in r]
    adversarial = [r for r in rows if "refusal_correct" in r]

    def _avg(key: str) -> float | None:
        values = [r[key] for r in non_adversarial if r.get(key) is not None]
        return statistics.mean(values) if values else None

    return {
        "n_questions": len(rows),
        "n_factual_and_synthesis": len(non_adversarial),
        "n_adversarial": len(adversarial),
        "retrieval_precision_at_k": _avg("retrieval_precision_at_k"),
        "retrieval_recall_at_k": _avg("retrieval_recall_at_k"),
        "faithfulness": _avg("faithfulness"),
        "answer_relevance": _avg("answer_relevance"),
        "refusal_accuracy": (
            sum(1 for r in adversarial if r["refusal_correct"]) / len(adversarial) if adversarial else None
        ),
    }


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def print_summary_table(label: str, summary: dict) -> None:
    print(f"\n=== {label} ===")
    print(f"  questions: {summary['n_questions']} "
          f"({summary['n_factual_and_synthesis']} factual/synthesis, {summary['n_adversarial']} adversarial)")
    print(f"  {'metric':<26}{'value':>8}")
    for key in SUMMARY_METRICS:
        print(f"  {key:<26}{_fmt(summary[key]):>8}")


def run_eval(mode: str) -> tuple[list[dict], dict]:
    testset = load_testset()
    rows = [evaluate_entry(entry, mode) for entry in testset]
    summary = summarize(rows)
    return rows, summary


def estimate_call_count(n_questions: int, n_adversarial: int) -> tuple[int, int, int]:
    """Rough call-count estimate for one run of each mode: (baseline, agent_low, agent_high).

    baseline: one generate call per question, plus the same judge calls as full mode.
    agent_low: best case, no rewrites and the first generation is already grounded
      (grade + generate + hallucination check = 3 calls/question).
    agent_high: worst case, 2 rewrites (2 extra grade+rewrite pairs) plus one
      regenerate + recheck after an ungrounded first answer (9 calls/question).
    """
    n_non_adversarial = n_questions - n_adversarial
    metric_calls = n_non_adversarial * 2 + n_adversarial  # faithfulness+relevance, or refusal
    agent_low = n_questions * 3
    agent_high = n_questions * 9
    baseline_calls = n_questions
    return baseline_calls + metric_calls, agent_low + metric_calls, agent_high + metric_calls


def _write_results_json(rows: list[dict], summary: dict, mode: str, timestamp: str) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"results_{mode}_{timestamp}.json"
    path.write_text(json.dumps({"mode": mode, "timestamp": timestamp, "summary": summary, "rows": rows}, indent=2), encoding="utf-8")
    return path


def _append_report_section(rows: list[dict], summary: dict, mode: str, timestamp: str) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    label = "Naive baseline (dense-only, no agent loop)" if mode == "baseline" else "Full corrective agent (hybrid + CRAG)"

    lines = [f"## {label} -- {timestamp}", ""]
    lines.append(f"Questions: {summary['n_questions']} "
                 f"({summary['n_factual_and_synthesis']} factual/synthesis, {summary['n_adversarial']} adversarial)")
    lines.append("")
    lines.append("| metric | value |")
    lines.append("|---|---|")
    for key in SUMMARY_METRICS:
        lines.append(f"| {key} | {_fmt(summary[key])} |")
    lines.append("")
    lines.append("### Per-question breakdown")
    lines.append("")
    lines.append("| id | type | expected | retrieval hit | faithfulness | relevance | refusal ok | rewrites |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for row in rows:
        expected = "n/a" if row["expected_source"] is None else f"{row['expected_source']} p{row['expected_page']}"
        hit = "-" if "retrieval_recall_at_k" not in row else ("yes" if row["retrieval_recall_at_k"] == 1.0 else "no")
        faith = _fmt(row.get("faithfulness"))
        rel = _fmt(row.get("answer_relevance"))
        refusal = "-" if "refusal_correct" not in row else ("yes" if row["refusal_correct"] else "no")
        lines.append(
            f"| {row['id']} | {row['type']} | {expected} | {hit} | {faith} | {rel} | {refusal} | {row['rewrite_count']} |"
        )
    lines.append("")

    existing = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.exists() else "# docmind Evaluation Report\n\n"
    REPORT_PATH.write_text(existing + "\n".join(lines) + "\n", encoding="utf-8")


def _main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run the docmind evaluation harness.")
    parser.add_argument(
        "--baseline", action="store_true", help="Run naive dense-only RAG instead of the full corrective agent."
    )
    args = parser.parse_args()

    mode = "baseline" if args.baseline else "full"
    rows, summary = run_eval(mode)

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    results_path = _write_results_json(rows, summary, mode, timestamp)
    _append_report_section(rows, summary, mode, timestamp)

    label = "Naive baseline" if mode == "baseline" else "Full corrective agent"
    print_summary_table(label, summary)
    print(f"\nWrote {results_path}")
    print(f"Appended section to {REPORT_PATH}")


if __name__ == "__main__":
    _main()
