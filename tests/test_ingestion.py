from docmind.ingestion.pipeline import chunk_documents


def test_chunk_documents_splits_and_preserves_metadata():
    long_text = "Lorem ipsum dolor sit amet. " * 100  # long enough to force >1 chunk

    docs = [{"text": long_text, "metadata": {"source": "fake.pdf", "page": 1}}]

    chunks = chunk_documents(docs)

    assert len(chunks) > 1

    seen_ids = set()
    for chunk in chunks:
        assert chunk["metadata"]["source"] == "fake.pdf"
        assert chunk["metadata"]["page"] == 1
        assert chunk["chunk_id"]
        seen_ids.add(chunk["chunk_id"])

    # chunk_ids must be stable/unique per chunk
    assert len(seen_ids) == len(chunks)

    # overlap: some trailing slice of chunk 0 should reappear at the start of chunk 1
    tail = chunks[0]["text"][-40:]
    overlap_found = any(tail[-length:] in chunks[1]["text"] for length in range(40, 5, -5))
    assert overlap_found
