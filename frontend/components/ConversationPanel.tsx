"use client";

import { motion, AnimatePresence, useReducedMotion } from "motion/react";
import { useState, type FormEvent } from "react";
import type { Message } from "@/lib/types";
import { parseAnswerCitations } from "@/lib/citations";
import { fadeUp, staggerContainer } from "@/lib/motion";
import CitationChip from "./CitationChip";
import SuggestedQuestions from "./SuggestedQuestions";

interface ConversationPanelProps {
  messages: Message[];
  highlightedKey: string | null;
  onHoverChunk: (key: string | null) => void;
  onSubmit: (question: string) => void;
  isBusy: boolean;
}

const NODE_LABELS: Record<string, string> = {
  retrieve: "retrieving...",
  grade_documents: "grading relevance...",
  rewrite_query: "rewriting query...",
  generate: "generating answer...",
  check_hallucination: "checking grounding...",
};

export default function ConversationPanel({
  messages,
  highlightedKey,
  onHoverChunk,
  onSubmit,
  isBusy,
}: ConversationPanelProps) {
  const [draft, setDraft] = useState("");
  const reduceMotion = useReducedMotion();

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || isBusy) return;
    onSubmit(trimmed);
    setDraft("");
  }

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="flex-1 min-h-0 overflow-y-auto px-5 py-4">
        {messages.length === 0 && (
          <div className="mt-4">
            <div className="font-data text-xs text-text-dim">
              $ ask a question about RAG, LangGraph agents, MCP, vector databases, or LLM evaluation
            </div>
            <SuggestedQuestions onSelect={onSubmit} />
          </div>
        )}

        <motion.div
          variants={reduceMotion ? undefined : staggerContainer(0.08)}
          initial="hidden"
          animate="show"
          className="flex flex-col gap-6"
        >
          <AnimatePresence initial={false}>
            {messages.map((message) => (
              <motion.div
                key={message.id}
                variants={reduceMotion ? undefined : fadeUp}
                initial="hidden"
                animate="show"
                exit={{ opacity: 0 }}
                transition={{ duration: 0.3 }}
              >
                <div className="font-data text-xs text-accent mb-1.5">&gt; {message.question}</div>

                {message.status === "streaming" && (
                  <div className="font-data text-xs text-text-dim flex items-center gap-2">
                    <span className="inline-block h-1.5 w-1.5 rounded-full bg-accent animate-pulse-glow" />
                    {NODE_LABELS[message.nodeEvents[message.nodeEvents.length - 1]?.node ?? ""] ?? "starting..."}
                  </div>
                )}

                {message.status === "error" && (
                  <div className="font-data text-xs text-fail">error: {message.error}</div>
                )}

                {message.status === "done" && message.result && (
                  <div>
                    {message.result.low_confidence && (
                      <span className="inline-block font-data text-[10px] px-2 py-0.5 mb-2 rounded border border-fail/50 bg-fail/10 text-fail">
                        low confidence -- grounding check failed after retry
                      </span>
                    )}
                    <div className="text-[15px] leading-[1.7] text-text whitespace-pre-wrap">
                      {parseAnswerCitations(message.result.answer).map((segment, i) =>
                        segment.type === "text" ? (
                          <span key={i}>{segment.value}</span>
                        ) : (
                          <CitationChip
                            key={i}
                            source={segment.source}
                            page={segment.page}
                            highlightedKey={highlightedKey}
                            onHover={onHoverChunk}
                          />
                        ),
                      )}
                    </div>
                    {message.result.rewrite_count > 0 && (
                      <div className="font-data text-[10px] text-text-dim mt-2">
                        query rewritten {message.result.rewrite_count}x before generating
                      </div>
                    )}
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>
        </motion.div>
      </div>

      <form onSubmit={handleSubmit} className="p-3 shrink-0">
        <div className="flex items-center gap-2 rounded-lg border border-border bg-panel/60 px-3 py-2 transition-colors duration-150 focus-within:border-accent/60">
          <span className="font-data text-accent shrink-0">&gt;</span>
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            disabled={isBusy}
            placeholder={isBusy ? "waiting for response..." : "ask a question..."}
            className="flex-1 min-w-0 bg-transparent font-data text-sm text-text placeholder:text-text-dim outline-none disabled:opacity-50"
          />
          {isBusy && (
            <span className="flex items-center gap-1 shrink-0" aria-hidden="true">
              <span className="h-1 w-1 rounded-full bg-accent animate-pulse-glow [animation-delay:0ms]" />
              <span className="h-1 w-1 rounded-full bg-accent animate-pulse-glow [animation-delay:200ms]" />
              <span className="h-1 w-1 rounded-full bg-accent animate-pulse-glow [animation-delay:400ms]" />
            </span>
          )}
          <button
            type="submit"
            disabled={isBusy || !draft.trim()}
            className="font-data text-xs px-3 py-1.5 rounded border border-border-bright text-text-dim shrink-0 hover:text-accent hover:border-accent hover:bg-accent/5 disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:text-text-dim disabled:hover:border-border-bright disabled:hover:bg-transparent transition-colors duration-150 cursor-pointer"
          >
            send
          </button>
        </div>
      </form>
    </div>
  );
}
