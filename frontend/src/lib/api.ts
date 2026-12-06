import type {
  ChatSessionDetail,
  ChatSessionListResponse,
  DeleteDocumentResponse,
  DocumentChunksResponse,
  DocumentListResponse,
  DocumentUploadResponse,
  EvalRequest,
  EvalResponse,
  HealthResponse,
} from "@/types/rag";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/health`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Health check failed (${res.status})`);
  }
  return res.json();
}

export async function fetchDocuments(): Promise<DocumentListResponse> {
  const res = await fetch(`${API_BASE_URL}/api/documents`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch documents (${res.status})`);
  }
  return res.json();
}

export async function deleteDocument(
  documentId: string
): Promise<DeleteDocumentResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" }
  );
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Failed to delete document (${res.status})`);
  }
  return res.json();
}

export async function fetchDocumentChunks(
  documentId: string,
  limit = 100
): Promise<DocumentChunksResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/documents/${encodeURIComponent(documentId)}/chunks?limit=${limit}`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Failed to load chunks (${res.status})`);
  }
  return res.json();
}

export async function reindexDocument(
  documentId: string,
  options: { chunkSize: number; chunkOverlap: number }
): Promise<DocumentUploadResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/documents/${encodeURIComponent(documentId)}/reindex`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chunk_size: options.chunkSize,
        chunk_overlap: options.chunkOverlap,
      }),
    }
  );
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Re-index failed (${res.status})`);
  }
  return res.json();
}

export async function fetchChatSessions(): Promise<ChatSessionListResponse> {
  const res = await fetch(`${API_BASE_URL}/api/chats`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch chat history (${res.status})`);
  }
  return res.json();
}

export async function fetchChatSession(
  sessionId: string
): Promise<ChatSessionDetail> {
  const res = await fetch(
    `${API_BASE_URL}/api/chats/${encodeURIComponent(sessionId)}`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    throw new Error(`Failed to load chat session (${res.status})`);
  }
  return res.json();
}

export async function deleteChatSession(sessionId: string): Promise<void> {
  const res = await fetch(
    `${API_BASE_URL}/api/chats/${encodeURIComponent(sessionId)}`,
    { method: "DELETE" }
  );
  if (!res.ok) {
    throw new Error(`Failed to delete chat session (${res.status})`);
  }
}

export async function runRetrievalEvaluation(
  payload: EvalRequest
): Promise<EvalResponse> {
  const res = await fetch(`${API_BASE_URL}/api/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Evaluation failed (${res.status})`);
  }
  return res.json();
}

export function uploadDocumentWithProgress(
  file: File,
  options: { chunkSize: number; chunkOverlap: number },
  onProgress: (percent: number, stage: "uploading" | "indexing") => void
): Promise<DocumentUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/documents/upload`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) {
        const transferPct = Math.round((event.loaded / event.total) * 75);
        onProgress(transferPct, transferPct >= 75 ? "indexing" : "uploading");
      }
    };

    xhr.upload.onload = () => {
      onProgress(85, "indexing");
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress(100, "indexing");
        try {
          resolve(JSON.parse(xhr.responseText) as DocumentUploadResponse);
        } catch {
          reject(new Error("Invalid response from server."));
        }
      } else {
        try {
          const parsed = JSON.parse(xhr.responseText);
          reject(new Error(parsed.detail || `Upload failed (${xhr.status})`));
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`));
        }
      }
    };

    xhr.onerror = () => {
      reject(new Error("Network error while uploading document. Is the backend running?"));
    };

    const formData = new FormData();
    formData.append("file", file);
    formData.append("chunk_size", String(options.chunkSize));
    formData.append("chunk_overlap", String(options.chunkOverlap));
    xhr.send(formData);
  });
}
