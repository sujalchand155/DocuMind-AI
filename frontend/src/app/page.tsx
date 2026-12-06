"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  BookOpen,
  Download,
  FlaskConical,
  Menu,
  PanelRightClose,
  PanelRightOpen,
  Settings as SettingsIcon,
} from "lucide-react";
import { ChatArea } from "@/components/chat/ChatArea";
import { EvalModal } from "@/components/settings/EvalModal";
import {
  DEFAULT_RAG_SETTINGS,
  SettingsModal,
} from "@/components/settings/SettingsModal";
import { DocumentPreviewModal } from "@/components/sidebar/DocumentPreviewModal";
import { Sidebar } from "@/components/sidebar/Sidebar";
import { SourcePanel } from "@/components/sources/SourcePanel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useChatStream } from "@/hooks/useChatStream";
import { useDocuments } from "@/hooks/useDocuments";
import type {
  DocumentInfo,
  RAGSettings,
  RetrievalTrace,
  SourceChunk,
} from "@/types/rag";

const SETTINGS_STORAGE_KEY = "documind_rag_settings_v1";
const SETTINGS_EVENT = "documind-settings-updated";

function subscribeSettings(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(SETTINGS_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SETTINGS_EVENT, callback);
  };
}

function getSettingsSnapshot(): string | null {
  try {
    return window.localStorage.getItem(SETTINGS_STORAGE_KEY);
  } catch {
    return null;
  }
}

