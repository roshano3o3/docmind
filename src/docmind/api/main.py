"""FastAPI backend exposing the docmind corrective-RAG agent, retrieval detail,
and eval summary to the frontend.

Run with: python -m docmind.api.main   (or: uvicorn docmind.api.main:app --reload)
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from docmind.agent.graph import run_agent, stream_agent
from docmind.config import settings
from docmind.retrieval.retriever import collection_stats, hybrid_search_with_scores

EVAL_DIR = Path("data/eval")
MAX_QUESTION_LENGTH = 500

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(title="docmind API")
app.state.limiter = limiter


def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "message": "You've reached the limit of 10 questions per hour. Please try again later.",
        },
    )


app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)

# Anthropic credentials live only in server-side Settings (loaded from .env)
# and are never sent to the client -- the frontend only ever talks to this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-process daily cap. Not distributed and resets on process restart --
# fine for a single-instance deployment (e.g. one HF Space container), not a
# substitute for real usage-based billing controls at larger scale.
_daily_counter = {"date": datetime.now(UTC).date(), "count": 0}


def _enforce_daily_cap() -> None:
    today = datetime.now(UTC).date()
    if _daily_counter["date"] != today:
        _daily_counter["date"] = today
        _daily_counter["count"] = 0
    if _daily_counter["count"] >= settings.daily_request_cap:
        raise HTTPException(
            status_code=503,
            detail=(
                f"This demo has reached its cap of {settings.daily_request_cap} requests "
                "for today. Please try again tomorrow."
            ),
        )
    _daily_counter["count"] += 1


class AskRequest(BaseModel):
    question: str = Field(..., max_length=MAX_QUESTION_LENGTH)


@app.post("/ask")
@limiter.limit("10/hour")
def ask(request: Request, ask_request: AskRequest) -> dict:
    _enforce_daily_cap()
    result = run_agent(ask_request.question)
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
@limiter.limit("10/hour")
def ask_stream(request: Request, question: str = Query(..., max_length=MAX_QUESTION_LENGTH)) -> StreamingResponse:
    _enforce_daily_cap()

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
