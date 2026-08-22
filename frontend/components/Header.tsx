"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { getEval, getHealth } from "@/lib/api";
import type { EvalResponse, HealthResponse } from "@/lib/types";
import { fadeUp, staggerContainer } from "@/lib/motion";

function StatChip({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col items-start border border-border rounded-lg px-3.5 py-2 bg-panel/60 min-w-[128px]">
      <span className="font-data text-[9px] uppercase tracking-wider text-text-dim/80">{label}</span>
      <span className="font-data text-2xl font-medium text-accent leading-tight tabular-nums">
        {value}
      </span>
    </div>
  );
}

export default function Header() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [evalData, setEvalData] = useState<EvalResponse | null>(null);

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() => {});
    getEval()
      .then(setEvalData)
      .catch(() => {});
  }, []);

  const faithfulness = evalData?.available ? evalData.full?.summary.faithfulness : null;

  return (
    <motion.div
      variants={staggerContainer(0.08)}
      initial="hidden"
      animate="show"
      className="px-5 pt-4 pb-3.5 border-b border-border shrink-0"
    >
      <motion.div variants={fadeUp}>
        <h1 className="font-data text-sm text-text-dim tracking-wide uppercase">
          Doc<span className="text-accent">Mind</span>
        </h1>
        <p className="text-sm text-text-dim leading-relaxed max-w-lg mt-1">
          Self-correcting agentic RAG — grades its own retrieval, rewrites failed queries, and
          verifies every claim against source.
        </p>
      </motion.div>

      <motion.div variants={fadeUp} className="flex gap-2 mt-3 flex-wrap">
        <StatChip label="documents indexed" value={health ? String(health.doc_count) : "--"} />
        <StatChip label="chunks" value={health ? String(health.collection_count) : "--"} />
        <StatChip
          label="faithfulness"
          value={faithfulness != null ? faithfulness.toFixed(3) : "--"}
        />
      </motion.div>
    </motion.div>
  );
}
