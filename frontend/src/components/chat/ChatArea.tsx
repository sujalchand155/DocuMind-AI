"use client";

import * as React from "react";
import { ArrowRight, BookOpen, Sparkles } from "lucide-react";
import { ChatInput } from "@/components/chat/ChatInput";
import { MessageBubble } from "@/components/chat/MessageBubble";
import type { ChatTurn, RetrievalTrace, SourceChunk } from "@/types/rag";

const STARTER_PROMPTS = [
  "Summarize the key findings and core takeaways across the documents.",
  "What limitations, risks, or open questions are mentioned?",
  "Extract important metrics, dates, and action items with page citations.",
  "Explain the main architecture or methodology described in the files.",
];

interface ChatAreaProps {
  messages: ChatTurn[];
  isStreaming: boolean;
  documentCount: number;
  selectedDocCount: number;
  onSendMessage: (query: string) => void;
  onStopStreaming: () => void;
  onSelectSource: (
    sources: SourceChunk[],
    trace: RetrievalTrace | null | undefined,
    sourceIndex: number
  ) => void;
}

export function ChatArea({
  messages,
  isStreaming,
  documentCount,
  selectedDocCount,
  onSendMessage,
  onStopStreaming,
  onSelectSource,
}: ChatAreaProps) {
  const scrollContainerRef = React.useRef<HTMLDivElement>(null);
  const shouldAutoScrollRef = React.useRef(true);
  const prevMessageCountRef = React.useRef(0);

  const handleScroll = React.useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    shouldAutoScrollRef.current = distanceFromBottom < 120;
  }, []);

  React.useEffect(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const isNewTurn = messages.length > prevMessageCountRef.current;
    prevMessageCountRef.current = messages.length;

    if (isNewTurn) {
      shouldAutoScrollRef.current = true;
    }

    if (shouldAutoScrollRef.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages]);

  return (
    <div className="flex flex-1 flex-col min-w-0 min-h-0 overflow-hidden">
      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="flex-1 min-h-0 overflow-y-auto px-4 py-6"
      >
        {messages.length === 0 ? (
          <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500/25 to-violet-600/25 border border-indigo-500/30 text-indigo-300 shadow-lg shadow-indigo-500/10">
              <Sparkles className="h-7 w-7" />
            </div>
            <h2 className="mt-5 text-2xl font-semibold tracking-tight text-white">
              Ask your documents anything
            </h2>
            <p className="mt-2 max-w-lg text-sm text-zinc-400 leading-relaxed">
              Every response is grounded in your ChromaDB knowledge base using
              local{" "}
              <code className="rounded bg-white/5 px-1.5 py-0.5 font-mono text-xs text-indigo-300">
                all-MiniLM-L6-v2
              </code>{" "}
              embeddings and Google Gemini with verifiable page citations.
            </p>

            <div className="mt-7 grid w-full grid-cols-1 sm:grid-cols-2 gap-2.5 text-left">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onSendMessage(prompt)}
                  className="group flex items-start justify-between gap-3 rounded-xl border border-white/10 bg-white/[0.02] p-3.5 text-xs text-zinc-300 hover:border-indigo-500/40 hover:bg-indigo-500/[0.06] transition-all cursor-pointer"
                >
                  <span className="leading-relaxed">{prompt}</span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-zinc-500 group-hover:text-indigo-300 group-hover:translate-x-0.5 transition-all mt-0.5" />
                </button>
              ))}
            </div>

            {documentCount === 0 && (
              <div className="mt-6 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3.5 py-1.5 text-xs text-zinc-400">
                <BookOpen className="h-3.5 w-3.5 text-blue-400" />
                Upload a PDF, DOCX, or TXT in the left sidebar to get started.
              </div>
            )}
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-6">
            {messages.map((turn) => (
              <MessageBubble
                key={turn.id}
                turn={turn}
                onSelectSource={onSelectSource}
              />
            ))}
          </div>
        )}
      </div>

      <ChatInput
        isStreaming={isStreaming}
        documentCount={documentCount}
        selectedDocCount={selectedDocCount}
        onSend={onSendMessage}
        onStop={onStopStreaming}
      />
    </div>
  );
}
