"use client";

import { useEffect, useState } from "react";
import { getEval } from "@/lib/api";
import type { EvalResponse } from "@/lib/types";
import EvalComparison from "@/components/EvalComparison";

export default function EvalPage() {
  const [data, setData] = useState<EvalResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getEval()
      .then(setData)
      .catch((e) => setError(String(e)));
  }, []);

  return (
    <main className="flex-1 overflow-y-auto p-6 max-w-2xl mx-auto w-full">
      <h1 className="font-data text-sm text-text-dim uppercase tracking-wider mb-1">
        evaluation
      </h1>
      <p className="text-sm text-text-dim mb-6">
        naive dense-only baseline vs. the full corrective hybrid agent, over the 20-question
        hand-built test set.
      </p>

      {error && <div className="font-data text-xs text-fail">error: {error}</div>}

      {data && !data.available && (
        <div className="font-data text-xs text-text-dim">
          no eval results found yet -- run `python -m docmind.eval.run_eval --baseline` and
          `python -m docmind.eval.run_eval`.
        </div>
      )}

      {data?.available && data.baseline && data.full && (
        <div>
          <EvalComparison baseline={data.baseline.summary} full={data.full.summary} />
          <div className="font-data text-[10px] text-text-dim mt-2 pt-4 border-t border-border">
            baseline run: {data.baseline.timestamp} &middot; agent run: {data.full.timestamp}
          </div>
        </div>
      )}
    </main>
  );
}
