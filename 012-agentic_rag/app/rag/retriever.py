from app.embeddings.ollama import OllamaEmbeddingService
from app.rag.models import RetrievedDocument
from app.rag.query import ProcessedQuery
from app.vectorstore.qdrant import QdrantStore


class ProductRetriever:

    def __init__(
        self,
        embeddings: OllamaEmbeddingService,
        qdrant: QdrantStore,
    ):
        self.embeddings = embeddings
        self.qdrant = qdrant

    async def retrieve(
        self,
        processed: ProcessedQuery,
        limit: int = 10,
    ) -> list[RetrievedDocument]:

        vector = await self.embeddings.embed_query(processed.rewritten)

        results = await self.qdrant.search(
            vector=vector,
            limit=limit,
            document_type=processed.document_type,
        )

        documents: list[RetrievedDocument] = []

        for point in results.points:
            payload = point.payload or {}

            documents.append(
                RetrievedDocument(
                    product_id=payload.get("product_id"),
                    document_type=payload.get("document_type", "product"),
                    title=payload.get("title") or "Untitled",
                    description=payload.get("description"),
                    handle=payload.get("handle"),
                    categories=payload.get("categories") or [],
                    tags=payload.get("tags") or [],
                    source=payload.get("source") or "medusa",
                    score=float(point.score or 0.0),
                )
            )

        return documents
