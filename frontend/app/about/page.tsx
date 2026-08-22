"use client";

import { useEffect, useState } from "react";
import { getEval } from "@/lib/api";
import type { EvalResponse, EvalSummary } from "@/lib/types";

const METRIC_ROWS: [string, keyof EvalSummary][] = [
  ["retrieval precision@k", "retrieval_precision_at_k"],
  ["retrieval recall@k", "retrieval_recall_at_k"],
  ["faithfulness", "faithfulness"],
  ["answer relevance", "answer_relevance"],
  ["refusal accuracy", "refusal_accuracy"],
];

function fmt(value: number | null | undefined): string {
  return value == null ? "n/a" : value.toFixed(3);
}

export default function AboutPage() {
  const [data, setData] = useState<EvalResponse | null>(null);

  useEffect(() => {
    getEval()
      .then(setData)
      .catch(() => {});
  }, []);

  const baseline = data?.available ? data.baseline?.summary : undefined;
  const full = data?.available ? data.full?.summary : undefined;

  return (
    <main className="flex-1 overflow-y-auto p-6 max-w-2xl mx-auto w-full">
      <h1 className="font-data text-sm text-text-dim uppercase tracking-wider mb-5">
        how this works
      </h1>

      <section className="mb-7">
        <h2 className="text-sm font-semibold text-text mb-2">Corrective RAG</h2>
        <p className="text-sm text-text-dim leading-relaxed">
          Most RAG pipelines retrieve once and generate -- if retrieval misses, the answer is
          wrong with no recovery path. docmind&apos;s agent grades its own retrieval before
          generating: a relevance judge scores the retrieved chunks, and if they don&apos;t
          actually answer the question, the agent rewrites the query and retrieves again (capped
          at 2 attempts) before falling through to generate anyway. After generating, a second
          judge checks every claim in the answer against the retrieved context and triggers one
          regeneration attempt if anything is unsupported -- surfacing a low-confidence flag if
          it&apos;s still ungrounded after that retry.
        </p>
      </section>

      <section className="mb-7">
        <h2 className="text-sm font-semibold text-text mb-2">Why hybrid retrieval + reranking</h2>
        <p className="text-sm text-text-dim leading-relaxed">
          Dense (embedding) search catches semantic similarity that keyword search misses;
          sparse (BM25) search catches exact terms and rare proper nouns dense embeddings blur
          together. Both ranked lists are combined with Reciprocal Rank Fusion, then a
          cross-encoder reranks the fused candidates by scoring the query and each passage
          jointly -- more accurate than comparing independently-computed vectors, which is why
          it only runs on the smaller fused shortlist rather than the whole corpus.
        </p>
      </section>

      <section>
        <h2 className="text-sm font-semibold text-text mb-2">Eval methodology</h2>
        <p className="text-sm text-text-dim leading-relaxed mb-3">
          20 hand-built questions over the 5 source PDFs (12 factual, 5 cross-document
          synthesis, 3 deliberately unanswerable), scored with metrics implemented from scratch
          -- no ragas -- using Claude as judge for faithfulness, answer relevance, and refusal
          correctness, and plain set-membership for retrieval precision/recall.
        </p>

        {baseline && full ? (
          <div className="font-data text-xs border border-border rounded-lg overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="border-b border-border text-text-dim">
                  <th className="text-left font-normal px-3 py-2">metric</th>
                  <th className="text-right font-normal px-3 py-2">baseline</th>
                  <th className="text-right font-normal px-3 py-2">agent</th>
                </tr>
              </thead>
              <tbody>
                {METRIC_ROWS.map(([label, key]) => (
                  <tr key={key} className="border-b border-border last:border-0">
                    <td className="px-3 py-1.5 text-text-dim">{label}</td>
                    <td className="px-3 py-1.5 text-right text-text-dim">{fmt(baseline[key])}</td>
                    <td className="px-3 py-1.5 text-right text-accent">{fmt(full[key])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="font-data text-xs text-text-dim">loading eval numbers...</div>
        )}

        <p className="font-data text-[10px] text-text-dim mt-3">
          full breakdown at <span className="text-accent">/eval</span>
        </p>
      </section>
    </main>
  );
}
