"use client";

import * as React from "react";
import { RotateCcw, SlidersHorizontal, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Slider } from "@/components/ui/slider";
import { cn } from "@/lib/utils";
import type { RAGSettings } from "@/types/rag";

export const DEFAULT_RAG_SETTINGS: RAGSettings = {
  model: "gemini-3.8-flash",
  top_k: 4,
  chunk_size: 1000,
  chunk_overlap: 200,
  retrieval_mode: "semantic",
  enable_rerank: false,
  enable_query_rewrite: false,
};

const FALLBACK_MODELS = [
  "gemini-3.8-flash",
  "gemini-4-hydrogen",
  "gemini-4-argon",
  "gemini-4-neon",
  "gemini-4-carbon",
  "gemini-3.5-flash-lite",
  "gemini-3.1-pro-preview",
];

interface SettingsModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  settings: RAGSettings;
  supportedModels?: string[];
  onChange: (next: RAGSettings) => void;
}

export function SettingsModal({
  open,
  onOpenChange,
  settings,
  supportedModels,
  onChange,
}: SettingsModalProps) {
  const models =
    supportedModels && supportedModels.length > 0
      ? supportedModels
      : FALLBACK_MODELS;

  const updateChunkSize = (nextSize: number) => {
    const maxOverlap = Math.max(0, nextSize - 50);
    onChange({
      ...settings,
      chunk_size: nextSize,
      chunk_overlap: Math.min(settings.chunk_overlap, maxOverlap),
    });
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="RAG & Gemini Settings"
      description="Configure Gemini model, hybrid retrieval, reranking, query rewriting, and chunking."
    >
      <div className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
        {/* Model selector */}
        <div className="space-y-1.5">
          <label
            htmlFor="gemini-model-select"
            className="flex items-center gap-2 text-xs font-medium text-zinc-200"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-indigo-400" />
            Gemini Model
          </label>
          <select
            id="gemini-model-select"
            value={settings.model}
            onChange={(e) => onChange({ ...settings, model: e.target.value })}
            className="w-full rounded-lg border border-white/10 bg-[#121624] px-3 py-2 text-sm text-zinc-100 focus:border-indigo-500 focus:outline-none"
          >
            {models.map((m) => (
              <option key={m} value={m} className="bg-[#0d1018] text-zinc-100">
                {m}
              </option>
            ))}
          </select>
        </div>

        {/* Retrieval Mode */}
        <div className="space-y-1.5">
          <span className="text-xs font-medium text-zinc-200 block">
            Retrieval Strategy
          </span>
          <div className="grid grid-cols-2 gap-2">
            {(
              [
                { id: "semantic", label: "Semantic Vector" },
                { id: "hybrid", label: "Hybrid (Vector + BM25)" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => onChange({ ...settings, retrieval_mode: opt.id })}
                className={cn(
                  "rounded-lg border px-3 py-2 text-xs font-medium transition-all cursor-pointer",
                  settings.retrieval_mode === opt.id
                    ? "border-indigo-500/60 bg-indigo-500/15 text-indigo-200"
                    : "border-white/10 bg-white/[0.02] text-zinc-400 hover:text-zinc-200"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Advanced Toggles */}
        <div className="space-y-2 rounded-xl border border-white/10 bg-white/[0.02] p-3">
          <label className="flex items-center justify-between gap-3 cursor-pointer">
            <div>
              <p className="text-xs font-medium text-zinc-200">
                Lexical + Semantic Reranking
              </p>
              <p className="text-[11px] text-zinc-500">
                Fetch 2× candidates and rerank by query term coverage.
              </p>
            </div>
            <input
              type="checkbox"
              checked={settings.enable_rerank}
              onChange={(e) =>
                onChange({ ...settings, enable_rerank: e.target.checked })
              }
              className="h-4 w-4 accent-indigo-500 rounded cursor-pointer"
            />
          </label>

          <div className="border-t border-white/5 pt-2">
            <label className="flex items-center justify-between gap-3 cursor-pointer">
              <div>
                <p className="flex items-center gap-1.5 text-xs font-medium text-zinc-200">
                  <Sparkles className="h-3 w-3 text-violet-400" />
                  Conversational Query Rewriting
                </p>
                <p className="text-[11px] text-zinc-500">
                  Condense follow-up questions using chat history before search.
                </p>
              </div>
              <input
                type="checkbox"
                checked={settings.enable_query_rewrite}
                onChange={(e) =>
                  onChange({
                    ...settings,
                    enable_query_rewrite: e.target.checked,
                  })
                }
                className="h-4 w-4 accent-indigo-500 rounded cursor-pointer"
              />
            </label>
          </div>
        </div>

        {/* Top-K */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <label htmlFor="top-k-slider" className="font-medium text-zinc-200">
              Retriever Top-K Chunks
            </label>
            <span className="font-mono text-indigo-300">{settings.top_k}</span>
          </div>
          <Slider
            id="top-k-slider"
            min={1}
            max={12}
            step={1}
            value={settings.top_k}
            onChange={(top_k) => onChange({ ...settings, top_k })}
          />
        </div>

        {/* Chunk Size */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <label
              htmlFor="chunk-size-slider"
              className="font-medium text-zinc-200"
            >
              Chunk Size (characters)
            </label>
            <span className="font-mono text-indigo-300">
              {settings.chunk_size}
            </span>
          </div>
          <Slider
            id="chunk-size-slider"
            min={250}
            max={3000}
            step={50}
            value={settings.chunk_size}
            onChange={updateChunkSize}
          />
        </div>

        {/* Chunk Overlap */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <label
              htmlFor="chunk-overlap-slider"
              className="font-medium text-zinc-200"
            >
              Chunk Overlap (characters)
            </label>
            <span className="font-mono text-indigo-300">
              {settings.chunk_overlap}
            </span>
          </div>
          <Slider
            id="chunk-overlap-slider"
            min={0}
            max={Math.min(800, Math.max(0, settings.chunk_size - 50))}
            step={25}
            value={settings.chunk_overlap}
            onChange={(chunk_overlap) => onChange({ ...settings, chunk_overlap })}
          />
        </div>

        <div className="flex items-center justify-between border-t border-white/10 pt-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onChange(DEFAULT_RAG_SETTINGS)}
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Defaults
          </Button>
          <Button type="button" size="sm" onClick={() => onOpenChange(false)}>
            Done
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
