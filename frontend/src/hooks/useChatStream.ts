"use client";

import * as React from "react";
import {
  API_BASE_URL,
  deleteChatSession,
  fetchChatSession,
  fetchChatSessions,
} from "@/lib/api";
import type {
  ChatSessionSummary,
  ChatTurn,
  RAGSettings,
  RetrievalTrace,
  SourceChunk,
} from "@/types/rag";

interface SendMessageOptions {
  settings: RAGSettings;
  documentIds: string[];
}

function createSessionId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `chat-${crypto.randomUUID()}`;
  }
  return `chat-${Date.now()}`;
}

export function useChatStream() {
  const [sessionId, setSessionId] = React.useState<string | null>(null);
  const [sessions, setSessions] = React.useState<ChatSessionSummary[]>([]);
  const [messages, setMessages] = React.useState<ChatTurn[]>([]);
  const [activeSources, setActiveSources] = React.useState<SourceChunk[]>([]);
  const [activeTrace, setActiveTrace] = React.useState<RetrievalTrace | null>(null);
  const [highlightedSourceIndex, setHighlightedSourceIndex] = React.useState<
    number | null
  >(null);
  const [isStreaming, setIsStreaming] = React.useState(false);

  const abortRef = React.useRef<AbortController | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    async function loadSessions() {
      try {
        const res = await fetchChatSessions();
        if (!cancelled) {
          setSessions(res.sessions);
        }
      } catch {
        // Backend offline; keep empty session list
      }
    }
    void loadSessions();
    return () => {
      cancelled = true;
    };
  }, []);

  const refreshSessions = React.useCallback(async () => {
    try {
      const res = await fetchChatSessions();
      setSessions(res.sessions);
    } catch {
      // Ignore transient network errors
    }
  }, []);

  const stopStreaming = React.useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setMessages((prev) =>
      prev.map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
    );
  }, []);

  const resetChat = React.useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setSessionId(null);
    setMessages([]);
    setActiveSources([]);
    setActiveTrace(null);
    setHighlightedSourceIndex(null);
  }, []);

  const loadSession = React.useCallback(
    async (targetSessionId: string) => {
      if (isStreaming) return;
      try {
        const detail = await fetchChatSession(targetSessionId);
        setSessionId(detail.session_id);
        const mapped: ChatTurn[] = detail.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          sources: m.sources,
          trace: m.trace,
          model: m.model ?? undefined,
          retrieval_ms: m.retrieval_ms ?? undefined,
          generation_ms: m.generation_ms ?? undefined,
          isStreaming: false,
          error: null,
        }));
        setMessages(mapped);
        const lastWithSources = [...mapped]
          .reverse()
          .find((m) => m.sources && m.sources.length > 0);
        setActiveSources(lastWithSources?.sources ?? []);
        setActiveTrace(lastWithSources?.trace ?? null);
        setHighlightedSourceIndex(null);
      } catch {
        // Ignore load errors
      }
    },
    [isStreaming]
  );

  const removeSession = React.useCallback(
    async (targetSessionId: string) => {
      try {
        await deleteChatSession(targetSessionId);
        setSessions((prev) =>
          prev.filter((s) => s.session_id !== targetSessionId)
        );
        if (sessionId === targetSessionId) {
          resetChat();
        }
      } catch {
        // Ignore delete errors
      }
    },
    [resetChat, sessionId]
  );

  const inspectSources = React.useCallback(
    (sources: SourceChunk[], trace?: RetrievalTrace | null, focusIndex?: number) => {
      setActiveSources(sources);
      setActiveTrace(trace ?? null);
      setHighlightedSourceIndex(focusIndex ?? null);
    },
    []
  );

  const sendMessage = React.useCallback(
    async (rawQuery: string, options: SendMessageOptions) => {
      const query = rawQuery.trim();
      if (!query || isStreaming) return;

      const activeSessionId = sessionId ?? createSessionId();
      if (!sessionId) {
        setSessionId(activeSessionId);
      }

      const userId = `u-${Date.now()}`;
      const assistantId = `a-${Date.now()}`;

      const historyPayload = messages
        .filter((m) => !m.isStreaming && !m.error && m.content.trim().length > 0)
        .slice(-8)
        .map((m) => ({ role: m.role, content: m.content }));

      setMessages((prev) => [
        ...prev,
        { id: userId, role: "user", content: query },
        {
          id: assistantId,
          role: "assistant",
          content: "",
          sources: [],
          isStreaming: true,
          error: null,
        },
      ]);
      setActiveSources([]);
      setActiveTrace(null);
      setHighlightedSourceIndex(null);
      setIsStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const res = await fetch(`${API_BASE_URL}/api/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query,
            model: options.settings.model,
            top_k: options.settings.top_k,
            document_ids:
              options.documentIds.length > 0 ? options.documentIds : null,
            history: historyPayload,
            retrieval_mode: options.settings.retrieval_mode,
            enable_rerank: options.settings.enable_rerank,
            enable_query_rewrite: options.settings.enable_query_rewrite,
            session_id: activeSessionId,
          }),
          signal: controller.signal,
        });

        if (!res.ok || !res.body) {
          const errDetail = await res
            .json()
            .then((d) => d.detail as string | undefined)
            .catch(() => undefined);
          throw new Error(
            errDetail || `Chat request failed (${res.status}). Is the backend running?`
          );
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder("utf-8");
        let buffer = "";

        const processBlock = (rawBlock: string) => {
          const block = rawBlock.replace(/\r\n/g, "\n").trim();
          if (!block) return;

          let eventName = "message";
          const dataLines: string[] = [];

          for (const line of block.split("\n")) {
            if (line.startsWith("event:")) {
              eventName = line.slice(6).trim();
            } else if (line.startsWith("data:")) {
              dataLines.push(line.slice(5).trim());
            }
          }

          if (dataLines.length === 0) return;
          const payload = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;

          if (eventName === "sources") {
            const sources = (payload.sources as SourceChunk[]) || [];
            const trace = (payload.trace as RetrievalTrace | undefined) ?? null;
            setActiveSources(sources);
            setActiveTrace(trace);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, sources, trace } : m
              )
            );
          } else if (eventName === "token") {
            const delta = (payload.content as string) || "";
            if (!delta) return;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, content: m.content + delta }
                  : m
              )
            );
          } else if (eventName === "done") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      isStreaming: false,
                      model: payload.model as string | undefined,
                      retrieval_ms: payload.retrieval_ms as number | undefined,
                      generation_ms: payload.generation_ms as number | undefined,
                    }
                  : m
              )
            );
            void refreshSessions();
          } else if (eventName === "error") {
            const errMsg =
              (payload.message as string) || "An error occurred during generation.";
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, isStreaming: false, error: errMsg }
                  : m
              )
            );
          }
        };

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const normalized = buffer.replace(/\r\n/g, "\n");
          const parts = normalized.split("\n\n");
          buffer = parts.pop() ?? "";
          for (const part of parts) {
            processBlock(part);
          }
        }

        if (buffer.trim()) {
          processBlock(buffer);
        }
      } catch (err) {
        if ((err as Error)?.name === "AbortError") {
          return;
        }
        const message =
          err instanceof Error
            ? err.message
            : "Connection error while streaming response.";
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, isStreaming: false, error: message }
              : m
          )
        );
      } finally {
        abortRef.current = null;
        setIsStreaming(false);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId && m.isStreaming
              ? { ...m, isStreaming: false }
              : m
          )
        );
      }
    },
    [isStreaming, messages, refreshSessions, sessionId]
  );

  return {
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
    setHighlightedSourceIndex,
  };
}