export default function DocuMindWorkspacePage() {
  const {
    documents,
    health,
    backendOnline,
    isLoadingDocs,
    deletingIds,
    uploadState,
    uploadFiles,
    removeDocument,
    updateDocumentRecord,
    refreshAll,
    clearUploadError,
  } = useDocuments();

  const {
    sessionId,
    sessions,
    messages,
    activeSources,
    activeTrace,
    highlightedSourceIndex,
    isStreaming,
    sendMessage,
    stopStreaming,
    resetChat,
    loadSession,
    removeSession,
    inspectSources,
  } = useChatStream();

  const rawSettings = React.useSyncExternalStore(
    subscribeSettings,
    getSettingsSnapshot,
    () => null
  );

  const settings = React.useMemo<RAGSettings>(() => {
    if (!rawSettings) return DEFAULT_RAG_SETTINGS;
    try {
      const parsed = JSON.parse(rawSettings) as Partial<RAGSettings>;
      return { ...DEFAULT_RAG_SETTINGS, ...parsed };
    } catch {
      return DEFAULT_RAG_SETTINGS;
    }
  }, [rawSettings]);

  const [settingsOpen, setSettingsOpen] = React.useState(false);
  const [evalOpen, setEvalOpen] = React.useState(false);
  const [inspectedDoc, setInspectedDoc] = React.useState<DocumentInfo | null>(
    null
  );
  const [mobileSidebarOpen, setMobileSidebarOpen] = React.useState(false);
  const [desktopSourcePanelOpen, setDesktopSourcePanelOpen] = React.useState(true);
  const [mobileSourcePanelOpen, setMobileSourcePanelOpen] = React.useState(false);
  const [selectedDocIds, setSelectedDocIds] = React.useState<string[]>([]);

  const handleSettingsChange = React.useCallback((next: RAGSettings) => {
    try {
      window.localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(next));
      window.dispatchEvent(new Event(SETTINGS_EVENT));
    } catch {
      // Ignore storage quota errors
    }
  }, []);

  const toggleDocFilter = React.useCallback((docId: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId)
        ? prev.filter((id) => id !== docId)
        : [...prev, docId]
    );
  }, []);

  const handleDeleteDocument = React.useCallback(
    async (docId: string) => {
      const deleted = await removeDocument(docId);
      if (deleted) {
        setSelectedDocIds((prev) => prev.filter((id) => id !== docId));
      }
    },
    [removeDocument]
  );

  const handleNewChat = React.useCallback(() => {
    resetChat();
    setMobileSidebarOpen(false);
  }, [resetChat]);

  const handleSendMessage = React.useCallback(
    (query: string) => {
      void sendMessage(query, {
        settings,
        documentIds: selectedDocIds,
      });
    },
    [sendMessage, settings, selectedDocIds]
  );

  const handleSelectSource = React.useCallback(
    (
      sources: SourceChunk[],
      trace: RetrievalTrace | null | undefined,
      sourceIndex: number
    ) => {
      inspectSources(sources, trace, sourceIndex);
      setDesktopSourcePanelOpen(true);
      setMobileSourcePanelOpen(true);
    },
    [inspectSources]
  );

  const handleExportMarkdown = React.useCallback(() => {
    if (messages.length === 0) return;
    const lines: string[] = [
      `# DocuMind AI Conversation Export`,
      `Exported: ${new Date().toISOString()}`,
      "",
    ];
    for (const turn of messages) {
      if (turn.role === "user") {
        lines.push(`## Question\n\n${turn.content}\n`);
      } else {
        lines.push(`## Answer\n\n${turn.content}\n`);
        if (turn.sources && turn.sources.length > 0) {
          lines.push("### Sources\n");
          for (const src of turn.sources) {
            const pageStr =
              src.page_number !== null ? `Page ${src.page_number}` : "Page N/A";
            lines.push(
              `- **[Source ${src.source_index}]** ${src.source_name} (${pageStr})`
            );
          }
          lines.push("");
        }
      }
    }
    const blob = new Blob([lines.join("\n")], {
      type: "text/markdown;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `documind-chat-${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }, [messages]);

  const sidebarProps = {
    documents,
    sessions,
    activeSessionId: sessionId,
    selectedDocIds,
    onToggleDocFilter: toggleDocFilter,
    onClearDocFilters: () => setSelectedDocIds([]),
    isLoadingDocs,
    deletingIds,
    uploadState,
    settings,
    health,
    backendOnline,
    onNewChat: handleNewChat,
    onSelectSession: (id: string) => {
      void loadSession(id);
      setMobileSidebarOpen(false);
    },
    onDeleteSession: (id: string) => {
      void removeSession(id);
    },
    onUploadFiles: (files: FileList | File[]) => uploadFiles(files, settings),
    onInspectDocument: (doc: DocumentInfo) => setInspectedDoc(doc),
    onDeleteDocument: handleDeleteDocument,
    onOpenSettings: () => setSettingsOpen(true),
    onRefresh: refreshAll,
    onDismissUploadError: clearUploadError,
  };

  return (
    <div className="relative flex h-dvh max-h-dvh w-full overflow-hidden bg-[#07080d] text-zinc-100">
      {/* Ambient background glow */}
      <div className="pointer-events-none absolute -top-40 left-1/3 h-96 w-96 rounded-full bg-blue-600/10 blur-[120px]" />
      <div className="pointer-events-none absolute -bottom-40 right-1/4 h-96 w-96 rounded-full bg-violet-600/10 blur-[120px]" />

      {/* Desktop Left Sidebar */}
      <div className="hidden lg:flex h-full min-h-0 z-10">
        <Sidebar {...sidebarProps} />
      </div>

      {/* Mobile Left Sidebar Drawer */}
      <AnimatePresence>
        {mobileSidebarOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileSidebarOpen(false)}
              className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            />
            <motion.div
              initial={{ x: -320 }}
              animate={{ x: 0 }}
              exit={{ x: -320 }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="relative z-10 h-full"
            >
              <Sidebar
                {...sidebarProps}
                onCloseMobile={() => setMobileSidebarOpen(false)}
              />
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Center Chat Pane */}
      <main className="relative z-10 flex flex-1 flex-col min-w-0 min-h-0 overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-white/10 bg-[#090b12]/80 px-4 backdrop-blur-md">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              aria-label="Open sidebar"
              className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/5 hover:text-zinc-100 lg:hidden cursor-pointer"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-sm font-semibold text-zinc-100 truncate">
                DocuMind Chat
              </span>
              <Badge variant="default" className="hidden sm:inline-flex font-mono">
                {settings.model}
              </Badge>
              {settings.retrieval_mode === "hybrid" && (
                <Badge variant="secondary" className="hidden md:inline-flex">
                  Hybrid
                </Badge>
              )}
              {selectedDocIds.length > 0 && (
                <Badge variant="purple">
                  Scoped: {selectedDocIds.length}{" "}
                  {selectedDocIds.length === 1 ? "doc" : "docs"}
                </Badge>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {messages.length > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={handleExportMarkdown}
                title="Export chat transcript as Markdown"
              >
                <Download className="h-4 w-4 text-blue-300" />
                <span className="hidden sm:inline">Export</span>
              </Button>
            )}

            <Button
              variant="ghost"
              size="sm"
              onClick={() => setEvalOpen(true)}
            >
              <FlaskConical className="h-4 w-4 text-violet-300" />
              <span className="hidden sm:inline">Evaluate</span>
            </Button>

            <Button
              variant="ghost"
              size="sm"
              onClick={() => setSettingsOpen(true)}
            >
              <SettingsIcon className="h-4 w-4" />
              <span className="hidden sm:inline">Settings</span>
            </Button>

            {/* Desktop source panel toggle */}
            <Button
              variant="secondary"
              size="sm"
              className="hidden xl:inline-flex"
              onClick={() => setDesktopSourcePanelOpen((o) => !o)}
            >
              {desktopSourcePanelOpen ? (
                <PanelRightClose className="h-4 w-4 text-indigo-300" />
              ) : (
                <PanelRightOpen className="h-4 w-4 text-indigo-300" />
              )}
              <span>Sources ({activeSources.length})</span>
            </Button>

            {/* Mobile/tablet source panel trigger */}
            <Button
              variant="secondary"
              size="sm"
              className="xl:hidden"
              onClick={() => setMobileSourcePanelOpen(true)}
            >
              <BookOpen className="h-4 w-4 text-indigo-300" />
              <span>Sources ({activeSources.length})</span>
            </Button>
          </div>
        </header>

        <ChatArea
          messages={messages}
          isStreaming={isStreaming}
          documentCount={documents.length}
          selectedDocCount={selectedDocIds.length}
          onSendMessage={handleSendMessage}
          onStopStreaming={stopStreaming}
          onSelectSource={handleSelectSource}
        />
      </main>

      {/* Desktop Right Source Panel */}
      {desktopSourcePanelOpen && (
        <div className="hidden xl:flex h-full min-h-0 z-10">
          <SourcePanel
            sources={activeSources}
            trace={activeTrace}
            highlightedSourceIndex={highlightedSourceIndex}
          />
        </div>
      )}

      {/* Mobile/Tablet Right Source Panel Drawer */}
      <AnimatePresence>
        {mobileSourcePanelOpen && (
          <div className="fixed inset-0 z-40 flex justify-end xl:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileSourcePanelOpen(false)}
              className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            />
            <motion.div
              initial={{ x: 360 }}
              animate={{ x: 0 }}
              exit={{ x: 360 }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="relative z-10 h-full"
            >
              <SourcePanel
                sources={activeSources}
                trace={activeTrace}
                highlightedSourceIndex={highlightedSourceIndex}
                onCloseMobile={() => setMobileSourcePanelOpen(false)}
              />
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      <SettingsModal
        open={settingsOpen}
        onOpenChange={setSettingsOpen}
        settings={settings}
        supportedModels={health?.supported_models}
        onChange={handleSettingsChange}
      />

      <EvalModal
        open={evalOpen}
        onOpenChange={setEvalOpen}
        settings={settings}
        selectedDocIds={selectedDocIds}
        documentCount={documents.length}
      />

      <DocumentPreviewModal
        document={inspectedDoc}
        settings={settings}
        onReindexed={(updated) => {
          updateDocumentRecord(updated);
          setInspectedDoc(updated);
        }}
        onOpenChange={(open) => {
          if (!open) setInspectedDoc(null);
        }}
      />
    </div>
  );
}
