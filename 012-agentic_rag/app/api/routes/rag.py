from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.embeddings.ollama import OllamaEmbeddingService
from app.llm.ollama import OllamaChatService
from app.rag.models import RagAnswer
from app.rag.pipeline import RagPipeline
from app.vectorstore.qdrant import QdrantStore


router = APIRouter(
    prefix="/rag",
    tags=["RAG"],
)


class RagAskRequest(BaseModel):

    query: str = Field(..., min_length=1)
    retrieve_k: int | None = Field(default=None, ge=1, le=30)
    top_k: int | None = Field(default=None, ge=1, le=10)


def get_embeddings(request: Request) -> OllamaEmbeddingService:
    return request.app.state.embeddings


def get_qdrant(request: Request) -> QdrantStore:
    return request.app.state.qdrant


def get_chat(request: Request) -> OllamaChatService:
    return request.app.state.chat


@router.post("/answer", response_model=RagAnswer)
async def rag_answer(
    body: RagAskRequest,
    embeddings: OllamaEmbeddingService = Depends(get_embeddings),
    qdrant: QdrantStore = Depends(get_qdrant),
    chat: OllamaChatService = Depends(get_chat),
):

    pipeline = RagPipeline(
        embeddings=embeddings,
        qdrant=qdrant,
        chat=chat,
    )

    return await pipeline.answer(
        query=body.query,
        retrieve_k=body.retrieve_k,
        top_k=body.top_k,
    )
