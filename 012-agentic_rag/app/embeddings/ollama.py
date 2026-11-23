from ollama import AsyncClient

from app.config import settings


class OllamaEmbeddingService:

    def __init__(self):

        self.model = settings.OLLAMA_EMBED_MODEL
        self.dimension = settings.EMBEDDING_DIMENSION

        self.client = AsyncClient(
            host=settings.OLLAMA_BASE_URL
        )

    async def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:

        if not texts:
            return []

        prepared = [
            f"search_document: {text}"
            for text in texts
        ]

        response = await self.client.embed(
            model=self.model,
            input=prepared,
        )

        embeddings = response["embeddings"]

        self._validate_dimensions(embeddings)

        return embeddings

    async def embed_query(
        self,
        query: str,
    ) -> list[float]:

        response = await self.client.embed(
            model=self.model,
            input=f"search_query: {query}",
        )

        embedding = response["embeddings"][0]

        self._validate_dimensions([embedding])

        return embedding

    def _validate_dimensions(self, embeddings):

        for embedding in embeddings:
            if len(embedding) != self.dimension:
                raise ValueError(
                    f"Expected {self.dimension} dimensions, "
                    f"received {len(embedding)}"
                )

    async def close(self):
        close = getattr(self.client, "close", None)
        if close is not None:
            result = close()
            if hasattr(result, "__await__"):
                await result
