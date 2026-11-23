from fastapi import APIRouter, Depends, Query, Request

from app.embeddings.ollama import OllamaEmbeddingService
from app.vectorstore.qdrant import QdrantStore


router = APIRouter(
    prefix="/search",
    tags=["Search"],
)


def get_embeddings(request: Request) -> OllamaEmbeddingService:
    return request.app.state.embeddings


def get_qdrant(request: Request) -> QdrantStore:
    return request.app.state.qdrant


@router.get("")
async def search_products(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=20),
    embeddings: OllamaEmbeddingService = Depends(get_embeddings),
    qdrant: QdrantStore = Depends(get_qdrant),
):

    vector = await embeddings.embed_query(q)

    results = await qdrant.search(
        vector=vector,
        limit=limit,
        document_type="product",
    )

    return {
        "query": q,
        "results": [
            {
                "score": point.score,
                "payload": point.payload,
            }
            for point in results.points
        ],
    }
