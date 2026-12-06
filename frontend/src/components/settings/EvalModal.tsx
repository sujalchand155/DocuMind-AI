"use client";

import * as React from "react";
import {
  CheckCircle2,
  FlaskConical,
  Loader2,
  Play,
  Plus,
  Trash2,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { runRetrievalEvaluation } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { EvalResponse, RAGSettings, RetrievalMode } from "@/types/rag";

interface DraftEvalCase {
  id: string;
  query: string;
  keywordsCsv: string;
}

interface EvalModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  settings: RAGSettings;
  selectedDocIds: string[];
  documentCount: number;
}

const DEFAULT_CASES: DraftEvalCase[] = [
  {
    id: "case-1",
    query: "What is the main topic and architecture described in the documents?",
    keywordsCsv: "architecture, retrieval, document",
  },
];

export function EvalModal({
  open,
  onOpenChange,
  settings,
  selectedDocIds,
  documentCount,
}: EvalModalProps) {
  const [cases, setCases] = React.useState<DraftEvalCase[]>(DEFAULT_CASES);
  const [modeOverride, setModeOverride] = React.useState<RetrievalMode | null>(
    null
  );
  const [rerankOverride, setRerankOverride] = React.useState<boolean | null>(
    null
  );
  const [isRunning, setIsRunning] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [report, setReport] = React.useState<EvalResponse | null>(null);

  const mode = modeOverride ?? settings.retrieval_mode;
  const rerank = rerankOverride ?? settings.enable_rerank;

  const addCase = () => {
    setCases((prev) => [
      ...prev,
      { id: `case-${Date.now()}`, query: "", keywordsCsv: "" },
    ]);
  };

  const removeCase = (id: string) => {
    setCases((prev) => (prev.length > 1 ? prev.filter((c) => c.id !== id) : prev));
  };

  const updateCase = (
    id: string,
    field: "query" | "keywordsCsv",
    value: string
  ) => {
    setCases((prev) =>
      prev.map((c) => (c.id === id ? { ...c, [field]: value } : c))
    );
  };

  const handleRun = async () => {
    const validCases = cases
      .map((c) => ({
        query: c.query.trim(),
        expected_keywords: c.keywordsCsv
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        expected_document_ids: [],
      }))
      .filter((c) => c.query.length > 0);

    if (validCases.length === 0) {
      setError("Enter at least one non-empty benchmark query.");
      return;
    }

    setIsRunning(true);
    setError(null);
    try {
      const res = await runRetrievalEvaluation({
        cases: validCases,
        top_k: settings.top_k,
        retrieval_mode: mode,
        enable_rerank: rerank,
        document_ids: selectedDocIds.length > 0 ? selectedDocIds : null,
      });
      setReport(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to run retrieval evaluation."
      );
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Retrieval Evaluation Benchmark"
      description="Measure Hit Rate, Mean Reciprocal Rank (MRR), keyword coverage, and latency on your indexed corpus."
      className="max-w-2xl"
    >
      <div className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
        {/* Strategy controls */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-white/[0.02] p-3">
          <div className="flex items-center gap-2">
            {(["semantic", "hybrid"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setModeOverride(m)}
                className={cn(
                  "rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                  mode === m
                    ? "border-indigo-500/60 bg-indigo-500/15 text-indigo-200"
                    : "border-white/10 text-zinc-400 hover:text-zinc-200"
                )}
              >
                {m === "hybrid" ? "Hybrid (Vector + BM25)" : "Semantic Vector"}
              </button>
            ))}
          </div>

          <label className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer">
            <input
              type="checkbox"
              checked={rerank}
              onChange={(e) => setRerankOverride(e.target.checked)}
              className="h-3.5 w-3.5 accent-indigo-500 cursor-pointer"
            />
            Rerank (top-{settings.top_k})
          </label>
        </div>

        {/* Benchmark cases */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-zinc-300">
              Test Queries ({cases.length})
            </span>
            <Button type="button" variant="outline" size="sm" onClick={addCase}>
              <Plus className="h-3.5 w-3.5" />
              Add Query
            </Button>
          </div>

          {cases.map((c, idx) => (
            <div
              key={c.id}
              className="rounded-xl border border-white/10 bg-[#101422] p-3 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-mono text-indigo-300">
                  Case #{idx + 1}
                </span>
                {cases.length > 1 && (
                  <button
                    type="button"
                    onClick={() => removeCase(c.id)}
                    className="text-zinc-500 hover:text-red-300 cursor-pointer"
                    aria-label="Remove test case"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
              <input
                type="text"
                value={c.query}
                onChange={(e) => updateCase(c.id, "query", e.target.value)}
                placeholder="Enter test query..."
                className="w-full rounded-lg border border-white/10 bg-[#080a12] px-3 py-1.5 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-indigo-500 focus:outline-none"
              />
              <input
                type="text"
                value={c.keywordsCsv}
                onChange={(e) => updateCase(c.id, "keywordsCsv", e.target.value)}
                placeholder="Expected keywords (comma-separated, e.g. chroma, embedding, page)"
                className="w-full rounded-lg border border-white/10 bg-[#080a12] px-3 py-1.5 text-xs text-zinc-300 placeholder:text-zinc-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>
          ))}
        </div>

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-200">
            {error}
          </div>
        )}

        {report && (
          <div className="space-y-3 rounded-xl border border-indigo-500/25 bg-indigo-500/[0.04] p-3.5">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-zinc-100">
                <FlaskConical className="h-3.5 w-3.5 text-indigo-400" />
                Evaluation Report
              </span>
              <Badge variant="default" className="font-mono">
                {report.retrieval_mode}
                {report.reranked ? " + rerank" : ""}
              </Badge>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <div className="rounded-lg border border-white/10 bg-[#080a12] p-2.5">
                <p className="text-[10px] text-zinc-500">Hit Rate</p>
                <p className="mt-0.5 text-sm font-semibold font-mono text-emerald-300">
                  {Math.round(report.hit_rate * 100)}%
                </p>
              </div>
              <div className="rounded-lg border border-white/10 bg-[#080a12] p-2.5">
                <p className="text-[10px] text-zinc-500">MRR</p>
                <p className="mt-0.5 text-sm font-semibold font-mono text-indigo-300">
                  {report.mrr.toFixed(3)}
                </p>
              </div>
              <div className="rounded-lg border border-white/10 bg-[#080a12] p-2.5">
                <p className="text-[10px] text-zinc-500">KW Coverage</p>
                <p className="mt-0.5 text-sm font-semibold font-mono text-blue-300">
                  {Math.round(report.avg_keyword_coverage * 100)}%
                </p>
              </div>
              <div className="rounded-lg border border-white/10 bg-[#080a12] p-2.5">
                <p className="text-[10px] text-zinc-500">Avg Latency</p>
                <p className="mt-0.5 text-sm font-semibold font-mono text-violet-300">
                  {report.avg_retrieval_ms} ms
                </p>
              </div>
            </div>

            <div className="space-y-1.5">
              {report.results.map((r, i) => (
                <div
                  key={`${r.query}-${i}`}
                  className="flex items-center justify-between gap-2 rounded-lg border border-white/5 bg-[#080a12] px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {r.hit ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    ) : (
                      <XCircle className="h-3.5 w-3.5 shrink-0 text-red-400" />
                    )}
                    <span className="truncate text-zinc-200">{r.query}</span>
                  </div>
                  <span className="shrink-0 font-mono text-[11px] text-zinc-400">
                    MRR {r.reciprocal_rank.toFixed(2)} •{" "}
                    {Math.round(r.keyword_coverage * 100)}% kw
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-white/10 pt-3">
          <span className="text-[11px] text-zinc-500">
            {documentCount === 0
              ? "Upload a document first to evaluate."
              : selectedDocIds.length > 0
                ? `Evaluating on ${selectedDocIds.length} scoped doc(s)`
                : `Evaluating across all ${documentCount} doc(s)`}
          </span>
          <Button
            type="button"
            size="sm"
            disabled={isRunning || documentCount === 0}
            onClick={handleRun}
          >
            {isRunning ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Running...
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" />
                Run Benchmark
              </>
            )}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
