"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  CheckSquare,
  Eye,
  FileText,
  Loader2,
  MessageSquare,
  Plus,
  RefreshCw,
  Settings,
  Sparkles,
  Square,
  Trash2,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { UploadDropzone } from "@/components/sidebar/UploadDropzone";
import type { UploadState } from "@/hooks/useDocuments";
import { cn, formatBytes } from "@/lib/utils";
import type {
  ChatSessionSummary,
  DocumentInfo,
  HealthResponse,
  RAGSettings,
} from "@/types/rag";

interface SidebarProps {
  documents: DocumentInfo[];
  sessions: ChatSessionSummary[];
  activeSessionId: string | null;
  selectedDocIds: string[];
  onToggleDocFilter: (docId: string) => void;
  onClearDocFilters: () => void;
  isLoadingDocs: boolean;
  deletingIds: Set<string>;
  uploadState: UploadState;
  settings: RAGSettings;
  health: HealthResponse | null;
  backendOnline: boolean | null;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  onDeleteSession: (sessionId: string) => void;
  onUploadFiles: (files: FileList | File[]) => void;
  onInspectDocument: (doc: DocumentInfo) => void;
  onDeleteDocument: (documentId: string) => void;
  onOpenSettings: () => void;
  onRefresh: () => void;
  onDismissUploadError: () => void;
  onCloseMobile?: () => void;
}

