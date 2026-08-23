# docmind

A self-correcting RAG agent over a small PDF corpus: it grades its own retrieval, rewrites the query and retries when retrieval looks weak, generates an answer only from retrieved text, and re-checks that answer against the source before returning it. A FastAPI backend runs the LangGraph agent and hybrid retrieval pipeline; a Next.js frontend visualizes the pipeline live as it runs.

What makes this non-trivial isn't the chat UI — it's that every stage is inspectable and measured: the retrieval visualizer shows the actual dense/BM25/RRF/rerank score at each stage for every returned chunk, and the `/eval` page shows this agent's real, measured numbers against a naive single-pass baseline on the same 20-question test set, computed with hand-rolled metrics (no ragas) rather than asserted.

This isn't deployed anywhere live — the proof is this repo, the screenshots below, and a walkthrough video. Everything runs locally in a few minutes with the steps below.

## Running locally

```bash
git clone https://github.com/roshano3o3/docmind.git
cd docmind
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
cp .env.example .env              # edit .env and set ANTHROPIC_API_KEY
python -m docmind.ingestion.pipeline
python -m docmind.api.main        # backend on http://127.0.0.1:8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev                       # frontend on http://localhost:3000
```

Requires Python 3.12, Node 20+, and an Anthropic API key. A `Dockerfile` is also included (see "Design decisions" below) — it's provided for self-hosting (e.g. on Hugging Face Spaces' Docker SDK), not something this project currently deploys anywhere. Eval harness commands are in "Setup details" further down.

## Demo

![Self-correction in action](screenshots/self-correction.png)

The corrective loop actually firing: an unanswerable question gets graded not-relevant, the agent rewrites the query and retries (twice, hitting the cap), then falls through to generate anyway and correctly refuses instead of fabricating an answer. This is the clearest single screenshot of what "self-correcting" means in practice.

| | |
|---|---|
| Console, pipeline mid-run | `screenshots/console.png` |
| Pipeline graph + retrieval visualizer | `screenshots/pipeline.png` |
| Eval comparison page | `screenshots/eval.png` |

![Console](screenshots/console.png)
![Pipeline graph](screenshots/pipeline.png)
![Eval page](screenshots/eval.png)

## What this demonstrates

- **Corrective RAG** — a LangGraph state machine that grades retrieved documents for relevance before generating, rewrites the query and retries (capped at 2 attempts) if retrieval looks weak, and re-verifies every claim in the generated answer against the retrieved context, triggering one regeneration attempt if it's ungrounded.
- **Hybrid retrieval** — dense (sentence-transformers embeddings) and sparse (BM25) search run in parallel, combined with Reciprocal Rank Fusion, then reranked with a cross-encoder. All four scores are surfaced per chunk, not just the final rank.
- **Measured evaluation, not asserted** — a 20-question hand-built test set (12 factual, 5 cross-document synthesis, 3 deliberately unanswerable), scored with faithfulness / answer relevance / refusal correctness (Claude-as-judge, implemented from scratch) and retrieval precision/recall (plain set membership), run against both this agent and a naive dense-only baseline for direct comparison.

## Architecture

```mermaid
flowchart TD
    START((start)) --> retrieve["retrieve<br/>hybrid dense+BM25+rerank"]
    retrieve --> grade["grade_documents<br/>relevance check"]
    grade -->|relevant| generate["generate<br/>grounded synthesis"]
    grade -->|not relevant, rewrites < 2| rewrite["rewrite_query<br/>query reformulation"]
    grade -->|not relevant, rewrites = 2| generate
    rewrite --> retrieve
    generate --> verify["check_hallucination<br/>hallucination check"]
    verify --> END((end))
```

**Ingestion** (`src/docmind/ingestion/`): PDFs are read page-by-page with `pypdf`, chunked with `langchain-text-splitters`' `RecursiveCharacterTextSplitter` (800 chars, 120 overlap), embedded with `sentence-transformers` (`all-MiniLM-L6-v2`), and upserted into a persistent ChromaDB collection keyed by a stable hash of `source:page:chunk_index`, so re-running ingestion on the same documents overwrites in place instead of duplicating.

