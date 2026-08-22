import type { EvalResponse, HealthResponse, StreamEvent } from "./types";

// Base URL of the docmind FastAPI backend. Not a secret -- just tells the
// browser where to fetch from. The Anthropic API key never leaves the server.
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export function streamAgent(
  question: string,
  onEvent: (event: StreamEvent) => void,
  onError?: (error: unknown) => void,
): () => void {
  const url = `${API_BASE}/ask/stream?question=${encodeURIComponent(question)}`;
  const source = new EventSource(url);

  source.onmessage = (message) => {
    try {
      const data = JSON.parse(message.data) as StreamEvent;
      onEvent(data);
      if (data.type === "done") {
        source.close();
      }
    } catch (error) {
      onError?.(error);
    }
  };

  source.onerror = (error) => {
    onError?.(error);
    source.close();
  };

  return () => source.close();
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`health check failed: ${res.status}`);
  return res.json();
}

export async function getEval(): Promise<EvalResponse> {
  const res = await fetch(`${API_BASE}/eval`);
  if (!res.ok) throw new Error(`eval fetch failed: ${res.status}`);
  return res.json();
}
