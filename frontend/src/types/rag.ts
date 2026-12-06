export type FileType = "pdf" | "docx" | "txt";

export interface DocumentInfo {
  document_id: string;
  filename: string;
  file_type: FileType;
  file_size_bytes: number;
  page_count: number;
  chunk_count: number;
  chunk_size: number;
  chunk_overlap: number;
  uploaded_at: string;
}

export interface DocumentUploadResponse extends DocumentInfo {
  message: string;
}

export interface DocumentListResponse {
  documents: DocumentInfo[];
  total: number;
}

export interface DeleteDocumentResponse {
  document_id: string;
  deleted_chunks: number;
  status: "deleted";
}

export interface DocumentChunkView {
  chunk_id: string;
  chunk_index: number;
  page_number: number | null;
  content: string;
}

export interface DocumentChunksResponse {
  document: DocumentInfo;
  total_chunks: number;
  chunks: DocumentChunkView[];
}

export interface SourceChunk {
  source_index: number;
  document_id: string;
  source_name: string;
  file_type: string;
  page_number: number | null;
  chunk_index: number;
  score: number | null;
  excerpt: string;
}

export type RetrievalMode = "semantic" | "hybrid";

export interface RetrievalTrace {
  original_query: string;
  effective_query: string;
  chunk_ids: string[];
  scores: number[];
  retrieval_ms: number;
  top_k: number;
  filters: Record<string, unknown> | null;
  retrieval_mode?: RetrievalMode;
  reranked?: boolean;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  embedding_model: string;
  vector_store_ready: boolean;
  document_count: number;
  default_model: string;
  supported_models: string[];
  api_key_configured: boolean;
}

export interface RAGSettings {
  model: string;
  top_k: number;
  chunk_size: number;
  chunk_overlap: number;
  retrieval_mode: RetrievalMode;
  enable_rerank: boolean;
  enable_query_rewrite: boolean;
}

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: SourceChunk[];
  trace?: RetrievalTrace | null;
  model?: string;
  retrieval_ms?: number;
  generation_ms?: number;
  isStreaming?: boolean;
  error?: string | null;
}

export interface ChatSessionSummary {
  session_id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface StoredChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  sources: SourceChunk[];
  trace: RetrievalTrace | null;
  model: string | null;
  retrieval_ms: number | null;
  generation_ms: number | null;
}

export interface ChatSessionDetail extends ChatSessionSummary {
  messages: StoredChatMessage[];
}

export interface ChatSessionListResponse {
  sessions: ChatSessionSummary[];
  total: number;
}

export interface EvalTestCase {
  query: string;
  expected_keywords: string[];
  expected_document_ids: string[];
}

export interface EvalRequest {
  cases: EvalTestCase[];
  top_k: number;
  retrieval_mode: RetrievalMode;
  enable_rerank: boolean;
  document_ids: string[] | null;
}

export interface EvalCaseResult {
  query: string;
  hit: boolean;
  reciprocal_rank: number;
  keyword_coverage: number;
  top_score: number;
  retrieval_ms: number;
  retrieved_document_ids: string[];
}

export interface EvalResponse {
  total_cases: number;
  hit_rate: number;
  mrr: number;
  avg_keyword_coverage: number;
  avg_retrieval_ms: number;
  retrieval_mode: RetrievalMode;
  reranked: boolean;
  results: EvalCaseResult[];
}