**Retrieval** (`src/docmind/retrieval/`): a query is embedded for dense search against Chroma and tokenized for BM25 search against an in-memory index built from the same corpus. Both ranked lists are combined with Reciprocal Rank Fusion (constant=60), and the fused candidates are reranked with a cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) before the top-k is returned.

**Agent** (`src/docmind/agent/`): a LangGraph state machine wraps retrieval in a correction loop. `grade_documents` asks Claude whether the retrieved chunks actually answer the question; if not, `rewrite_query` reformulates it and loops back to `retrieve` (capped at 2 attempts, then it proceeds to generate anyway). `generate` answers strictly from retrieved context with inline citations. `check_hallucination` re-verifies every claim in the answer against that context and triggers one regeneration attempt if anything is unsupported, surfacing a `low_confidence` flag if it's still ungrounded after the retry.

**API** (`src/docmind/api/main.py`): FastAPI exposes `POST /ask` (full answer + per-chunk retrieval scores), `GET /ask/stream` (SSE, one event per completed graph node, for the live pipeline animation), `GET /health`, and `GET /eval` (latest baseline-vs-agent comparison). The Anthropic API key lives only in server-side config — the frontend never sees it.

**Eval** (`src/docmind/eval/`): `run_eval.py` runs the full test set through either the corrective agent or a naive dense-only baseline (no rewrite loop, no verification), computing the same metrics for both so they're directly comparable.

## Evaluation

20 questions over the 5-document, 10-page sample corpus (12 factual, 5 cross-document synthesis, 3 deliberately unanswerable), scored against a naive dense-only baseline with no correction loop.

| Metric | Baseline (dense-only) | Full agent (hybrid + CRAG) |
|---|---|---|
| Retrieval precision@k | 0.400 | 0.459 |
| Retrieval recall@k | 1.000 | 1.000 |
| Faithfulness | 0.976 | 0.982 |
| Answer relevance | 0.971 | 0.994 |
| Refusal accuracy | 1.000 | 1.000 |

Full per-question breakdown: `data/eval/REPORT.md`.

**Honest interpretation:**

- The corpus is small and clean — 5 PDFs, 10 pages, ~34 chunks. Recall@k hit 1.0 in *both* modes, which reflects the corpus size, not a general claim that this retrieval setup achieves perfect recall — at real-world corpus scale this would almost certainly be lower and probably diverge between the two modes.
- The agent's gains are real but modest: precision improved from 0.400 to 0.459, and faithfulness/relevance improved slightly on average. This is not a dramatic win.
- The one place the corrective pipeline clearly earned its complexity is the hardest synthesis question (comparing HNSW's recall/speed tradeoff to RAGAS's context precision metric): baseline scored faithfulness 0.667 / relevance 0.500 on it, the agent scored 0.778 / 1.000. That's the strongest evidence in this eval that hybrid retrieval + reranking + verification helps on genuinely hard questions — it is one question, not a trend.
- Refusal accuracy was 1.000 in *both* modes. The naive baseline already correctly declined all 3 unanswerable questions — the corrective loop did not "rescue" a case the baseline got wrong. Don't read this eval as "the agent prevents hallucination the baseline can't"; on this test set, it didn't need to.
- All 3 rewrite-loop activations happened on the 3 adversarial questions, hitting the 2-rewrite cap every time before falling through to generate and correctly refusing. It never misfired into a rewrite loop on an actually-answerable question — but with only 3 adversarial examples, that's a small sample to draw a reliability claim from.
- Cost: the agent uses up to 9 Claude calls per question (grade → rewrite → grade → rewrite → grade → generate → verify → regenerate → reverify, worst case) versus 1 for the baseline. On this corpus that bought a small precision/faithfulness gain; whether that trade is worth it depends entirely on how much a wrong answer costs in the actual use case.

## Design decisions & tradeoffs

