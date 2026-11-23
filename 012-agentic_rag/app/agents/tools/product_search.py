from typing import Any

from app.embeddings.ollama import OllamaEmbeddingService
from app.rag.query import preprocess_query
from app.rag.reranker import LexicalReranker
from app.rag.retriever import ProductRetriever
from app.vectorstore.qdrant import QdrantStore


async def product_search_tool(
    *,
    query: str,
    embeddings: OllamaEmbeddingService,
    qdrant: QdrantStore,
    limit: int = 5,
    **_: Any,
) -> dict[str, Any]:

    processed = preprocess_query(query)
    retriever = ProductRetriever(embeddings, qdrant)
    documents = await retriever.retrieve(processed, limit=max(limit * 2, 8))
    ranked = LexicalReranker().rerank(processed, documents, top_k=limit)

    return {
        "tool": "product_search",
        "query": processed.original,
        "rewritten_query": processed.rewritten,
        "results": [
            {
                "product_id": doc.product_id,
                "title": doc.title,
                "description": doc.description,
                "handle": doc.handle,
                "categories": doc.categories,
                "score": doc.rerank_score or doc.score,
                "source": doc.source,
            }
            for doc in ranked
        ],
    }
