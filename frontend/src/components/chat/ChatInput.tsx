"use client";

import * as React from "react";
import { ArrowUp, Square } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ChatInputProps {
  isStreaming: boolean;
  documentCount: number;
  selectedDocCount: number;
  onSend: (query: string) => void;
  onStop: () => void;
}

export function ChatInput({
  isStreaming,
  documentCount,
  selectedDocCount,
  onSend,
  onStop,
}: ChatInputProps) {
  const [value, setValue] = React.useState("");
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed || isStreaming) return;
    onSend(trimmed);
    setValue("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setValue(e.target.value);
    const el = e.target;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  };

  return (
    <div className="border-t border-white/10 bg-[#090b12]/90 px-4 py-3.5 backdrop-blur-md">
      <div className="mx-auto max-w-3xl">
        <div className="relative flex items-end gap-2 rounded-2xl border border-white/10 bg-[#101422] p-2 shadow-xl shadow-black/30 focus-within:border-indigo-500/50 transition-colors">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder={
              documentCount === 0
                ? "Upload a document in the sidebar, then ask anything..."
                : "Ask a question about your documents..."
            }
            className="max-h-40 flex-1 resize-none bg-transparent px-2.5 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none"
          />

          {isStreaming ? (
            <Button
              type="button"
              variant="destructive"
              size="icon"
              onClick={onStop}
              title="Stop generating"
              aria-label="Stop generating"
              className="h-9 w-9 shrink-0 rounded-xl"
            >
              <Square className="h-4 w-4 fill-current" />
            </Button>
          ) : (
            <Button
              type="button"
              size="icon"
              disabled={!value.trim()}
              onClick={submit}
              title="Send message"
              aria-label="Send message"
              className="h-9 w-9 shrink-0 rounded-xl"
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          )}
        </div>

        <div className="mt-2 flex items-center justify-between px-1 text-[11px] text-zinc-500">
          <span>
            {selectedDocCount > 0
              ? `Searching ${selectedDocCount} selected document(s)`
              : documentCount > 0
                ? `Searching across all ${documentCount} indexed document(s)`
                : "No documents indexed yet"}
          </span>
          <span className="hidden sm:inline">
            Enter to send • Shift+Enter for new line
          </span>
        </div>
      </div>
    </div>
  );
}
