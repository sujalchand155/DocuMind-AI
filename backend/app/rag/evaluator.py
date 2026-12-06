"""Retrieval evaluation runner for benchmarking semantic vs hybrid and reranked search."""

from app.rag.retriever import DocumentRetriever, RetrieverConfig
from app.schemas import EvalCaseResult, EvalRequest, EvalResponse


class RetrievalEvaluator:
    """Computes Hit Rate, MRR, keyword coverage, and latency over evaluation test cases."""

    def __init__(self, retriever: DocumentRetriever) -> None:
        self.retriever = retriever

    def evaluate(self, request: EvalRequest) -> EvalResponse:
        """Execute retrieval evaluation across all provided benchmark cases."""
        results: list[EvalCaseResult] = []

        for case in request.cases:
            cfg = RetrieverConfig(
                top_k=request.top_k,
                document_ids=request.document_ids,
                retrieval_mode=request.retrieval_mode,
                enable_rerank=request.enable_rerank,
            )
            sources, _docs, trace = self.retriever.retrieve(case.query, config=cfg)

            retrieved_doc_ids = [src.document_id for src in sources]
            combined_text = "\n".join(src.excerpt.lower() for src in sources)

            # Keyword coverage across expected keywords
            if case.expected_keywords:
                matched_kw = sum(
                    1 for kw in case.expected_keywords if kw.lower() in combined_text
                )
                keyword_coverage = matched_kw / len(case.expected_keywords)
            else:
                keyword_coverage = 1.0 if sources else 0.0

            # Reciprocal rank & hit based on expected_document_ids (or keyword match fallback)
            reciprocal_rank = 0.0
            if case.expected_document_ids:
                expected_set = set(case.expected_document_ids)
                for rank, src in enumerate(sources, start=1):
                    if src.document_id in expected_set:
                        reciprocal_rank = 1.0 / rank
                        break
            elif case.expected_keywords:
                for rank, src in enumerate(sources, start=1):
                    excerpt_lower = src.excerpt.lower()
                    if any(kw.lower() in excerpt_lower for kw in case.expected_keywords):
                        reciprocal_rank = 1.0 / rank
                        break
            else:
                reciprocal_rank = 1.0 if sources else 0.0

            hit = reciprocal_rank > 0.0
            top_score = float(sources[0].score or 0.0) if sources else 0.0

            results.append(
                EvalCaseResult(
                    query=case.query,
                    hit=hit,
                    reciprocal_rank=round(reciprocal_rank, 4),
                    keyword_coverage=round(keyword_coverage, 4),
                    top_score=round(top_score, 4),
                    retrieval_ms=trace.retrieval_ms,
                    retrieved_document_ids=retrieved_doc_ids,
                )
            )

        total = len(results)
        return EvalResponse(
            total_cases=total,
            hit_rate=round(sum(1 for r in results if r.hit) / total, 4),
            mrr=round(sum(r.reciprocal_rank for r in results) / total, 4),
            avg_keyword_coverage=round(
                sum(r.keyword_coverage for r in results) / total, 4
            ),
            avg_retrieval_ms=round(sum(r.retrieval_ms for r in results) / total, 2),
            retrieval_mode=request.retrieval_mode,
            reranked=request.enable_rerank,
            results=results,
        )
