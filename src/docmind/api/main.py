"""FastAPI backend exposing the docmind corrective-RAG agent, retrieval detail,
and eval summary to the frontend.

Run with: python -m docmind.api.main   (or: uvicorn docmind.api.main:app --reload)
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from docmind.agent.graph import run_agent, stream_agent
from docmind.config import settings
from docmind.retrieval.retriever import collection_stats, hybrid_search_with_scores

EVAL_DIR = Path("data/eval")

app = FastAPI(title="docmind API")

# Anthropic credentials live only in server-side Settings (loaded from .env)
# and are never sent to the client -- the frontend only ever talks to this API.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str


@app.post("/ask")
def ask(request: AskRequest) -> dict:
    result = run_agent(request.question)
    retrieved_chunks = hybrid_search_with_scores(result["final_query"], k=settings.top_k)
    return {
        "answer": result["answer"],
        "citations": result["citations"],
        "trace": result["trace"],
        "low_confidence": result["low_confidence"],
        "rewrite_count": result["rewrite_count"],
        "retrieved_chunks": retrieved_chunks,
    }


@app.get("/ask/stream")
def ask_stream(question: str) -> StreamingResponse:
    def event_generator():
        for event in stream_agent(question):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/health")
def health() -> dict:
    stats = collection_stats()
    return {"status": "ok", **stats}


@app.get("/eval")
def eval_summary() -> dict:
    """Latest baseline-vs-agent eval summary, sourced from the same JSON result
    files data/eval/REPORT.md is generated from -- structured JSON is what the
    frontend's animated diff needs, and it's the same numbers either way.
    """
    baseline_files = sorted(EVAL_DIR.glob("results_baseline_*.json"))
    full_files = sorted(EVAL_DIR.glob("results_full_*.json"))

    if not baseline_files or not full_files:
        return {"available": False}

    baseline = json.loads(baseline_files[-1].read_text(encoding="utf-8"))
    full = json.loads(full_files[-1].read_text(encoding="utf-8"))

    return {
        "available": True,
        "baseline": {"timestamp": baseline["timestamp"], "summary": baseline["summary"]},
        "full": {"timestamp": full["timestamp"], "summary": full["summary"]},
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("docmind.api.main:app", host="127.0.0.1", port=8000, reload=True)
