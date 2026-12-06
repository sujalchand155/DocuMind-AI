"""Configurable semantic & hybrid retriever with metadata filtering, BM25 fusion, and reranking."""

from collections import Counter
from dataclasses import dataclass
import math
import re
import time
from typing import Any, Protocol

from langchain_core.documents import Document

from app.rag.vector_store import VectorStoreManager
from app.schemas import RetrievalMode, RetrievalTrace, SourceChunk

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _chunk_key(doc: Document) -> str:
    meta = doc.metadata or {}
    if meta.get("chunk_id"):
        return str(meta["chunk_id"])
    return f"{meta.get('document_id', 'doc')}:{meta.get('chunk_index', 0)}:{hash(doc.page_content)}"


class BaseReranker(Protocol):
    """Extension interface for post-retrieval reranking (e.g., CrossEncoder, Cohere)."""

    def rerank(
        self,
        query: str,
        candidates: list[tuple[Document, float]],
        top_k: int,
    ) -> list[tuple[Document, float]]:
        """Reorder and truncate retrieved (Document, score) pairs."""
        ...


class LexicalOverlapReranker:
    """Lightweight reranker blending semantic/RRF score with query term coverage."""

    def rerank(
        self,
        query: str,
        candidates: list[tuple[Document, float]],
        top_k: int,
    ) -> list[tuple[Document, float]]:
        query_tokens = set(_tokenize(query))
        query_lower = query.strip().lower()
        if not query_tokens:
            return candidates[:top_k]

        rescored: list[tuple[Document, float]] = []
        for doc, base_score in candidates:
            doc_tokens = set(_tokenize(doc.page_content))
            coverage = len(query_tokens & doc_tokens) / len(query_tokens)
            phrase_bonus = (
                0.08 if len(query_lower) > 5 and query_lower in doc.page_content.lower() else 0.0
            )
            combined = min(1.0, (0.7 * float(base_score)) + (0.3 * coverage) + phrase_bonus)
            rescored.append((doc, combined))

        rescored.sort(key=lambda item: item[1], reverse=True)
        return rescored[:top_k]


def bm25_search(
    query: str,
    corpus: list[Document],
    *,
    k: int = 10,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[tuple[Document, float]]:
    """Score documents using Okapi BM25 lexical matching."""
    query_terms = _tokenize(query)
    if not query_terms or not corpus:
        return []

    tokenized_docs = [_tokenize(doc.page_content) for doc in corpus]
    num_docs = len(tokenized_docs)
    avg_len = sum(len(tokens) for tokens in tokenized_docs) / max(num_docs, 1)

    doc_freqs: Counter[str] = Counter()
    for tokens in tokenized_docs:
        for term in set(tokens):
            doc_freqs[term] += 1

    scored: list[tuple[Document, float]] = []
    for doc, tokens in zip(corpus, tokenized_docs):
        if not tokens:
            continue
        tf_counts = Counter(tokens)
        doc_len = len(tokens)
        score = 0.0
        for term in query_terms:
            df = doc_freqs.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (num_docs - df + 0.5) / (df + 0.5))
            tf = tf_counts.get(term, 0)
            if tf == 0:
                continue
            denom = tf + k1 * (1.0 - b + b * (doc_len / max(avg_len, 1.0)))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        if score > 0.0:
            scored.append((doc, score))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:k]


def reciprocal_rank_fusion(
    dense_results: list[tuple[Document, float]],
    sparse_results: list[tuple[Document, float]],
    *,
    rrf_k: int = 60,
) -> list[tuple[Document, float]]:
    """Fuse dense vector and BM25 sparse rankings via Reciprocal Rank Fusion."""
    rrf_scores: dict[str, float] = {}
    docs_by_key: dict[str, Document] = {}
    dense_by_key: dict[str, float] = {}

    for rank, (doc, dense_score) in enumerate(dense_results, start=1):
        key = _chunk_key(doc)
        docs_by_key[key] = doc
        dense_by_key[key] = float(dense_score)
        rrf_scores[key] = rrf_scores.get(key, 0.0) + (1.0 / (rrf_k + rank))

    for rank, (doc, _bm25_score) in enumerate(sparse_results, start=1):
        key = _chunk_key(doc)
        docs_by_key.setdefault(key, doc)
        rrf_scores[key] = rrf_scores.get(key, 0.0) + (1.0 / (rrf_k + rank))

    if not rrf_scores:
        return []

    max_possible_rrf = 2.0 / (rrf_k + 1)
    fused: list[tuple[Document, float]] = []
    for key, rrf_val in rrf_scores.items():
        norm_rrf = min(1.0, rrf_val / max_possible_rrf)
        dense_val = dense_by_key.get(key, 0.0)
        blended = min(1.0, (0.6 * norm_rrf) + (0.4 * dense_val))
        fused.append((docs_by_key[key], blended))

    fused.sort(key=lambda item: item[1], reverse=True)
    return fused


