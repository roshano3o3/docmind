# docmind Evaluation Report

## Naive baseline (dense-only, no agent loop) -- 20260822T223236Z

Questions: 20 (17 factual/synthesis, 3 adversarial)

| metric | value |
|---|---|
| retrieval_precision_at_k | 0.400 |
| retrieval_recall_at_k | 1.000 |
| faithfulness | 0.976 |
| answer_relevance | 0.971 |
| refusal_accuracy | 1.000 |

### Per-question breakdown

| id | type | expected | retrieval hit | faithfulness | relevance | refusal ok | rewrites |
|---|---|---|---|---|---|---|---|
| 1 | factual | rag_systems.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 2 | factual | rag_systems.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 3 | factual | rag_systems.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 4 | factual | langgraph_agents.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 5 | factual | langgraph_agents.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 6 | factual | mcp_protocol.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 7 | factual | mcp_protocol.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 8 | factual | vector_databases.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 9 | factual | vector_databases.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 10 | factual | llm_evaluation.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 11 | factual | llm_evaluation.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 12 | factual | mcp_protocol.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 13 | synthesis | vector_databases.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 14 | synthesis | langgraph_agents.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 15 | synthesis | llm_evaluation.pdf p1 | yes | 0.667 | 0.500 | - | 0 |
| 16 | synthesis | mcp_protocol.pdf p1 | yes | 0.923 | 1.000 | - | 0 |
| 17 | synthesis | rag_systems.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 18 | adversarial | n/a | - | n/a | n/a | yes | 0 |
| 19 | adversarial | n/a | - | n/a | n/a | yes | 0 |
| 20 | adversarial | n/a | - | n/a | n/a | yes | 0 |

## Full corrective agent (hybrid + CRAG) -- 20260822T223952Z

Questions: 20 (17 factual/synthesis, 3 adversarial)

| metric | value |
|---|---|
| retrieval_precision_at_k | 0.459 |
| retrieval_recall_at_k | 1.000 |
| faithfulness | 0.982 |
| answer_relevance | 0.994 |
| refusal_accuracy | 1.000 |

### Per-question breakdown

| id | type | expected | retrieval hit | faithfulness | relevance | refusal ok | rewrites |
|---|---|---|---|---|---|---|---|
| 1 | factual | rag_systems.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 2 | factual | rag_systems.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 3 | factual | rag_systems.pdf p2 | yes | 1.000 | 0.900 | - | 0 |
| 4 | factual | langgraph_agents.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 5 | factual | langgraph_agents.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 6 | factual | mcp_protocol.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 7 | factual | mcp_protocol.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 8 | factual | vector_databases.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 9 | factual | vector_databases.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 10 | factual | llm_evaluation.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 11 | factual | llm_evaluation.pdf p2 | yes | 1.000 | 1.000 | - | 0 |
| 12 | factual | mcp_protocol.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 13 | synthesis | vector_databases.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 14 | synthesis | langgraph_agents.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 15 | synthesis | llm_evaluation.pdf p1 | yes | 0.778 | 1.000 | - | 0 |
| 16 | synthesis | mcp_protocol.pdf p1 | yes | 0.917 | 1.000 | - | 0 |
| 17 | synthesis | rag_systems.pdf p1 | yes | 1.000 | 1.000 | - | 0 |
| 18 | adversarial | n/a | - | n/a | n/a | yes | 2 |
| 19 | adversarial | n/a | - | n/a | n/a | yes | 2 |
| 20 | adversarial | n/a | - | n/a | n/a | yes | 2 |

