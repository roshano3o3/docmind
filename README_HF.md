---
title: docmind
emoji: 🧠
colorFrom: blue
colorTo: cyan
sdk: docker
app_port: 7860
pinned: false
---

# docmind

Self-correcting RAG agent backend: a LangGraph state machine that grades its own retrieval, rewrites the query and retries when retrieval looks weak, and re-verifies every generated claim against the retrieved source before returning it.

This Space runs the FastAPI backend only. Full source, architecture diagram, measured evaluation numbers (agent vs. a naive baseline), and setup instructions are in the main repository README.

**Required secret:** set `ANTHROPIC_API_KEY` in this Space's settings (Settings -> Repository secrets) before use. The backend will start without it but every `/ask` request will fail until it's set.

## Endpoints

- `POST /ask` -- ask a question, get an answer with citations and per-chunk retrieval scores (dense / sparse / fused / reranked)
- `GET /ask/stream` -- same, streamed via SSE with one event per pipeline node (for live pipeline visualization)
- `GET /health` -- corpus/collection status
- `GET /eval` -- latest baseline-vs-agent evaluation summary

Rate-limited to 10 requests/hour per IP, plus a configurable daily cap (`DAILY_REQUEST_CAP`, default 200) -- see the main README's "Known limitations" section for what these guardrails do and don't cover.
