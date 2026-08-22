"use client";

import { motion, useReducedMotion } from "motion/react";
import { fadeUp, staggerContainer, EASE_MECHANICAL } from "@/lib/motion";

interface SuggestedQuestion {
  question: string;
  label: string;
}

// All drawn from the real 5-PDF corpus and known-good test cases from the
// eval harness -- not invented, so each one actually demonstrates what it claims to.
const SUGGESTED: SuggestedQuestion[] = [
  {
    question: "What is corrective RAG and how does it improve retrieval quality?",
    label: "factual -- clean single-pass answer",
  },
  {
    question:
      "Hybrid search combines two different retrieval signals into one score. Name the two signal types, and name the vector database option in the corpus that offers this combination as a single built-in managed feature.",
    label: "cross-document synthesis -- needs 2 source PDFs",
  },
  {
    question: "What is the current price per million input tokens for Claude Sonnet 4.6?",
    label: "unanswerable -- watch it rewrite twice, then refuse",
  },
  {
    question:
      "What does RAGAS measure, and why can faithfulness be estimated without hand-labeled reference answers?",
    label: "about this system's own eval methodology",
  },
];

export default function SuggestedQuestions({ onSelect }: { onSelect: (question: string) => void }) {
  const reduceMotion = useReducedMotion();

  return (
    <motion.div variants={staggerContainer(0.08)} initial="hidden" animate="show" className="mt-6">
      <div className="font-data text-[10px] uppercase tracking-wider text-text-dim mb-2">
        try one of these
      </div>
      <div className="flex flex-col gap-2">
        {SUGGESTED.map((s) => (
          <motion.button
            key={s.question}
            variants={fadeUp}
            whileHover={reduceMotion ? undefined : { y: -2 }}
            whileTap={reduceMotion ? undefined : { y: 0 }}
            transition={{ duration: 0.15, ease: EASE_MECHANICAL }}
            onClick={() => onSelect(s.question)}
            className="text-left rounded-lg border border-border bg-panel px-3 py-2.5 shadow-none hover:border-accent hover:bg-panel-raised hover:shadow-[0_4px_16px_-4px_rgba(0,229,255,0.15)] transition-[border-color,background-color,box-shadow] duration-150 cursor-pointer"
          >
            <div className="text-xs text-text leading-snug">{s.question}</div>
            <div className="font-data text-[9px] text-accent/80 mt-1.5">{s.label}</div>
          </motion.button>
        ))}
      </div>
    </motion.div>
  );
}
