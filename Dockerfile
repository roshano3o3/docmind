# docmind backend -- built for Hugging Face Spaces (Docker SDK).
#
# The image bundles the sample corpus, pre-downloads both local ML models,
# and builds the Chroma collection at BUILD time, so a freshly started
# container serves /health, /eval, and retrieval-backed answers immediately
# with no first-request download or ingestion delay. ANTHROPIC_API_KEY is
# read from the environment at runtime only -- it is never an ARG/ENV here
# and never baked into a layer.

FROM python:3.12-slim

WORKDIR /app

# build-essential covers native-extension builds some deps (e.g. chromadb's
# hnswlib, tokenizers) may need if no prebuilt wheel matches this base image.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src/ ./src/

RUN pip install --no-cache-dir .

# Pre-download the embedding + cross-encoder models at build time, into the
# image's HF cache, so the running container never needs network access to
# Hugging Face Hub on first request.
RUN python -c "\
from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('all-MiniLM-L6-v2'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

# Bundle the sample corpus and build its Chroma collection into the image.
# Ingestion only uses the local embedding model, not Claude, so this step
# needs no ANTHROPIC_API_KEY.
COPY data/documents/ ./data/documents/
RUN python -m docmind.ingestion.pipeline

EXPOSE 7860

CMD ["uvicorn", "docmind.api.main:app", "--host", "0.0.0.0", "--port", "7860"]
