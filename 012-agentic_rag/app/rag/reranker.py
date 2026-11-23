import re

from app.rag.models import RetrievedDocument
from app.rag.query import ProcessedQuery


class LexicalReranker:
    """Lightweight hybrid reranker: vector score + keyword overlap."""

    def rerank(
        self,
        processed: ProcessedQuery,
        documents: list[RetrievedDocument],
        top_k: int = 5,
    ) -> list[RetrievedDocument]:

        if not documents:
            return []

        query_terms = set(processed.keywords)
        if processed.category_hint:
            query_terms.add(processed.category_hint.lower())

        reranked: list[RetrievedDocument] = []

        for document in documents:
            text = " ".join(
                [
                    document.title,
                    document.description or "",
                    " ".join(document.categories),
                    " ".join(document.tags),
                ]
            ).lower()

            tokens = set(re.findall(r"[a-z0-9]+", text))
            overlap = len(query_terms & tokens)
            coverage = overlap / max(len(query_terms), 1)

            category_boost = 0.0
            if processed.category_hint:
                hint = processed.category_hint.lower()
                if hint in text:
                    category_boost = 0.1

            hybrid = (0.7 * document.score) + (0.3 * coverage) + category_boost

            updated = document.model_copy(
                update={"rerank_score": hybrid}
            )
            reranked.append(updated)

        reranked.sort(
            key=lambda item: item.rerank_score or item.score,
            reverse=True,
        )

        return reranked[:top_k]