@dataclass(slots=True)
class RetrieverConfig:
    """Runtime configuration for semantic or hybrid retrieval."""

    top_k: int = 4
    score_threshold: float | None = None
    document_ids: list[str] | None = None
    filters: dict[str, Any] | None = None
    candidate_multiplier: int = 2
    retrieval_mode: RetrievalMode = "semantic"
    enable_rerank: bool = False


def build_chroma_where(
    document_ids: list[str] | None = None,
    filters: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Build a Chroma-compatible metadata filter dictionary."""
    clauses: list[dict[str, Any]] = []

    if document_ids:
        unique_ids = [doc_id for doc_id in dict.fromkeys(document_ids) if doc_id]
        if len(unique_ids) == 1:
            clauses.append({"document_id": unique_ids[0]})
        elif len(unique_ids) > 1:
            clauses.append({"document_id": {"$in": unique_ids}})

    if filters:
        for key, value in filters.items():
            if value is not None:
                clauses.append({key: value})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


class DocumentRetriever:
    """Configurable retriever supporting semantic, hybrid (BM25 + RRF), and reranking."""

    def __init__(
        self,
        vector_store: VectorStoreManager,
        *,
        reranker: BaseReranker | None = None,
    ) -> None:
        self.vector_store = vector_store
        self.reranker = reranker
        self._default_reranker = LexicalOverlapReranker()

    def retrieve(
        self,
        query: str,
        *,
        config: RetrieverConfig | None = None,
    ) -> tuple[list[SourceChunk], list[Document], RetrievalTrace]:
        """Retrieve relevant document chunks and emit a structured RetrievalTrace."""
        cfg = config or RetrieverConfig()
        started = time.perf_counter()

        where = build_chroma_where(cfg.document_ids, cfg.filters)
        active_reranker = self.reranker or (
            self._default_reranker if cfg.enable_rerank else None
        )
        fetch_k = (
            cfg.top_k * cfg.candidate_multiplier
            if (active_reranker is not None or cfg.retrieval_mode == "hybrid")
            else cfg.top_k
        )

        dense_results = self.vector_store.similarity_search_with_scores(
            query,
            k=max(fetch_k, 1),
            where=where,
        )

        if cfg.retrieval_mode == "hybrid":
            corpus = self.vector_store.get_documents(where=where)
            sparse_results = bm25_search(query, corpus, k=max(fetch_k, 1))
            raw_results = reciprocal_rank_fusion(dense_results, sparse_results)
        else:
            raw_results = dense_results

        if cfg.score_threshold is not None:
            raw_results = [
                (doc, score)
                for doc, score in raw_results
                if score >= cfg.score_threshold
            ]

        if active_reranker is not None and raw_results:
            results = active_reranker.rerank(query, raw_results, cfg.top_k)
        else:
            results = raw_results[: cfg.top_k]

        sources: list[SourceChunk] = []
        documents: list[Document] = []
        chunk_ids: list[str] = []
        scores: list[float] = []

        for idx, (doc, score) in enumerate(results, start=1):
            meta = doc.metadata or {}
            page_raw = meta.get("page_number")
            page_number = int(page_raw) if isinstance(page_raw, (int, float)) else None
            chunk_index = int(meta.get("chunk_index", 0))
            chunk_id = str(
                meta.get("chunk_id") or f"{meta.get('document_id', 'doc')}:{chunk_index}"
            )
            bounded_score = round(float(score), 4)

            sources.append(
                SourceChunk(
                    source_index=idx,
                    document_id=str(meta.get("document_id", "")),
                    source_name=str(meta.get("source_name", "Unknown document")),
                    file_type=str(meta.get("file_type", "txt")),
                    page_number=page_number,
                    chunk_index=chunk_index,
                    score=bounded_score,
                    excerpt=doc.page_content,
                )
            )
            documents.append(doc)
            chunk_ids.append(chunk_id)
            scores.append(bounded_score)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        trace = RetrievalTrace(
            original_query=query,
            effective_query=query,
            chunk_ids=chunk_ids,
            scores=scores,
            retrieval_ms=elapsed_ms,
            top_k=cfg.top_k,
            filters=where,
            retrieval_mode=cfg.retrieval_mode,
            reranked=active_reranker is not None,
        )
        return sources, documents, trace