export function Sidebar({
  documents,
  sessions,
  activeSessionId,
  selectedDocIds,
  onToggleDocFilter,
  onClearDocFilters,
  isLoadingDocs,
  deletingIds,
  uploadState,
  settings,
  health,
  backendOnline,
  onNewChat,
  onSelectSession,
  onDeleteSession,
  onUploadFiles,
  onInspectDocument,
  onDeleteDocument,
  onOpenSettings,
  onRefresh,
  onDismissUploadError,
  onCloseMobile,
}: SidebarProps) {
  return (
    <aside className="flex h-full min-h-0 w-76 shrink-0 flex-col overflow-hidden border-r border-white/10 bg-[#0a0c14]/95 backdrop-blur-xl">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-indigo-500/25">
            <Sparkles className="h-4 w-4 text-white" />
          </div>
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-white">
              DocuMind AI
            </h1>
            <p className="text-[11px] text-zinc-400">Grounded RAG Workspace</p>
          </div>
        </div>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close sidebar"
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/5 hover:text-zinc-100 lg:hidden cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* New Chat & Upload */}
      <div className="space-y-3.5 p-3.5 border-b border-white/10">
        <Button onClick={onNewChat} className="w-full justify-start" size="default">
          <Plus className="h-4 w-4" />
          New Chat
        </Button>
        <UploadDropzone
          uploadState={uploadState}
          onFilesSelected={onUploadFiles}
          onDismissError={onDismissUploadError}
        />
      </div>

      {/* Document Library */}
      <div className="flex items-center justify-between px-4 pt-3 pb-2">
        <div className="flex items-center gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Document Library
          </span>
          <Badge variant="secondary">{documents.length}</Badge>
        </div>
        <div className="flex items-center gap-1">
          {selectedDocIds.length > 0 && (
            <button
              type="button"
              onClick={onClearDocFilters}
              className="rounded px-1.5 py-0.5 text-[10px] font-medium text-indigo-300 hover:bg-indigo-500/15 cursor-pointer"
            >
              All ({selectedDocIds.length})
            </button>
          )}
          <button
            type="button"
            onClick={onRefresh}
            title="Refresh library"
            className="rounded-md p-1 text-zinc-500 hover:bg-white/5 hover:text-zinc-200 transition-colors cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto px-3 pb-3 space-y-1.5">
        {isLoadingDocs ? (
          <div className="flex items-center justify-center py-10 text-xs text-zinc-500 gap-2">
            <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
            Loading library...
          </div>
        ) : documents.length === 0 ? (
          <div className="rounded-xl border border-white/5 bg-white/[0.015] p-4 text-center mt-1">
            <p className="text-xs font-medium text-zinc-300">
              No documents indexed yet
            </p>
            <p className="mt-1 text-[11px] leading-relaxed text-zinc-500">
              Upload PDF, DOCX, or TXT files above to build your semantic
              knowledge base.
            </p>
          </div>
        ) : (
          <AnimatePresence initial={false}>
            {documents.map((doc) => {
              const isSelected = selectedDocIds.includes(doc.document_id);
              const isDeleting = deletingIds.has(doc.document_id);

              return (
                <motion.div
                  key={doc.document_id}
                  layout
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, height: 0 }}
                  className={cn(
                    "group flex items-start gap-2.5 rounded-xl border p-2.5 transition-all",
                    isSelected
                      ? "border-indigo-500/40 bg-indigo-500/10"
                      : "border-white/5 bg-white/[0.02] hover:border-white/15 hover:bg-white/[0.04]"
                  )}
                >
                  <button
                    type="button"
                    onClick={() => onToggleDocFilter(doc.document_id)}
                    title={
                      isSelected
                        ? "Remove from active chat filter"
                        : "Scope chat to this document"
                    }
                    className="mt-0.5 shrink-0 text-zinc-400 hover:text-indigo-300 cursor-pointer"
                  >
                    {isSelected ? (
                      <CheckSquare className="h-4 w-4 text-indigo-400" />
                    ) : (
                      <Square className="h-4 w-4 opacity-50 group-hover:opacity-100" />
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={() => onInspectDocument(doc)}
                    className="min-w-0 flex-1 text-left cursor-pointer"
                    title={`Inspect chunks in ${doc.filename}`}
                  >
                    <div className="flex items-center gap-1.5">
                      <FileText className="h-3.5 w-3.5 shrink-0 text-blue-400" />
                      <p className="truncate text-xs font-medium text-zinc-100 group-hover:text-indigo-200 transition-colors">
                        {doc.filename}
                      </p>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[10px] text-zinc-400">
                      <span className="uppercase font-mono text-indigo-300/90">
                        {doc.file_type}
                      </span>
                      <span>•</span>
                      <span>
                        {doc.page_count} {doc.page_count === 1 ? "pg" : "pgs"}
                      </span>
                      <span>•</span>
                      <span>{doc.chunk_count} chunks</span>
                      <span>•</span>
                      <span>{formatBytes(doc.file_size_bytes)}</span>
                    </div>
                  </button>

                  <div className="flex items-center gap-0.5 shrink-0">
                    <button
                      type="button"
                      onClick={() => onInspectDocument(doc)}
                      title="Inspect chunks"
                      aria-label={`Inspect ${doc.filename}`}
                      className="rounded-md p-1 text-zinc-500 opacity-0 group-hover:opacity-100 hover:bg-indigo-500/15 hover:text-indigo-300 transition-colors cursor-pointer"
                    >
                      <Eye className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={isDeleting}
                      onClick={() => onDeleteDocument(doc.document_id)}
                      title="Delete document"
                      aria-label={`Delete ${doc.filename}`}
                      className="rounded-md p-1 text-zinc-500 opacity-70 group-hover:opacity-100 hover:bg-red-500/15 hover:text-red-300 transition-colors cursor-pointer disabled:opacity-40"
                    >
                      {isDeleting ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        )}
      </div>

      {/* Recent Chat Sessions */}
      {sessions.length > 0 && (
        <div className="border-t border-white/10 px-3 py-2.5 max-h-40 overflow-y-auto space-y-1">
          <div className="flex items-center justify-between px-1 pb-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
              Recent Chats
            </span>
            <Badge variant="secondary">{sessions.length}</Badge>
          </div>
          {sessions.map((sess) => {
            const isActive = activeSessionId === sess.session_id;
            return (
              <div
                key={sess.session_id}
                className={cn(
                  "group flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs transition-colors",
                  isActive
                    ? "bg-indigo-500/15 text-indigo-200 border border-indigo-500/30"
                    : "text-zinc-400 hover:bg-white/5 hover:text-zinc-200"
                )}
              >
                <button
                  type="button"
                  onClick={() => onSelectSession(sess.session_id)}
                  className="flex flex-1 min-w-0 items-center gap-2 text-left cursor-pointer"
                >
                  <MessageSquare className="h-3.5 w-3.5 shrink-0 text-indigo-400" />
                  <span className="truncate">{sess.title}</span>
                </button>
                <button
                  type="button"
                  onClick={() => onDeleteSession(sess.session_id)}
                  aria-label={`Delete chat ${sess.title}`}
                  className="shrink-0 rounded p-0.5 text-zinc-500 opacity-0 group-hover:opacity-100 hover:text-red-300 cursor-pointer"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Footer: Backend status + Settings */}
      <div className="border-t border-white/10 p-3 space-y-2 bg-[#080a10]">
        <div className="flex items-center justify-between px-1 text-[11px]">
          <span className="flex items-center gap-1.5 text-zinc-400">
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                backendOnline === true
                  ? "bg-emerald-400 shadow-sm shadow-emerald-400/60"
                  : backendOnline === false
                    ? "bg-red-400"
                    : "bg-zinc-500 animate-pulse"
              )}
            />
            {backendOnline === true
              ? "API Connected"
              : backendOnline === false
                ? "API Offline"
                : "Connecting..."}
          </span>
          <span className="font-mono text-[10px] text-zinc-500 truncate max-w-[125px]">
            {settings.model}
          </span>
        </div>

        {health && !health.api_key_configured && (
          <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-2.5 py-1.5 text-[11px] text-amber-200">
            Set <code className="font-mono">GOOGLE_API_KEY</code> in{" "}
            <code className="font-mono">backend/.env</code> for Gemini replies.
          </div>
        )}

        <Button
          variant="secondary"
          size="sm"
          onClick={onOpenSettings}
          className="w-full justify-between"
        >
          <span className="flex items-center gap-2">
            <Settings className="h-3.5 w-3.5 text-indigo-300" />
            RAG & Model Settings
          </span>
          <span className="font-mono text-[10px] text-zinc-400">
            k={settings.top_k}
          </span>
        </Button>
      </div>
    </aside>
  );
}
