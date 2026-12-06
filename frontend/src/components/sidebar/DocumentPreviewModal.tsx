"use client";

import * as React from "react";
import { FileText, Hash, Loader2, RefreshCw, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { fetchDocumentChunks, reindexDocument } from "@/lib/api";
import { formatBytes } from "@/lib/utils";
import type {
  DocumentChunksResponse,
  DocumentInfo,
  RAGSettings,
} from "@/types/rag";

interface DocumentPreviewModalProps {
  document: DocumentInfo | null;
  settings: RAGSettings;
  onReindexed: (updated: DocumentInfo) => void;
  onOpenChange: (open: boolean) => void;
}

export function DocumentPreviewModal({
  document,
  settings,
  onReindexed,
  onOpenChange,
}: DocumentPreviewModalProps) {
  const [data, setData] = React.useState<DocumentChunksResponse | null>(null);
  const [errorForDoc, setErrorForDoc] = React.useState<{
    id: string;
    message: string;
  } | null>(null);
  const [searchQuery, setSearchQuery] = React.useState("");
  const [isReindexing, setIsReindexing] = React.useState(false);

  React.useEffect(() => {
    if (!document) return;
    let cancelled = false;
    fetchDocumentChunks(document.document_id)
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setErrorForDoc(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setErrorForDoc({
            id: document.document_id,
            message:
              err instanceof Error ? err.message : "Failed to load chunks.",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [document]);

  const docId = document?.document_id ?? null;
  const activeData =
    docId && data?.document.document_id === docId ? data : null;
  const activeError =
    docId && errorForDoc?.id === docId ? errorForDoc.message : null;
  const isLoading = Boolean(docId) && !activeData && !activeError;

  const filteredChunks = React.useMemo(() => {
    const chunks = activeData?.chunks ?? [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return chunks;
    return chunks.filter((c) => c.content.toLowerCase().includes(q));
  }, [activeData, searchQuery]);

  const handleReindex = async () => {
    if (!document || isReindexing) return;
    setIsReindexing(true);
    try {
      const updated = await reindexDocument(document.document_id, {
        chunkSize: settings.chunk_size,
        chunkOverlap: settings.chunk_overlap,
      });
      onReindexed(updated);
      const refreshed = await fetchDocumentChunks(document.document_id);
      setData(refreshed);
      setErrorForDoc(null);
    } catch (err) {
      setErrorForDoc({
        id: document.document_id,
        message: err instanceof Error ? err.message : "Re-index failed.",
      });
    } finally {
      setIsReindexing(false);
    }
  };

  const displayDoc = activeData?.document ?? document;

  return (
    <Dialog
      open={Boolean(document)}
      onOpenChange={(open) => {
        if (!open) setSearchQuery("");
        onOpenChange(open);
      }}
      title={displayDoc?.filename ?? "Document Inspector"}
      description="Inspect indexed chunks, page numbers, or re-index with current Settings."
      className="max-w-2xl"
    >
      {displayDoc && (
        <div className="space-y-4">
          {/* Metadata strip + re-index action */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.02] p-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default" className="uppercase font-mono">
                {displayDoc.file_type}
              </Badge>
              <Badge variant="secondary">
                {displayDoc.page_count}{" "}
                {displayDoc.page_count === 1 ? "page" : "pages"}
              </Badge>
              <Badge variant="secondary">{displayDoc.chunk_count} chunks</Badge>
              <Badge variant="secondary">
                size {displayDoc.chunk_size} / overlap{" "}
                {displayDoc.chunk_overlap}
              </Badge>
              <span className="font-mono text-[11px] text-zinc-400">
                {formatBytes(displayDoc.file_size_bytes)}
              </span>
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={isReindexing}
              onClick={handleReindex}
              title={`Re-index using chunk_size=${settings.chunk_size}, chunk_overlap=${settings.chunk_overlap}`}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isReindexing ? "animate-spin" : ""}`}
              />
              <span>
                {isReindexing ? "Re-indexing..." : "Re-index"}
              </span>
            </Button>
          </div>

          {/* Filter chunks */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-zinc-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter chunks by keyword..."
              className="w-full rounded-lg border border-white/10 bg-[#080a12] pl-9 pr-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {/* Chunk list */}
          <div className="max-h-[48vh] overflow-y-auto space-y-2.5 pr-1">
            {isLoading ? (
              <div className="flex items-center justify-center py-12 text-xs text-zinc-400 gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
                Loading indexed chunks...
              </div>
            ) : activeError ? (
              <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
                {activeError}
              </div>
            ) : filteredChunks.length === 0 ? (
              <div className="py-10 text-center text-xs text-zinc-500">
                No chunks match &ldquo;{searchQuery}&rdquo;.
              </div>
            ) : (
              filteredChunks.map((chunk) => (
                <div
                  key={chunk.chunk_id}
                  className="rounded-xl border border-white/10 bg-[#0b0e17] p-3 space-y-2"
                >
                  <div className="flex items-center justify-between text-[11px] text-zinc-400">
                    <span className="inline-flex items-center gap-1.5 font-mono text-indigo-300">
                      <Hash className="h-3 w-3" />
                      chunk {chunk.chunk_index}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <FileText className="h-3 w-3 text-blue-400" />
                      {chunk.page_number !== null
                        ? `Page ${chunk.page_number}`
                        : "Page N/A"}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-zinc-300 whitespace-pre-wrap">
                    {chunk.content}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </Dialog>
  );
}
