
import asyncio
from app.embeddings.ollama import OllamaEmbeddingService


async def main():

    service = OllamaEmbeddingService()

    try:
        text = (
            "Lightweight running shoes with "
            "comfortable cushioning for long distances"
        )

        vectors = await service.embed_documents([text])

        print("Embedding generated successfully")
        print("Dimensions:", len(vectors[0]))
        print("First five values:", vectors[0][:5])

        query_vector = await service.embed_query(
            "comfortable shoes for running"
        )

        print("Query dimensions:", len(query_vector))

    finally:
        await service.client.close()


if __name__ == "__main__":
    asyncio.run(main())
