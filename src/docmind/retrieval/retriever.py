"""Hybrid retrieval: dense (Chroma) + sparse (BM25) fused with RRF, then reranked."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from functools import lru_cache

import chromadb
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

from docmind.config import settings

CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RRF_CONSTANT = 60


@dataclass
class Result:
    text: str
    source: str
    page: int
    score: float
    chunk_id: str


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@lru_cache(maxsize=1)
def _get_collection():
    client = chromadb.PersistentClient(path=settings.chroma_path)
    return client.get_or_create_collection("docmind")


@lru_cache(maxsize=1)
def _get_embedding_model() -> SentenceTransformer:
    return SentenceTransformer(settings.embedding_model)


@lru_cache(maxsize=1)
def _get_cross_encoder() -> CrossEncoder:
    return CrossEncoder(CROSS_ENCODER_MODEL)


@lru_cache(maxsize=1)
def _load_corpus() -> tuple[list[str], list[str], list[dict]]:
    """Load every chunk's id/text/metadata from Chroma once per process.

    BM25 needs the full corpus up front to build its index, unlike dense
    search which queries Chroma directly per call, so this is cached
    separately and shared by sparse_search and the BM25 index builder.
    """
    collection = _get_collection()
    data = collection.get(include=["documents", "metadatas"])
    return data["ids"], data["documents"], data["metadatas"]


@lru_cache(maxsize=1)
def _get_bm25_index() -> BM25Okapi:
    _, documents, _ = _load_corpus()
    return BM25Okapi([_tokenize(doc) for doc in documents])


def dense_search(query: str, k: int = 5) -> list[Result]:
    """Embed the query and retrieve the top-k nearest chunks from Chroma."""
    model = _get_embedding_model()
    query_embedding = model.encode([query]).tolist()

    collection = _get_collection()
    response = collection.query(query_embeddings=query_embedding, n_results=k)

    results: list[Result] = []
    for chunk_id, text, metadata, distance in zip(
        response["ids"][0],
        response["documents"][0],
        response["metadatas"][0],
        response["distances"][0],
    ):
        # Chroma returns a distance (lower = more similar); invert to a
        # higher-is-better score so it's comparable in kind to sparse/RRF
        # scores, without assuming a specific distance metric's bounds.
        score = 1.0 / (1.0 + distance)
        results.append(
            Result(
                text=text,
                source=metadata["source"],
                page=metadata["page"],
                score=score,
                chunk_id=chunk_id,
            )
        )
    return results


def sparse_search(query: str, k: int = 5) -> list[Result]:
    """BM25 search over the full corpus, loaded from Chroma once at init."""
    ids, documents, metadatas = _load_corpus()
    bm25 = _get_bm25_index()
    scores = bm25.get_scores(_tokenize(query))

    top_indices = sorted(range(len(documents)), key=lambda i: scores[i], reverse=True)[:k]
    return [
        Result(
            text=documents[i],
            source=metadatas[i]["source"],
            page=metadatas[i]["page"],
            score=float(scores[i]),
            chunk_id=ids[i],
        )
        for i in top_indices
    ]


def reciprocal_rank_fusion(
    dense_results: list[Result],
    sparse_results: list[Result],
    k: int = 5,
    constant: int = RRF_CONSTANT,
) -> list[Result]:
    """Fuse two ranked result lists with Reciprocal Rank Fusion.

    Each result's RRF score is the sum of 1 / (constant + rank) across every
    ranked list it appears in (1-indexed rank), so a chunk ranked highly by
    both dense and sparse search outscores one that only one method liked.
    """
    rrf_scores: dict[str, float] = {}
    by_id: dict[str, Result] = {}

    for ranked_list in (dense_results, sparse_results):
        for rank, result in enumerate(ranked_list, start=1):
            rrf_scores[result.chunk_id] = rrf_scores.get(result.chunk_id, 0.0) + 1.0 / (constant + rank)
            by_id.setdefault(result.chunk_id, result)

    fused_ids = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)[:k]
    return [
        Result(
            text=by_id[cid].text,
            source=by_id[cid].source,
            page=by_id[cid].page,
            score=rrf_scores[cid],
            chunk_id=cid,
        )
        for cid in fused_ids
    ]


def rerank(query: str, results: list[Result]) -> list[Result]:
    """Rescore fused candidates with a cross-encoder and reorder by relevance."""
    if not results:
        return []

    cross_encoder = _get_cross_encoder()
    pairs = [(query, result.text) for result in results]
    scores = cross_encoder.predict(pairs)

    reranked = sorted(zip(results, scores), key=lambda pair: pair[1], reverse=True)
    return [
        Result(
            text=result.text,
            source=result.source,
            page=result.page,
            score=float(score),
            chunk_id=result.chunk_id,
        )
        for result, score in reranked
    ]


def hybrid_search(query: str, k: int = 5) -> list[Result]:
    """Dense + sparse retrieval, fused with RRF, then reranked with a cross-encoder."""
    candidate_pool = max(k * 4, 20)
    dense_results = dense_search(query, k=candidate_pool)
    sparse_results = sparse_search(query, k=candidate_pool)
    fused = reciprocal_rank_fusion(dense_results, sparse_results, k=candidate_pool)
    return rerank(query, fused)[:k]


def hybrid_search_with_scores(query: str, k: int = 5) -> list[dict]:
    """Same pipeline as hybrid_search, but keeps every stage's score per chunk
    (dense, sparse, fused RRF, final rerank) instead of just the final result.

    Intended for observability/UI use (e.g. visualizing how reranking
    reorders candidates) -- hybrid_search stays lean for the agent, which only
    needs the final ranked text.
    """
    candidate_pool = max(k * 4, 20)
    dense_results = dense_search(query, k=candidate_pool)
    sparse_results = sparse_search(query, k=candidate_pool)
    fused = reciprocal_rank_fusion(dense_results, sparse_results, k=candidate_pool)
    reranked = rerank(query, fused)[:k]

    dense_by_id = {r.chunk_id: r.score for r in dense_results}
    sparse_by_id = {r.chunk_id: r.score for r in sparse_results}
    fused_by_id = {r.chunk_id: r.score for r in fused}

    return [
        {
            "chunk_id": r.chunk_id,
            "source": r.source,
            "page": r.page,
            "text": r.text,
            "dense_score": dense_by_id.get(r.chunk_id),
            "sparse_score": sparse_by_id.get(r.chunk_id),
            "fused_score": fused_by_id.get(r.chunk_id),
            "rerank_score": r.score,
        }
        for r in reranked
    ]


def collection_stats() -> dict:
    """Basic Chroma collection stats for health checks: chunk count and distinct source docs."""
    collection = _get_collection()
    data = collection.get(include=["metadatas"])
    sources = {m["source"] for m in data["metadatas"]}
    return {"collection_count": collection.count(), "doc_count": len(sources)}


def _main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print('Usage: python -m docmind.retrieval.retriever "your question"')
        raise SystemExit(1)

    query = sys.argv[1]
    results = hybrid_search(query, k=settings.top_k)

    for rank, result in enumerate(results, start=1):
        print(f"{rank}. [{result.source} p{result.page}] score={result.score:.4f}")
        print(f"   {result.text[:200]}")


if __name__ == "__main__":
    _main()
