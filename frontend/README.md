# docmind frontend

Next.js (App Router) + TypeScript + Tailwind CSS v4 + Motion. Visualizes the docmind corrective-RAG agent live: an animated LangGraph pipeline graph, per-chunk retrieval scores (dense/BM25/RRF/rerank) that reorder as the reranker runs, citation-to-chunk hover linking, and a baseline-vs-agent eval comparison page.

See the [root README](../README.md) for the full project writeup, architecture, and setup instructions. Quick start from this directory:

```bash
npm install
npm run dev
```

Requires the backend running at `http://127.0.0.1:8000` (see the root README's "Running locally" section) — set via `NEXT_PUBLIC_API_BASE_URL` in `.env.local` if it's running elsewhere.
