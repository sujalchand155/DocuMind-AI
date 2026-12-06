"use client";

import * as React from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  Bot,
  Check,
  Copy,
  FileText,
  Sparkles,
  User,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatTurn, RetrievalTrace, SourceChunk } from "@/types/rag";

interface MessageBubbleProps {
  turn: ChatTurn;
  onSelectSource: (
    sources: SourceChunk[],
    trace: RetrievalTrace | null | undefined,
    sourceIndex: number
  ) => void;
}

function CodeBlock({ code, language }: { code: string; language: string }) {
  const [copiedCode, setCopiedCode] = React.useState(false);

  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedCode(true);
      setTimeout(() => setCopiedCode(false), 1600);
    } catch {
      // Clipboard unavailable
    }
  };

  return (
    <div className="overflow-hidden rounded-lg border border-white/10 bg-[#070910]">
      <div className="flex items-center justify-between border-b border-white/10 bg-white/[0.03] px-3 py-1.5 text-[11px] text-zinc-400">
        <span className="font-mono uppercase">{language}</span>
        <button
          type="button"
          onClick={copyCode}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-white/10 hover:text-zinc-100 transition-colors cursor-pointer"
        >
          {copiedCode ? (
            <>
              <Check className="h-3 w-3 text-emerald-400" />
              <span className="text-emerald-300">Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-xs text-indigo-200 leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export function MessageBubble({ turn, onSelectSource }: MessageBubbleProps) {
  const [copied, setCopied] = React.useState(false);

  const handleCopy = async () => {
    if (!turn.content) return;
    try {
      await navigator.clipboard.writeText(turn.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  if (turn.role === "user") {
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex justify-end gap-3"
      >
        <div className="max-w-[82%] rounded-2xl rounded-tr-sm bg-gradient-to-br from-blue-600/90 to-violet-600/90 px-4 py-3 text-sm text-white shadow-lg shadow-indigo-500/15">
          <p className="whitespace-pre-wrap leading-relaxed">{turn.content}</p>
        </div>
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/10 bg-zinc-800/90 text-zinc-200">
          <User className="h-4 w-4" />
        </div>
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex items-start gap-3"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500/25 to-violet-500/25 border border-indigo-500/30 text-indigo-300">
        {turn.isStreaming ? (
          <Sparkles className="h-4 w-4 animate-pulse" />
        ) : (
          <Bot className="h-4 w-4" />
        )}
      </div>

      <div className="min-w-0 flex-1 space-y-2.5">
        <div className="rounded-2xl rounded-tl-sm border border-white/10 bg-[#0d1019]/95 px-4 py-3.5 shadow-xl shadow-black/30">
          {turn.content ? (
            <div className="prose-documind text-sm leading-relaxed text-zinc-200 space-y-3">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  h1: ({ children }) => (
                    <h1 className="text-base font-semibold text-white mt-3 first:mt-0">
                      {children}
                    </h1>
                  ),
                  h2: ({ children }) => (
                    <h2 className="text-sm font-semibold text-white mt-3 first:mt-0">
                      {children}
                    </h2>
                  ),
                  h3: ({ children }) => (
                    <h3 className="text-sm font-medium text-indigo-200 mt-2 first:mt-0">
                      {children}
                    </h3>
                  ),
                  p: ({ children }) => (
                    <p className="leading-relaxed text-zinc-200">{children}</p>
                  ),
                  ul: ({ children }) => (
                    <ul className="list-disc pl-5 space-y-1 text-zinc-200">
                      {children}
                    </ul>
                  ),
                  ol: ({ children }) => (
                    <ol className="list-decimal pl-5 space-y-1 text-zinc-200">
                      {children}
                    </ol>
                  ),
                  strong: ({ children }) => (
                    <strong className="font-semibold text-white">{children}</strong>
                  ),
                  blockquote: ({ children }) => (
                    <blockquote className="border-l-2 border-indigo-500/60 pl-3 text-zinc-300 italic">
                      {children}
                    </blockquote>
                  ),
                  code: ({ className, children }) => {
                    const match = /language-(\w+)/.exec(className || "");
                    const rawCode = String(children).replace(/\n$/, "");
                    const isBlock = Boolean(className) || rawCode.includes("\n");
                    if (isBlock) {
                      return (
                        <CodeBlock
                          code={rawCode}
                          language={match?.[1] ?? "text"}
                        />
                      );
                    }
                    return (
                      <code className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-xs text-indigo-200">
                        {children}
                      </code>
                    );
                  },
                  table: ({ children }) => (
                    <div className="overflow-x-auto rounded-lg border border-white/10">
                      <table className="w-full text-left text-xs">{children}</table>
                    </div>
                  ),
                  th: ({ children }) => (
                    <th className="border-b border-white/10 bg-white/5 px-3 py-2 font-semibold text-zinc-100">
                      {children}
                    </th>
                  ),
                  td: ({ children }) => (
                    <td className="border-b border-white/5 px-3 py-2 text-zinc-300">
                      {children}
                    </td>
                  ),
                }}
              >
                {turn.content}
              </ReactMarkdown>
              {turn.isStreaming && (
                <span className="inline-block h-4 w-1.5 ml-1 align-middle bg-indigo-400 animate-pulse rounded-sm" />
              )}
            </div>
          ) : turn.isStreaming ? (
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <span className="h-2 w-2 rounded-full bg-indigo-400 animate-ping" />
              <span>Searching documents and generating grounded response...</span>
            </div>
          ) : null}

          {turn.error && (
            <div className="mt-2 flex items-start gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
              <AlertTriangle className="h-4 w-4 shrink-0 text-red-400 mt-0.5" />
              <span className="leading-relaxed">{turn.error}</span>
            </div>
          )}

          {/* Footer metadata + Copy button */}
          {!turn.isStreaming && turn.content && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-white/5 pt-2.5 text-[11px] text-zinc-500">
              <div className="flex flex-wrap items-center gap-2 font-mono">
                {turn.model && <span>{turn.model}</span>}
                {typeof turn.retrieval_ms === "number" && (
                  <span>• {turn.retrieval_ms}ms retrieval</span>
                )}
              </div>

              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-[11px] font-medium text-zinc-400 hover:bg-white/5 hover:text-zinc-100 transition-colors cursor-pointer"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                    <span className="text-emerald-300">Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy answer</span>
                  </>
                )}
              </button>
            </div>
          )}
        </div>

        {/* Source citation pills */}
        {turn.sources && turn.sources.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {turn.sources.map((src) => (
              <button
                key={`${turn.id}-src-${src.source_index}`}
                type="button"
                onClick={() =>
                  onSelectSource(turn.sources ?? [], turn.trace, src.source_index)
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/25 bg-indigo-500/10 px-2.5 py-1 text-[11px] text-indigo-200 hover:bg-indigo-500/20 hover:border-indigo-400/40 transition-colors cursor-pointer"
              >
                <FileText className="h-3 w-3 text-blue-300" />
                <span className="font-mono font-semibold text-indigo-300">
                  [{src.source_index}]
                </span>
                <span className="max-w-[160px] truncate">{src.source_name}</span>
                {src.page_number !== null && (
                  <span className="text-zinc-400">p.{src.page_number}</span>
                )}
              </button>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
}
