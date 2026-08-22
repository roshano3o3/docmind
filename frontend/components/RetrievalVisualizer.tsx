"use client";

import { motion, AnimatePresence, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import type { RetrievedChunk } from "@/lib/types";
import { EASE_MECHANICAL } from "@/lib/motion";
import { citationKey } from "@/lib/citations";

type Stage = "dense_score" | "sparse_score" | "fused_score" | "rerank_score";

const STAGES: { key: Stage; label: string }[] = [
  { key: "dense_score", label: "dense" },
  { key: "sparse_score", label: "sparse (BM25)" },
  { key: "fused_score", label: "fused (RRF)" },
  { key: "rerank_score", label: "reranked" },
];

function normalize(chunks: RetrievedChunk[], key: Stage): Map<string, number> {
  const values = chunks.map((c) => c[key]).filter((v): v is number => v !== null);
  const map = new Map<string, number>();
  if (values.length === 0) return map;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min;
  for (const c of chunks) {
    const v = c[key];
    if (v === null) continue;
    map.set(c.chunk_id, range === 0 ? 1 : (v - min) / range);
  }
  return map;
}

interface RetrievalVisualizerProps {
  chunks: RetrievedChunk[];
  highlightedKey: string | null;
  onHoverChunk: (key: string | null) => void;
}

export default function RetrievalVisualizer({ chunks, highlightedKey, onHoverChunk }: RetrievalVisualizerProps) {
  const reduceMotion = useReducedMotion();
  const [stageIndex, setStageIndex] = useState(STAGES.length - 1);

  useEffect(() => {
    if (chunks.length === 0) return;
    if (reduceMotion) {
      setStageIndex(STAGES.length - 1);
      return;
    }
    setStageIndex(0);
    const timers = STAGES.map((_, i) =>
      setTimeout(() => setStageIndex(i), i === 0 ? 0 : i * 750),
    );
    return () => timers.forEach(clearTimeout);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chunks]);

  if (chunks.length === 0) {
    return (
      <div className="font-data text-xs text-text-dim py-8 text-center border border-dashed border-border rounded-lg">
        no retrieval yet -- ask a question
      </div>
    );
  }

  const stage = STAGES[stageIndex];
  const normalized = normalize(chunks, stage.key);
  const sorted = [...chunks].sort((a, b) => {
    const av = a[stage.key];
    const bv = b[stage.key];
    if (av === null) return 1;
    if (bv === null) return -1;
    return bv - av;
  });

  return (
    <div>
      <div className="flex items-center gap-1.5 mb-3">
        {STAGES.map((s, i) => (
          <div key={s.key} className="flex items-center gap-1.5">
            <span
              className={`font-data text-[10px] px-2 py-1 rounded transition-colors duration-200 ${
                i === stageIndex
                  ? "bg-accent/15 text-accent border border-accent/40"
                  : i < stageIndex
                    ? "text-text-dim"
                    : "text-text-dim/50"
              }`}
            >
              {s.label}
            </span>
            {i < STAGES.length - 1 && <span className="text-text-dim text-[10px]">&rarr;</span>}
          </div>
        ))}
      </div>

      <ul className="flex flex-col gap-2">
        <AnimatePresence initial={false}>
          {sorted.map((chunk, rank) => {
            const key = citationKey(chunk.source, chunk.page);
            const isHighlighted = highlightedKey === key;
            const scoreValue = chunk[stage.key];
            const pct = normalized.get(chunk.chunk_id) ?? 0;

            return (
              <motion.li
                key={chunk.chunk_id}
                layout={!reduceMotion}
                transition={{ layout: { duration: 0.45, ease: EASE_MECHANICAL } }}
                onMouseEnter={() => onHoverChunk(key)}
                onMouseLeave={() => onHoverChunk(null)}
                className={`rounded-lg border p-3 cursor-default transition-colors duration-150 ${
                  isHighlighted
                    ? "border-accent bg-panel-raised"
                    : "border-border bg-panel hover:border-border-bright"
                }`}
              >
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-data text-[11px] text-accent">
                    #{rank + 1} [{chunk.source} p{chunk.page}]
                  </span>
                  <span className="font-data text-[10px] text-text-dim">
                    {scoreValue === null ? "n/a" : scoreValue.toFixed(3)}
                  </span>
                </div>

                <div className="h-1 w-full rounded bg-border overflow-hidden mb-2">
                  <motion.div
                    className="h-full bg-accent"
                    initial={false}
                    animate={{ width: `${Math.max(pct * 100, 2)}%` }}
                    transition={{ duration: 0.4, ease: EASE_MECHANICAL }}
                  />
                </div>

                <p className="text-xs text-text-dim leading-relaxed line-clamp-2">{chunk.text}</p>

                <div className="flex gap-2 mt-2 flex-wrap">
                  {STAGES.map((s) => (
                    <span
                      key={s.key}
                      className={`font-data text-[9px] px-1.5 py-0.5 rounded border ${
                        s.key === stage.key
                          ? "border-accent/50 text-accent bg-accent/10"
                          : "border-border text-text-dim"
                      }`}
                    >
                      {s.label}: {chunk[s.key] === null ? "n/a" : chunk[s.key]!.toFixed(3)}
                    </span>
                  ))}
                </div>
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>
    </div>
  );
}
