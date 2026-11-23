from app.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.llm.ollama import OllamaChatService
from app.rag.context import assign_citations, build_context, build_sources
from app.rag.generator import GroundedAnswerGenerator
from app.rag.models import RagAnswer
from app.rag.query import preprocess_query
from app.rag.reranker import LexicalReranker
from app.rag.retriever import ProductRetriever
from app.vectorstore.qdrant import QdrantStore


class RagPipeline:

    def __init__(
        self,
        embeddings: OllamaEmbeddingService,
        qdrant: QdrantStore,
        chat: OllamaChatService,
    ):
        self.retriever = ProductRetriever(embeddings, qdrant)
        self.reranker = LexicalReranker()
        self.generator = GroundedAnswerGenerator(chat)

    async def answer(
        self,
        query: str,
        retrieve_k: int | None = None,
        top_k: int | None = None,
    ) -> RagAnswer:

        retrieve_k = retrieve_k or settings.RAG_RETRIEVE_K
        top_k = top_k or settings.RAG_TOP_K

        processed = preprocess_query(query)

        documents = await self.retriever.retrieve(
            processed,
            limit=retrieve_k,
        )

        if settings.RAG_MIN_SCORE > 0:
            documents = [
                document
                for document in documents
                if document.score >= settings.RAG_MIN_SCORE
            ]

        ranked = self.reranker.rerank(
            processed,
            documents,
            top_k=top_k,
        )
        ranked = assign_citations(ranked)

        if not ranked:
            return RagAnswer(
                query=processed.original,
                rewritten_query=processed.rewritten,
                answer=(
                    "I could not find enough grounded product evidence "
                    "to answer that. Try a more specific product query."
                ),
                sources=[],
                documents=[],
            )

        context = build_context(ranked)
        answer = await self.generator.generate(
            query=processed.original,
            context=context,
        )

        return RagAnswer(
            query=processed.original,
            rewritten_query=processed.rewritten,
            answer=answer,
            sources=build_sources(ranked),
            documents=ranked,
        )
