"""Throwaway generator for a small, factual sample corpus.

Writes 5 multi-page PDFs of real (non-lorem-ipsum) prose into data/documents/,
covering RAG, LangGraph agents, MCP, vector databases, and LLM evaluation.
The statements are written to be precise and self-consistent so they can
later serve as ground truth for a retrieval/eval harness.

Usage:
    python scripts/make_sample_pdfs.py
"""

# ruff: noqa: ISC004 -- paragraphs below are intentionally long implicit
# string concatenations; wrapping each in parens would hurt readability
# for no benefit in a one-off content script.

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "documents"

DOCUMENTS: dict[str, tuple[str, list[str]]] = {
    "rag_systems.pdf": (
        "Retrieval-Augmented Generation",
        [
            "Retrieval-Augmented Generation, or RAG, is an architecture that "
            "pairs a retriever with a generator large language model so that "
            "responses are grounded in external documents fetched at inference "
            "time, rather than relying only on knowledge baked into the "
            "model's weights during training. This reduces hallucination on "
            "facts the model was never trained on and lets a system stay "
            "current as source documents change, without any retraining or "
            "fine-tuning of the underlying LLM.",
            "The first stage of most RAG pipelines is chunking: source "
            "documents are split into smaller passages, commonly in the "
            "range of 500 to 1000 characters, so that each passage fits "
            "comfortably within an embedding model's input window and is "
            "granular enough to be retrieved independently. Chunks are "
            "usually created with some overlap between consecutive pieces, "
            "often 10 to 20 percent of the chunk size, so that a sentence or "
            "idea sitting on a chunk boundary is not split apart and lost "
            "from both neighboring chunks.",
            "Embeddings are the numeric representation used for retrieval: a "
            "chunk of text is passed through an embedding model and converted "
            "into a fixed-length dense vector, such as 384 dimensions for "
            "sentence-transformers' all-MiniLM-L6-v2 or 1536 dimensions for "
            "OpenAI's text-embedding-3-small. Two passages that are "
            "semantically similar, even if they share few exact words, will "
            "map to vectors that are close together under a distance metric "
            "such as cosine similarity.",
            "Dense retrieval, built on embeddings and approximate nearest "
            "neighbor search, is good at matching meaning rather than exact "
            "wording, which helps with paraphrased questions. Sparse "
            "retrieval methods such as BM25 or TF-IDF instead score passages "
            "by exact term overlap and term frequency statistics, and they "
            "often outperform dense retrieval on rare proper nouns, product "
            "codes, or exact-phrase queries that embeddings can blur "
            "together. Hybrid search combines both a dense score and a "
            "sparse score for each candidate passage, and in practice this "
            "combination frequently retrieves a better candidate set than "
            "either method alone.",
            "Reranking is typically a second retrieval stage: after an "
            "initial retriever returns a wider candidate set, for example "
            "the top 20 to 100 passages, a reranker such as a cross-encoder "
            "model scores each query-passage pair jointly, attending to both "
            "texts at once instead of comparing two independently computed "
            "vectors. Because this joint scoring is more accurate but much "
            "more expensive per pair, rerankers are applied only to that "
            "smaller candidate set to reorder it before the top 3 to 5 "
            "passages are handed to the generator.",
            "Several failure modes recur across RAG systems. A retrieval "
            "miss occurs when the relevant passage exists in the corpus but "
            "is never returned, often because the embedding model does not "
            "capture the specific terminology of the query. Context "
            "fragmentation happens when a chunk boundary cuts an answer in "
            "half, so neither retrieved chunk contains the complete fact. "
            "The lost-in-the-middle effect describes how generator models "
            "tend to under-weight information placed in the middle of a long "
            "prompt, favoring content near the beginning or end. A stale "
            "index arises when source documents are updated but the vector "
            "store still holds embeddings of the old text. Over-retrieval, "
            "passing too many marginally relevant chunks to the generator, "
            "can dilute or distract from the one chunk that actually answers "
            "the question.",
            "Because these failure modes occur at different stages of the "
            "pipeline, diagnosing a bad RAG answer usually means checking "
            "each stage in order: was the right passage even retrieved, was "
            "it ranked highly enough to make the final context, and did the "
            "generator actually use it faithfully once it was present.",
            "In production, tuning chunk size and overlap is often the "
            "single highest-leverage change to a RAG system: chunks that "
            "are too large drag in irrelevant context and waste the "
            "model's limited context window, while chunks that are too "
            "small strip away the surrounding context a passage needs to "
            "be understood, hurting both retrieval scoring and generation "
            "quality.",
            "Latency budgets also shape design: embedding the query, "
            "running an approximate nearest neighbor search, optionally "
            "reranking, and then a full LLM generation call each add time, "
            "so production RAG systems commonly cache embeddings for "
            "static documents and cap the number of chunks sent to the "
            "reranker to keep end-to-end response time acceptable.",
        ],
    ),
    "langgraph_agents.pdf": (
        "LangGraph Agents and State Graphs",
        [
            "An LLM agent loop follows a perceive-reason-act cycle: the "
            "agent observes the current state, an LLM decides on an action "
            "such as calling a tool, producing a final answer, or continuing "
            "to reason, that action is executed, and the resulting "
            "observation is fed back into the next reasoning step. This "
            "cycle repeats until a stopping condition is met, such as "
            "reaching a goal, hitting a maximum step count, or the model "
            "explicitly emitting a terminate action.",
            "LangGraph models this loop as a state graph rather than a fixed "
            "sequence: nodes are functions or LLM calls, edges are "
            "transitions between them, and a single typed state object is "
            "threaded through and updated at each node. Crucially, edges can "
            "be conditional on the current state, so the graph can branch "
            "to different nodes, loop back to a node it already visited, or "
            "terminate, all decided at runtime rather than fixed in advance.",
            "This is the key difference from a linear chain, such as "
            "LangChain's original sequential chain abstraction: a chain runs "
            "a fixed list of steps exactly once, in a fixed order, with no "
            "way to revisit an earlier step or decide dynamically how many "
            "times to iterate. A state graph makes cycles a first-class "
            "primitive, so an agent can, for example, retrieve, grade the "
            "result, rewrite its query, and retrieve again, repeating that "
            "loop an arbitrary number of times until a quality condition is "
            "satisfied.",
            "Tool calling is the mechanism that lets an agent act on the "
            "world instead of only producing text: the LLM emits a "
            "structured call consisting of a tool name and JSON arguments, "
            "the runtime looks up and executes the matching registered "
            "tool function, and the tool's return value is appended back "
            "into the model's context as an observation before the next "
            "reasoning step. This is what allows an agent to search the "
            "web, query a database, or run code as part of its reasoning, "
            "rather than only generating language.",
            "Corrective RAG, or CRAG, extends plain retrieval with a "
            "self-correction step: after the initial retrieval, a "
            "lightweight grader, which may itself be an LLM call, scores "
            "each retrieved document as correct, ambiguous, or incorrect "
            "relative to the query. On an ambiguous or incorrect grade, the "
            "system triggers a corrective action, commonly rewriting the "
            "query and falling back to a web search, before generation "
            "proceeds. Only documents judged correct, or the corrected "
            "replacement context, are passed to the generator.",
            "This is a meaningful contrast with vanilla RAG, which passes "
            "whatever the top-k retriever returns straight to the generator "
            "regardless of whether that content actually answers the "
            "question. Corrective RAG trades additional latency and LLM "
            "calls for a self-checking step intended to catch a bad "
            "retrieval before it reaches the final answer.",
            "LangGraph also supports checkpointing the state at every node, "
            "which persists a snapshot of the graph's progress. This "
            "enables pausing a run for a human-in-the-loop approval step "
            "before a sensitive tool call, resuming a long-running agent "
            "after a crash, and time-travel debugging, where a developer "
            "can replay execution from any earlier checkpoint rather than "
            "only from the very start of the run.",
            "A common concrete state graph for retrieval is retrieve, "
            "grade, then either generate or rewrite the query and retrieve "
            "again. The grade node's conditional edge is the only thing "
            "deciding whether the graph proceeds to generation or loops "
            "back for another retrieval attempt, and the shared state "
            "object threaded through every node typically carries the "
            "original question, the current retrieved documents, and a "
            "rewritten query if one was produced.",
            "Because every node reads and writes the same shared state "
            "object, a LangGraph agent can also maintain memory across "
            "tool calls within a single run, for example accumulating a "
            "list of documents already tried so it does not re-fetch the "
            "same failed source on a later loop iteration.",
        ],
    ),
    "mcp_protocol.pdf": (
        "The Model Context Protocol",
        [
            "The Model Context Protocol, or MCP, is an open protocol, "
            "originally released by Anthropic in November 2024, that "
            "standardizes how AI applications connect to external data "
            "sources and tools. Before MCP, connecting an assistant to a "
            "new system such as a codebase, a database, or a project "
            "tracker meant writing bespoke, one-off integration code for "
            "that specific pairing of application and data source.",
            "MCP uses a client and server model: an MCP host, which is the "
            "AI application itself, runs one or more MCP clients, and each "
            "client maintains a one-to-one connection to a single MCP "
            "server. Messages between a client and server are exchanged as "
            "JSON-RPC 2.0 requests and responses, which gives the protocol "
            "a consistent, language-agnostic message format regardless of "
            "what the server is wrapping.",
            "A server exposes its capabilities in three categories: "
            "resources, which are data the model can read, such as a file "
            "or a database record; tools, which are functions the model can "
            "invoke to take an action or fetch computed data; and prompts, "
            "which are reusable, parameterized prompt templates that a "
            "client can surface to the user or the model.",
            "MCP is transport-agnostic at the protocol level but defines "
            "two standard transports in practice: stdio, used for a server "
            "running as a local subprocess on the same machine as the "
            "client, and streamable HTTP, used for a server running "
            "remotely and reached over the network.",
            "Tool discovery in MCP is dynamic rather than hardcoded: a "
            "client calls a standard list_tools method against a connected "
            "server and receives back, at runtime, the names, natural "
            "language descriptions, and JSON Schema input definitions for "
            "every tool that server exposes. This means a model can decide "
            "which tool to call and how to structure its arguments without "
            "that specific tool having been known about when the client "
            "application was built.",
            "MCP exists to turn an N-by-M integration problem into an "
            "N-plus-M one. Without a shared protocol, every AI application "
            "needs a custom integration for every data source it wants to "
            "support, and every data source provider needs a custom "
            "integration for every AI application that wants to use it. "
            "With MCP, a data source provider builds one MCP server, and "
            "any MCP-compatible client application can use it without "
            "further custom integration work on either side.",
            "The protocol also specifies a consent-oriented security model: "
            "a server is not given access to the full conversation between "
            "the user and the model, only to the specific requests the "
            "client sends it, and clients are expected to obtain explicit "
            "user consent before invoking a tool or sharing resource data "
            "with the model, keeping a human in the loop over data access "
            "and side-effecting actions.",
            "A typical MCP session begins with an initialization handshake, "
            "where the client and server exchange protocol version numbers "
            "and declare which capabilities, such as resources, tools, "
            "prompts, or sampling, they each support, before any tool calls "
            "or resource reads are allowed to proceed.",
            "Because tool definitions are described with JSON Schema at "
            "discovery time, an MCP client can validate a model's proposed "
            "tool call arguments against that schema before executing it, "
            "catching malformed calls, missing required fields, or wrong "
            "types, without the server needing to implement its own "
            "bespoke validation for every client.",
            "Beyond resources and tools, MCP also defines an optional "
            "sampling capability that inverts the usual direction of "
            "control: a server can ask the connected client to run an LLM "
            "completion on its behalf, with the client still mediating "
            "model access and cost, which lets a server request "
            "model-assisted behavior without needing its own direct API "
            "key or billing relationship with a model provider.",
            "Because resources, tools, and prompts are all declared "
            "through the same discovery mechanism, adding a new capability "
            "to a server does not require any change on the client side: "
            "the next time the client lists what the server offers, the "
            "new capability simply appears, which is what lets MCP "
            "clients and servers evolve independently of one another.",
        ],
    ),
    "vector_databases.pdf": (
        "Vector Databases",
        [
            "An embedding is a fixed-length numeric vector that represents "
            "the semantic content of a piece of text, an image, or audio, "
            "produced by passing that input through a trained encoder "
            "model. Common embedding dimensionalities include 384 for "
            "sentence-transformers' all-MiniLM-L6-v2, 768 for many "
            "BERT-based encoders, and 1536 for OpenAI's "
            "text-embedding-3-small, with higher dimensional embeddings "
            "generally capturing more nuance at the cost of more storage "
            "and slower search.",
            "Cosine similarity measures the cosine of the angle between two "
            "vectors, which for normalized embeddings ranges from -1 to 1 "
            "and in practice for text embeddings is usually a positive "
            "value closer to 1 for related passages. It is preferred over "
            "raw Euclidean distance for text embeddings because it is "
            "invariant to vector magnitude, so it compares the direction, "
            "meaning, of two embeddings rather than being skewed by how "
            "long or short the source text was.",
            "Searching for the nearest vectors to a query by brute force "
            "requires comparing the query against every stored vector, "
            "which scales linearly with the size of the collection and "
            "becomes slow at large scale. HNSW, short for Hierarchical "
            "Navigable Small World, is an approximate nearest neighbor "
            "index that instead builds multiple stacked layers of "
            "proximity graphs: higher layers have fewer nodes and "
            "longer-range links used for coarse, fast navigation across the "
            "space, while the base layer has dense, short-range links used "
            "for fine-grained search near the target. This structure trades "
            "a small amount of recall for a large gain in speed, typically "
            "achieving roughly logarithmic rather than linear search time.",
            "ChromaDB is an open-source vector database that is embedded by "
            "default, meaning it can run in-process within an application "
            "with its index persisted to local disk, which is how it is "
            "used in this project at the data/chroma path. It can also be "
            "deployed as a standalone client-server service, and it stores "
            "embeddings, the original document text, and arbitrary metadata "
            "together inside named collections.",
            "pgvector is a PostgreSQL extension that adds a native vector "
            "column type along with approximate nearest neighbor indexing "
            "methods, specifically IVFFlat and HNSW, directly inside "
            "Postgres. This lets a team run similarity search on embeddings "
            "in the same database as their relational data, reusing "
            "existing transactional guarantees, backups, and access "
            "controls instead of operating a separate, dedicated vector "
            "store.",
            "Azure AI Search is a managed Microsoft Azure service that "
            "supports vector search natively alongside traditional keyword, "
            "BM25-based, search and a semantic ranking layer, all within a "
            "single index definition. This makes hybrid retrieval, "
            "combining dense vector scores with sparse keyword scores, a "
            "built-in, managed feature rather than something an application "
            "team has to implement and operate itself.",
            "Choosing among these options is largely a question of "
            "operational fit rather than raw capability: ChromaDB favors "
            "fast local prototyping with minimal setup and no separate "
            "infrastructure, pgvector favors teams that already operate "
            "Postgres and want one system of record for both relational and "
            "vector data, and Azure AI Search favors teams that want a "
            "managed, horizontally scaled service with built-in hybrid "
            "search and enterprise-grade access controls out of the box.",
            "Most ANN indexes, HNSW included, expose tunable parameters "
            "that trade recall for speed and memory: increasing the number "
            "of graph connections per node or the search-time candidate "
            "list size raises recall at the cost of slower queries and a "
            "larger index, so this is typically tuned empirically against "
            "a held-out set of query and relevant-document pairs.",
            "Metadata filtering, restricting a similarity search to only "
            "vectors matching a filter such as a specific source document "
            "or date range, is supported by ChromaDB, pgvector, and Azure "
            "AI Search alike, and is commonly used to scope retrieval to a "
            "single tenant or document collection in a multi-tenant "
            "application.",
        ],
    ),
    "llm_evaluation.pdf": (
        "Evaluating LLM and RAG Systems",
        [
            "RAG and agent systems tend to fail silently: an answer that is "
            "wrong, unsupported by the retrieved context, or based on a "
            "missed retrieval can be just as fluent and confident-sounding "
            "as a correct one. Without a systematic evaluation harness, a "
            "regression, for example a chunking change that quietly "
            "degrades retrieval quality, can ship and go unnoticed until a "
            "user reports a bad answer.",
            "Faithfulness measures whether every claim made in a generated "
            "answer is actually supported by the retrieved context that was "
            "given to the model. It is typically computed by decomposing "
            "the generated answer into individual statements and checking "
            "each statement against the source context, often using an LLM "
            "as the judge. A low faithfulness score indicates hallucination "
            "even in cases where the correct supporting passage was "
            "successfully retrieved.",
            "Answer relevance measures how directly the generated answer "
            "addresses the original question, independent of whether the "
            "answer is grounded in the retrieved context. One common way to "
            "estimate it is to generate several synthetic questions that "
            "the produced answer would plausibly be answering, embed them, "
            "and measure their similarity back to the embedding of the "
            "original question; a low similarity suggests the answer "
            "drifted off topic.",
            "Retrieval quality is commonly assessed with precision and "
            "recall at a cutoff k. Precision at k measures what fraction of "
            "the top-k retrieved passages are actually relevant to the "
            "question, while recall at k measures what fraction of all the "
            "relevant passages in the whole corpus were captured within "
            "that top-k result. As k increases, recall tends to rise, since "
            "more of the corpus is being considered, while precision "
            "typically falls, since more irrelevant passages get pulled in "
            "along with the relevant ones.",
            "RAGAS is an open-source evaluation framework purpose-built for "
            "RAG pipelines. It computes metrics including faithfulness, "
            "answer relevance, context precision, and context recall, "
            "largely by using an LLM as an automated judge rather than "
            "requiring a human to score every output. Context precision and "
            "context recall benefit from having reference, ground-truth "
            "answers available for comparison, while faithfulness and "
            "answer relevance can be estimated without hand-labeled "
            "references at all.",
            "In practice, an evaluation harness works best as a fixed "
            "regression suite: a stable set of question and ground-truth "
            "answer pairs is run against the pipeline every time the "
            "ingestion logic, the retrieval configuration, or the "
            "generation prompt changes, exactly the same way a unit test "
            "suite is rerun after a code change, so that a drop in "
            "faithfulness, relevance, precision, or recall is caught before "
            "it reaches users rather than after.",
            "Context precision and context recall specifically evaluate "
            "the retrieval stage in isolation from generation: context "
            "precision checks whether the retrieved passages that are "
            "actually relevant are ranked near the top of the returned "
            "list, while context recall checks whether the retrieved set, "
            "taken as a whole, contains everything needed to construct the "
            "reference answer.",
            "Because LLM-as-judge metrics like faithfulness and answer "
            "relevance are themselves produced by a model, teams typically "
            "validate the judge occasionally against a small set of "
            "human-labeled examples, to confirm the automated scores are "
            "still tracking human judgment before trusting them as the "
            "primary regression signal.",
            "A useful golden dataset for a RAG regression suite pairs each "
            "question with both a reference answer and the specific "
            "source passages that answer should come from, so that "
            "retrieval metrics and generation metrics can be scored "
            "separately: a system can retrieve the right passage but "
            "still generate a poor answer from it, or generate a "
            "plausible-sounding answer despite retrieving the wrong "
            "passage, and only measuring both stages separately reveals "
            "which one actually regressed.",
            "Cost and latency are usually tracked alongside quality "
            "metrics rather than as an afterthought, since a change that "
            "improves faithfulness by adding a reranking pass or a second "
            "LLM verification call also adds real, measurable latency and "
            "token cost per query, and that tradeoff needs to be visible "
            "in the same evaluation report rather than discovered later "
            "in production.",
        ],
    ),
}


def build_pdf(title: str, paragraphs: list[str]) -> FPDF:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 10, title)
    pdf.ln(4)

    pdf.set_font("Helvetica", "", 11)
    for paragraph in paragraphs:
        pdf.multi_cell(0, 6, paragraph)
        pdf.ln(4)

    return pdf


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for filename, (title, paragraphs) in DOCUMENTS.items():
        pdf = build_pdf(title, paragraphs)
        out_path = OUTPUT_DIR / filename
        pdf.output(str(out_path))
        print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
