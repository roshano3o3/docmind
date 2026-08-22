"""Ingestion pipeline: load PDFs, chunk text, embed and store in ChromaDB."""

from __future__ import annotations

import hashlib
from pathlib import Path

import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

from docmind.config import settings


def load_documents(folder: str) -> list[dict]:
    """Read every PDF in `folder` and return one entry per page."""
    docs: list[dict] = []
    for pdf_path in sorted(Path(folder).glob("*.pdf")):
        reader = PdfReader(str(pdf_path))
        for page_number, page in enumerate(reader.pages, start=1):
            docs.append(
                {
                    "text": page.extract_text() or "",
                    "metadata": {"source": pdf_path.name, "page": page_number},
                }
            )
    return docs


def chunk_documents(docs: list[dict]) -> list[dict]:
    """Split page-level documents into overlapping chunks, preserving metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    chunks: list[dict] = []
    for doc in docs:
        source = doc["metadata"]["source"]
        page = doc["metadata"]["page"]
        for chunk_index, piece in enumerate(splitter.split_text(doc["text"])):
            # Stable id: same source/page/position always hashes to the same
            # id, so re-ingesting the same document upserts in place instead
            # of duplicating rows in the collection.
            chunk_id = hashlib.sha256(
                f"{source}:{page}:{chunk_index}".encode()
            ).hexdigest()[:16]
            chunks.append(
                {
                    "text": piece,
                    "metadata": {"source": source, "page": page},
                    "chunk_id": chunk_id,
                }
            )
    return chunks


def embed_and_store(chunks: list[dict]) -> None:
    """Embed chunk text and upsert into the persistent Chroma collection."""
    if not chunks:
        return

    model = SentenceTransformer(settings.embedding_model)
    embeddings = model.encode([c["text"] for c in chunks]).tolist()

    client = chromadb.PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection("docmind")
    collection.upsert(
        ids=[c["chunk_id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        embeddings=embeddings,
        metadatas=[c["metadata"] for c in chunks],
    )


def _main() -> None:
    folder = "data/documents"
    docs = load_documents(folder)
    files = {d["metadata"]["source"] for d in docs}
    chunks = chunk_documents(docs)
    embed_and_store(chunks)

    client = chromadb.PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection("docmind")

    print(f"Files processed: {len(files)}")
    print(f"Pages: {len(docs)}")
    print(f"Chunks created: {len(chunks)}")
    print(f"Collection count: {collection.count()}")


if __name__ == "__main__":
    _main()
