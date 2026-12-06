"use client";

import { useCallback, useEffect, useState } from "react";
import {
  deleteDocument,
  fetchDocuments,
  fetchHealth,
  uploadDocumentWithProgress,
} from "@/lib/api";
import type { DocumentInfo, HealthResponse, RAGSettings } from "@/types/rag";

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt"];
const MAX_FILE_BYTES = 25 * 1024 * 1024;

export interface UploadState {
  isUploading: boolean;
  progress: number;
  stage: "uploading" | "indexing" | null;
  filename: string | null;
  error: string | null;
}

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);
  const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set());
  const [uploadState, setUploadState] = useState<UploadState>({
    isUploading: false,
    progress: 0,
    stage: null,
    filename: null,
    error: null,
  });

  const refreshAll = useCallback(async () => {
    try {
      const [healthData, docsData] = await Promise.all([
        fetchHealth(),
        fetchDocuments(),
      ]);
      setHealth(healthData);
      setDocuments(docsData.documents);
      setBackendOnline(true);
    } catch {
      setBackendOnline(false);
    } finally {
      setIsLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadInitial() {
      try {
        const [healthData, docsData] = await Promise.all([
          fetchHealth(),
          fetchDocuments(),
        ]);
        if (cancelled) return;
        setHealth(healthData);
        setDocuments(docsData.documents);
        setBackendOnline(true);
      } catch {
        if (!cancelled) setBackendOnline(false);
      } finally {
        if (!cancelled) setIsLoadingDocs(false);
      }
    }
    void loadInitial();
    return () => {
      cancelled = true;
    };
  }, []);

  const uploadFiles = useCallback(
    async (files: FileList | File[], settings: RAGSettings) => {
      const list = Array.from(files);
      if (list.length === 0) return;

      for (const file of list) {
        const lower = file.name.toLowerCase();
        const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) =>
          lower.endsWith(ext)
        );
        if (!hasAllowedExt) {
          setUploadState({
            isUploading: false,
            progress: 0,
            stage: null,
            filename: file.name,
            error: `Unsupported file "${file.name}". Allowed: PDF, DOCX, TXT.`,
          });
          return;
        }
        if (file.size === 0) {
          setUploadState({
            isUploading: false,
            progress: 0,
            stage: null,
            filename: file.name,
            error: `File "${file.name}" is empty.`,
          });
          return;
        }
        if (file.size > MAX_FILE_BYTES) {
          setUploadState({
            isUploading: false,
            progress: 0,
            stage: null,
            filename: file.name,
            error: `File "${file.name}" exceeds the 25 MB upload limit.`,
          });
          return;
        }
      }

      for (const file of list) {
        setUploadState({
          isUploading: true,
          progress: 5,
          stage: "uploading",
          filename: file.name,
          error: null,
        });

        try {
          const uploaded = await uploadDocumentWithProgress(
            file,
            {
              chunkSize: settings.chunk_size,
              chunkOverlap: settings.chunk_overlap,
            },
            (percent, stage) => {
              setUploadState((prev) => ({
                ...prev,
                progress: percent,
                stage,
              }));
            }
          );

          setDocuments((prev) => [
            uploaded,
            ...prev.filter((d) => d.document_id !== uploaded.document_id),
          ]);
          setBackendOnline(true);
        } catch (err) {
          const message =
            err instanceof Error ? err.message : "Failed to upload document.";
          setUploadState({
            isUploading: false,
            progress: 0,
            stage: null,
            filename: file.name,
            error: message,
          });
          return;
        }
      }

      setUploadState({
        isUploading: false,
        progress: 100,
        stage: null,
        filename: null,
        error: null,
      });
      void refreshAll();
    },
    [refreshAll]
  );

  const removeDocument = useCallback(async (documentId: string) => {
    setDeletingIds((prev) => new Set(prev).add(documentId));
    try {
      await deleteDocument(documentId);
      setDocuments((prev) => prev.filter((d) => d.document_id !== documentId));
      return true;
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to delete document.";
      setUploadState((prev) => ({ ...prev, error: message }));
      return false;
    } finally {
      setDeletingIds((prev) => {
        const next = new Set(prev);
        next.delete(documentId);
        return next;
      });
    }
  }, []);

  const clearUploadError = useCallback(() => {
    setUploadState((prev) => ({ ...prev, error: null }));
  }, []);

  const updateDocumentRecord = useCallback((updated: DocumentInfo) => {
    setDocuments((prev) =>
      prev.map((d) => (d.document_id === updated.document_id ? updated : d))
    );
  }, []);

  return {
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
  };
}
