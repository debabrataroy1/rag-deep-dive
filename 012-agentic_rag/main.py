import logging

import httpx

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.config import settings
from app.api.routes.products import router as products_router
from app.api.routes.search import router as search_router
from app.api.routes.rag import router as rag_router
from app.api.routes.chat import router as chat_router
from app.api.routes.conversations import router as conversations_router
from app.embeddings.ollama import OllamaEmbeddingService
from app.llm.ollama import OllamaChatService
from app.persistence.conversations import ConversationStore
from app.security.audit import AuditLogger
from app.vectorstore.qdrant import QdrantStore


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger = logging.getLogger(__name__)

    logger.info("Starting Medusa Agentic RAG application")

    embeddings = OllamaEmbeddingService()
    chat = OllamaChatService()
    qdrant = QdrantStore()
    conversation_store = ConversationStore(settings.SQLITE_PATH)
    audit_logger = AuditLogger(settings.SQLITE_PATH)

    await qdrant.initialize()
    await conversation_store.initialize()
    await audit_logger.initialize()

    app.state.embeddings = embeddings
    app.state.chat = chat
    app.state.qdrant = qdrant
    app.state.conversation_store = conversation_store
    app.state.audit_logger = audit_logger

    async with httpx.AsyncClient(
        base_url=settings.MEDUSA_BASE_URL.rstrip("/"),
        headers={
            "x-publishable-api-key": settings.MEDUSA_PUBLISHABLE_KEY,
            "Content-Type": "application/json"
        },
        timeout=httpx.Timeout(
            30.0,
            connect=5.0
        ),
        limits=httpx.Limits(
            max_connections=50,
            max_keepalive_connections=20
        )
    ) as http_client:

        app.state.medusa_http_client = http_client

        yield

    await embeddings.close()
    await chat.close()
    await qdrant.close()

    logger.info("Shutting down Medusa Agentic RAG application")


app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.APP_DEBUG,
    lifespan=lifespan
)


app.include_router(
    products_router,
    prefix=settings.API_PREFIX
)

app.include_router(
    search_router,
    prefix=settings.API_PREFIX
)

app.include_router(
    rag_router,
    prefix=settings.API_PREFIX
)

app.include_router(
    chat_router,
    prefix=settings.API_PREFIX
)

app.include_router(
    conversations_router,
    prefix=settings.API_PREFIX
)


@app.get("/health")
async def health_check():

    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "environment": settings.APP_ENV
    }
