"use client";

import { motion, useReducedMotion } from "motion/react";
import type { EvalSummary } from "@/lib/types";
import { useCountUp } from "@/hooks/useCountUp";
import { EASE_MECHANICAL, staggerContainer, fadeUp } from "@/lib/motion";

const METRICS: { key: keyof EvalSummary; label: string }[] = [
  { key: "retrieval_precision_at_k", label: "retrieval precision@k" },
  { key: "retrieval_recall_at_k", label: "retrieval recall@k" },
  { key: "faithfulness", label: "faithfulness" },
  { key: "answer_relevance", label: "answer relevance" },
  { key: "refusal_accuracy", label: "refusal accuracy" },
];

function MetricRow({
  label,
  baseline,
  full,
  reduceMotion,
}: {
  label: string;
  baseline: number | null;
  full: number | null;
  reduceMotion: boolean;
}) {
  const baselineValue = useCountUp(baseline, 900, reduceMotion);
  const fullValue = useCountUp(full, 900, reduceMotion);
  const delta = baseline !== null && full !== null ? full - baseline : null;
  const deltaValue = useCountUp(delta !== null ? Math.abs(delta) : null, 900, reduceMotion);

  return (
    <motion.div variants={reduceMotion ? undefined : fadeUp} className="mb-5">
      <div className="flex items-center justify-between mb-1.5">
        <span className="font-data text-xs text-text">{label}</span>
        {delta !== null && (
          <span
            className={`font-data text-xs ${delta >= 0 ? "text-accent" : "text-fail"}`}
          >
            {delta >= 0 ? "+" : "-"}
            {(deltaValue ?? 0).toFixed(3)}
          </span>
        )}
      </div>

      <div className="flex flex-col gap-1.5">
        <BarRow label="baseline" value={baselineValue} color="var(--color-text-dim)" />
        <BarRow label="agent" value={fullValue} color="var(--color-accent)" />
      </div>
    </motion.div>
  );
}

function BarRow({ label, value, color }: { label: string; value: number | null; color: string }) {
  const pct = value === null ? 0 : Math.max(value * 100, value === 0 ? 0 : 1);
  return (
    <div className="flex items-center gap-2">
      <span className="font-data text-[10px] text-text-dim w-14 shrink-0">{label}</span>
      <div className="flex-1 h-2 rounded bg-border overflow-hidden">
        <motion.div
          className="h-full"
          style={{ backgroundColor: color }}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.9, ease: EASE_MECHANICAL }}
        />
      </div>
      <span className="font-data text-[10px] text-text-dim w-12 text-right shrink-0">
        {value === null ? "n/a" : value.toFixed(3)}
      </span>
    </div>
  );
}

interface EvalComparisonProps {
  baseline: EvalSummary;
  full: EvalSummary;
}

export default function EvalComparison({ baseline, full }: EvalComparisonProps) {
  const reduceMotion = useReducedMotion() ?? false;

  return (
    <motion.div
      variants={reduceMotion ? undefined : staggerContainer(0.1)}
      initial="hidden"
      animate="show"
    >
      {METRICS.map((m) => (
        <MetricRow
          key={m.key}
          label={m.label}
          baseline={baseline[m.key] as number | null}
          full={full[m.key] as number | null}
          reduceMotion={reduceMotion}
        />
      ))}
    </motion.div>
  );
}
