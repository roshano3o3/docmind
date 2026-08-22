export interface RetrievedChunk {
  chunk_id: string;
  source: string;
  page: number;
  text: string;
  dense_score: number | null;
  sparse_score: number | null;
  fused_score: number | null;
  rerank_score: number | null;
}

export type NodeName =
  | "retrieve"
  | "grade_documents"
  | "rewrite_query"
  | "generate"
  | "check_hallucination";

export interface NodeEvent {
  type: "node";
  node: NodeName;
  grade_relevant?: boolean;
  rewrite_count?: number;
  hallucination_ok?: boolean;
}

export interface DoneEvent {
  type: "done";
  answer: string;
  citations: string[];
  low_confidence: boolean;
  rewrite_count: number;
  trace: string[];
  retrieved_chunks: RetrievedChunk[];
}

export type StreamEvent = NodeEvent | DoneEvent;

export interface Message {
  id: string;
  question: string;
  status: "streaming" | "done" | "error";
  nodeEvents: NodeEvent[];
  result?: DoneEvent;
  error?: string;
}

export interface HealthResponse {
  status: string;
  collection_count: number;
  doc_count: number;
}

export interface EvalSummary {
  n_questions: number;
  n_factual_and_synthesis: number;
  n_adversarial: number;
  retrieval_precision_at_k: number | null;
  retrieval_recall_at_k: number | null;
  faithfulness: number | null;
  answer_relevance: number | null;
  refusal_accuracy: number | null;
}

export interface EvalRun {
  timestamp: string;
  summary: EvalSummary;
}

export interface EvalResponse {
  available: boolean;
  baseline?: EvalRun;
  full?: EvalRun;
}
