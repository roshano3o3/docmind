from docmind.retrieval.retriever import Result, hybrid_search, reciprocal_rank_fusion


def test_reciprocal_rank_fusion_combines_and_orders_by_rrf_score():
    dense = [
        Result(text="A", source="a.pdf", page=1, score=0.9, chunk_id="id_a"),
        Result(text="B", source="b.pdf", page=1, score=0.8, chunk_id="id_b"),
        Result(text="C", source="c.pdf", page=1, score=0.7, chunk_id="id_c"),
    ]
    sparse = [
        Result(text="B", source="b.pdf", page=1, score=5.0, chunk_id="id_b"),
        Result(text="D", source="d.pdf", page=1, score=4.0, chunk_id="id_d"),
        Result(text="A", source="a.pdf", page=1, score=3.0, chunk_id="id_a"),
    ]

    fused = reciprocal_rank_fusion(dense, sparse, k=4)

    # id_b is ranked #2 in dense and #1 in sparse -> highest combined RRF score
    assert fused[0].chunk_id == "id_b"

    fused_ids = {r.chunk_id for r in fused}
    assert fused_ids == {"id_a", "id_b", "id_c", "id_d"}
    assert len(fused) == 4

    scores = [r.score for r in fused]
    assert scores == sorted(scores, reverse=True)


def test_hybrid_search_finds_relevant_result_in_sample_corpus():
    results = hybrid_search("what is reciprocal rank fusion", k=5)

    assert len(results) > 0
    assert results[0].source in {"rag_systems.pdf", "vector_databases.pdf"}