- **Reciprocal Rank Fusion, not score normalization.** Dense (cosine-derived) and sparse (BM25) scores live on incompatible scales, and normalizing them well requires calibration. RRF sidesteps that by fusing on *rank* rather than raw score — simpler and more robust, at the cost of discarding the magnitude of how confident either method was.
- **Cross-encoder rerank on the fused shortlist only, not the whole corpus.** A cross-encoder scores the query and passage jointly (more accurate than comparing independently-computed embeddings) but requires one forward pass per candidate, so it only runs over the fused top-N shortlist rather than the full retrieval pool — trading a small chance of missing a good candidate outside that shortlist for tractable latency.
- **Rewrite cap of 2.** Bounds the worst-case cost/latency of the correction loop and guarantees termination. Confirmed empirically: all 3 adversarial questions hit the cap exactly, then fell through to generate anyway and correctly refused rather than looping forever.
- **One regeneration attempt on ungrounded answers, not an unbounded retry loop.** Same reasoning as the rewrite cap — bounded worst-case cost, with a `low_confidence` flag as the honest fallback when the single retry still isn't grounded, rather than silently retrying indefinitely.
- **Claude-as-judge metrics implemented from scratch instead of ragas.** More visible math (see `src/docmind/eval/metrics.py`), at the cost of building and maintaining the judging prompts and structured-output schemas ourselves rather than relying on a maintained library.
- **Docker image provided, not deployed.** The `Dockerfile` builds a self-contained image (models and the Chroma collection baked in at build time) intended for Hugging Face Spaces' Docker SDK — see `README_HF.md`. It hasn't been pushed to a live Space; this project's proof is the local run, screenshots, and demo video, not a hosted URL.

## Known limitations

- The eval corpus is 5 hand-authored PDFs (10 pages total). Nothing here has been validated at real-world corpus scale or against noisy/messy source documents.
- 20 eval questions is a small test set with no statistical significance testing and no repeated sampling — a single run's numbers, not a distribution.
- Faithfulness, answer relevance, and refusal accuracy are all judged by Claude, the same model family generating the answers being judged. There's no independent check on judge calibration.
- No auth on the API. Not hardened for multi-tenant or production use — this is a portfolio/demo project.
- No persistence for conversation history; frontend state is in-memory and lost on refresh.
- Ingestion only handles PDF, and chunking is fixed-size (800 chars / 120 overlap), not content- or structure-aware.
- The SSE stream has no reconnect/retry logic — a dropped connection mid-answer requires resubmitting the question.
- **Guardrails are in place but modest, not production-grade:**
  - `/ask` and `/ask/stream` are rate-limited to 10 requests/hour per IP (`slowapi`), and a configurable daily cap (`DAILY_REQUEST_CAP`, default 200) stops serving new requests once hit, returning 503.
  - Both limits are enforced by a single in-process counter — they reset on restart and don't hold across multiple worker processes or instances. Fine for one demo container, not a substitute for real usage-based billing controls at scale.
  - The per-IP rate limit keys off `request.client.host`; behind a reverse proxy (e.g. Hugging Face Spaces' own proxy layer) that may not reflect the real end-user's IP without `X-Forwarded-For` handling, which isn't implemented here.
  - Question length is capped at 500 characters to limit prompt-stuffing, but there's no other input sanitization or injection defense beyond what the generation prompt itself instructs.
  - Every request that gets past these checks is still a real, billed sequence of Claude API calls (typically 3-9, depending on whether the correction loop fires).

## Setup details

### Eval harness (optional, makes real billed Claude calls)

```
python -m docmind.eval.run_eval --baseline
python -m docmind.eval.run_eval
```

### Environment variables (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | (required) | Claude API access |
| `ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated CORS allowlist |
| `DAILY_REQUEST_CAP` | `200` | Hard stop on total `/ask` + `/ask/stream` requests per day |

## Tech stack

**Backend:** Python 3.12, FastAPI, LangGraph, LangChain, Anthropic Claude (`claude-sonnet-4-6`), ChromaDB, sentence-transformers, rank-bm25, pypdf, pydantic-settings, slowapi.

**Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS v4, Motion (Framer Motion's successor).
