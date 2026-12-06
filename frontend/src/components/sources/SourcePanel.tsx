"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { BookOpen, FileText, Hash, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { RetrievalTrace, SourceChunk } from "@/types/rag";

interface SourcePanelProps {
  sources: SourceChunk[];
  trace: RetrievalTrace | null;
  highlightedSourceIndex: number | null;
  onCloseMobile?: () => void;
}

export function SourcePanel({
  sources,
  trace,
  highlightedSourceIndex,
  onCloseMobile,
}: SourcePanelProps) {
  const listRef = React.useRef<HTMLDivElement>(null);
  const cardRefs = React.useRef<Record<number, HTMLDivElement | null>>({});

  React.useEffect(() => {
    if (highlightedSourceIndex === null) return;
    const container = listRef.current;
    const card = cardRefs.current[highlightedSourceIndex];
    if (!container || !card) return;
    const top = card.offsetTop - container.offsetTop - 12;
    container.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  }, [highlightedSourceIndex]);

  return (
    <aside className="flex h-full min-h-0 w-84 shrink-0 flex-col overflow-hidden border-l border-white/10 bg-[#0a0c14]/95 backdrop-blur-xl">
      <div className="flex h-14 shrink-0 items-center justify-between border-b border-white/10 px-4">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-zinc-100">
            Retrieved Sources
          </h2>
          <Badge variant="secondary">{sources.length}</Badge>
        </div>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close source panel"
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/5 hover:text-zinc-100 xl:hidden cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div ref={listRef} className="flex-1 min-h-0 overflow-y-auto p-3.5 space-y-3">
        {sources.length === 0 ? (
          <div className="rounded-xl border border-white/5 bg-white/[0.015] p-5 text-center mt-2">
            <p className="text-xs font-medium text-zinc-300">
              No active citations
            </p>
            <p className="mt-1.5 text-[11px] leading-relaxed text-zinc-500">
              Ask a question or click any <code className="font-mono">[N]</code>{" "}
              source badge in a response to inspect the exact document page and
              chunk excerpt.
            </p>
          </div>
        ) : (
          sources.map((src) => {
            const isHighlighted = highlightedSourceIndex === src.source_index;
            const matchPct =
              src.score !== null ? Math.round(src.score * 100) : null;

            return (
              <motion.div
                key={`${src.document_id}-${src.chunk_index}-${src.source_index}`}
                ref={(el) => {
                  cardRefs.current[src.source_index] = el;
                }}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn(
                  "rounded-xl border p-3.5 transition-all",
                  isHighlighted
                    ? "border-indigo-400/70 bg-indigo-500/15 shadow-lg shadow-indigo-500/10"
                    : "border-white/10 bg-white/[0.02]"
                )}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-indigo-500/20 px-1.5 font-mono text-[11px] font-semibold text-indigo-300">
                      {src.source_index}
                    </span>
                    <div className="flex items-center gap-1.5 min-w-0">
                      <FileText className="h-3.5 w-3.5 shrink-0 text-blue-400" />
                      <p
                        className="truncate text-xs font-medium text-zinc-100"
                        title={src.source_name}
                      >
                        {src.source_name}
                      </p>
                    </div>
                  </div>
                  {matchPct !== null && (
                    <Badge variant="success" className="shrink-0 font-mono">
                      {matchPct}%
                    </Badge>
                  )}
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-2 text-[10px] text-zinc-400">
                  <span className="uppercase font-mono text-indigo-300/90">
                    {src.file_type}
                  </span>
                  <span>•</span>
                  <span>
                    {src.page_number !== null
                      ? `Page ${src.page_number}`
                      : "Page N/A"}
                  </span>
                  <span>•</span>
                  <span className="inline-flex items-center gap-0.5 font-mono">
                    <Hash className="h-2.5 w-2.5" />
                    chunk {src.chunk_index}
                  </span>
                </div>

                <div className="mt-2.5 max-h-48 overflow-y-auto rounded-lg border border-white/5 bg-[#070910] p-2.5 text-xs leading-relaxed text-zinc-300 whitespace-pre-wrap">
                  {src.excerpt}
                </div>
              </motion.div>
            );
          })
        )}
      </div>

      {trace && (
        <div className="border-t border-white/10 bg-[#080a10] px-4 py-2.5 space-y-1.5 text-[11px] text-zinc-400">
          {trace.effective_query &&
            trace.effective_query !== trace.original_query && (
              <div className="rounded-md border border-violet-500/25 bg-violet-500/10 px-2 py-1 text-[10px] text-violet-200">
                <span className="font-semibold">Rewritten:</span>{" "}
                {trace.effective_query}
              </div>
            )}
          <div className="flex items-center justify-between font-mono">
            <span>
              {trace.retrieval_mode === "hybrid" ? "Hybrid" : "Semantic"} • Top-
              {trace.top_k}
              {trace.reranked ? " • Reranked" : ""}
            </span>
            <span>{trace.retrieval_ms} ms</span>
          </div>
        </div>
      )}
    </aside>
  );
}
