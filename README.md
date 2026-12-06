# DocuMind AI

Professional document-based Retrieval-Augmented Generation (RAG) workspace built with **Next.js App Router**, **FastAPI**, **LangChain**, **ChromaDB**, **HuggingFace `sentence-transformers/all-MiniLM-L6-v2`**, and **Google Gemini (`langchain-google-genai`)**.

## Architecture

- **Frontend (`frontend/`):** Next.js App Router, TypeScript, Tailwind CSS, `shadcn/ui`-style components, Framer Motion, Lucide React, and `react-markdown` (`remark-gfm`).
- **Backend (`backend/`):** Python 3.12, FastAPI, Uvicorn, modular LangChain RAG pipeline:
  - `app/rag/document_loader.py` — `PyPDFLoader`, `Docx2txtLoader`, `TextLoader` with text normalization and 1-indexed page preservation.
  - `app/rag/text_splitter.py` — `RecursiveCharacterTextSplitter` with deterministic `chunk_index` / `chunk_id` metadata.
  - `app/rag/embeddings.py` — Cached `HuggingFaceEmbeddings` (`sentence-transformers/all-MiniLM-L6-v2`).
  - `app/rag/vector_store.py` — Persistent `langchain-chroma` (`Chroma`) vector store with cosine similarity & per-document deletion.
  - `app/rag/retriever.py` — Configurable semantic vector search, Hybrid (Vector + Okapi BM25 via Reciprocal Rank Fusion), metadata filtering, and `LexicalOverlapReranker`.
  - `app/rag/llm.py` — `ChatGoogleGenerativeAI` streaming client with model validation and exponential backoff rate-limit retries.
  - `app/rag/rag_pipeline.py` — End-to-end ingestion, conversational query rewriting (`GeminiQueryRewriter`), grounded `[Source N]` prompting, and SSE streaming.
  - `app/rag/evaluator.py` — Retrieval benchmark runner (`Hit Rate`, `MRR`, keyword coverage, latency).
  - `app/storage/` — Thread-safe atomic JSON stores for document metadata (`document_registry.py`) and chat history (`chat_history.py`).

## API Endpoints

- `GET /` & `GET /api/health` — API discovery, readiness, embedding model, document count, and supported Gemini models.
- `POST /api/documents/upload` — Upload and index `.pdf`, `.docx`, or `.txt` files with SHA-256 duplicate protection (`409 Conflict` unless `replace_existing=true`) and configurable `chunk_size` / `chunk_overlap`.
- `GET /api/documents` — List indexed documents.
- `GET /api/documents/{document_id}/chunks` — Inspect ordered indexed chunks and page numbers stored in ChromaDB.
- `POST /api/documents/{document_id}/reindex` — Re-split and re-embed an indexed document with updated chunk parameters.
- `DELETE /api/documents/{document_id}` — Delete document, vectors, and stored file.
- `POST /api/chat` — Stream grounded answers and source citations over Server-Sent Events (`sources`, `token`, `done`, `error`).
- `GET /api/chats`, `GET /api/chats/{session_id}`, `DELETE /api/chats/{session_id}` — Persistent conversation history management.
- `POST /api/evaluate` — Evaluate retrieval quality (`hit_rate`, `mrr`, `avg_keyword_coverage`, `avg_retrieval_ms`).

## Setup & Running Locally

### 1. Backend (Python 3.12 + `uv`)

1. Configure your Gemini API key in `backend/.env` (never commit `.env`):
   ```env
   GOOGLE_API_KEY=your_google_api_key_here
   ```
2. Install dependencies into `.venv` from `backend/`:
   ```powershell
   $env:UV_PROJECT_ENVIRONMENT = "..\.venv"
   uv sync
   ```
3. Run the API server from `backend/`:
   ```powershell
   ..\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   ```

### 2. Frontend (Next.js + `npm`)

1. Install packages and start the dev server from `frontend/`:
   ```powershell
   npm install
   npm run dev
   ```
2. Open `http://localhost:3000`.

## Verification

- **Backend tests:** Run `..\.venv\Scripts\pytest.exe -v` inside `backend/`.
- **Frontend checks:** Run `npx tsc --noEmit`, `npm run lint`, and `npm run build` inside `frontend/`.

## Deployment (Render Backend + Vercel Frontend)

1. **Backend on Render:**
   - Push this repository to GitHub (the included `render.yaml` + `backend/Dockerfile` configures CPU-only PyTorch, `uv`, pre-cached `all-MiniLM-L6-v2` weights, `/api/health` check, and a persistent disk at `/app/data`).
   - Create a Blueprint or Docker Web Service in Render (`Root Directory: backend`), set `GOOGLE_API_KEY` and `CORS_ORIGINS` (e.g. `https://your-app.vercel.app`).
2. **Frontend on Vercel:**
   - Import the repo in Vercel with **Root Directory** set to `frontend`.
   - Set `NEXT_PUBLIC_API_URL=https://your-render-service.onrender.com` and deploy.
   - Update `CORS_ORIGINS` in Render with your final Vercel URL.
