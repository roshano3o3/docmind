"use client";

import { useCallback, useRef, useState } from "react";
import ConversationPanel from "@/components/ConversationPanel";
import Header from "@/components/Header";
import PipelineGraph from "@/components/PipelineGraph";
import RetrievalVisualizer from "@/components/RetrievalVisualizer";
import { streamAgent } from "@/lib/api";
import type { Message, NodeEvent, RetrievedChunk } from "@/lib/types";

function makeId(): string {
  return Math.random().toString(36).slice(2);
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [activeNodeEvents, setActiveNodeEvents] = useState<NodeEvent[]>([]);
  const [activeChunks, setActiveChunks] = useState<RetrievedChunk[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const [highlightedKey, setHighlightedKey] = useState<string | null>(null);
  const closeStreamRef = useRef<(() => void) | null>(null);

  const handleSubmit = useCallback((question: string) => {
    const id = makeId();
    const message: Message = { id, question, status: "streaming", nodeEvents: [] };
    setMessages((prev) => [...prev, message]);
    setActiveNodeEvents([]);
    setActiveChunks([]);
    setIsRunning(true);

    closeStreamRef.current?.();

    const close = streamAgent(
      question,
      (event) => {
        if (event.type === "node") {
          setActiveNodeEvents((prev) => [...prev, event]);
          setMessages((prev) =>
            prev.map((m) => (m.id === id ? { ...m, nodeEvents: [...m.nodeEvents, event] } : m)),
          );
        } else {
          setActiveChunks(event.retrieved_chunks);
          setIsRunning(false);
          setMessages((prev) =>
            prev.map((m) => (m.id === id ? { ...m, status: "done", result: event } : m)),
          );
        }
      },
      (error) => {
        setIsRunning(false);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === id && m.status === "streaming"
              ? { ...m, status: "error", error: String(error) }
              : m,
          ),
        );
      },
    );
    closeStreamRef.current = close;
  }, []);

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <Header />
      <main className="flex-1 flex min-h-0">
        <section className="w-[42%] min-w-[360px] border-r border-border flex flex-col min-h-0">
          <ConversationPanel
            messages={messages}
            highlightedKey={highlightedKey}
            onHoverChunk={setHighlightedKey}
            onSubmit={handleSubmit}
            isBusy={isRunning}
          />
        </section>

        <section className="flex-1 min-h-0 flex flex-col p-5 gap-5">
          <div className="shrink-0">
            <h2 className="font-data text-xs text-text-dim mb-2.5 uppercase tracking-wider">
              pipeline
            </h2>
            <PipelineGraph events={activeNodeEvents} isRunning={isRunning} />
          </div>

          <div className="flex-1 min-h-0 flex flex-col">
            <h2 className="font-data text-xs text-text-dim mb-2.5 uppercase tracking-wider shrink-0">
              retrieval
            </h2>
            <div className="flex-1 min-h-0 overflow-y-auto">
              <RetrievalVisualizer
                chunks={activeChunks}
                highlightedKey={highlightedKey}
                onHoverChunk={setHighlightedKey}
              />
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
