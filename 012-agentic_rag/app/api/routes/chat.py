from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.agents.context import format_history
from app.agents.graph import run_agent
from app.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.llm.ollama import OllamaChatService
from app.medusa.client import MedusaClient
from app.medusa.dependencies import get_medusa_client
from app.persistence.conversations import ConversationStore
from app.security.audit import AuditLogger
from app.security.auth import is_authenticated, resolve_customer_id
from app.security.models import Principal
from app.security.prompt_guard import sanitize_user_query
from app.security.rate_limit import enforce_rate_limit
from app.vectorstore.qdrant import QdrantStore


router = APIRouter(
    prefix="/chat",
    tags=["Agent"],
)


class ChatRequest(BaseModel):

    query: str = Field(..., min_length=1)
    customer_id: str | None = Field(default=None, min_length=1)
    conversation_id: str | None = None
    confirm_sensitive_action: bool = False
    max_retries: int | None = Field(default=None, ge=0, le=3)


def get_embeddings(request: Request) -> OllamaEmbeddingService:
    return request.app.state.embeddings


def get_qdrant(request: Request) -> QdrantStore:
    return request.app.state.qdrant


def get_chat(request: Request) -> OllamaChatService:
    return request.app.state.chat


def get_conversation_store(request: Request) -> ConversationStore:
    return request.app.state.conversation_store


def get_audit_logger(request: Request) -> AuditLogger:
    return request.app.state.audit_logger


@router.post("")
async def chat_agent(
    body: ChatRequest,
    principal: Principal = Depends(enforce_rate_limit),
    embeddings: OllamaEmbeddingService = Depends(get_embeddings),
    qdrant: QdrantStore = Depends(get_qdrant),
    chat: OllamaChatService = Depends(get_chat),
    medusa_client: MedusaClient = Depends(get_medusa_client),
    store: ConversationStore = Depends(get_conversation_store),
    audit: AuditLogger = Depends(get_audit_logger),
):

    query = sanitize_user_query(body.query)
    customer_id = resolve_customer_id(principal, body.customer_id)
    conversation_id = body.conversation_id
    history_text = "No prior conversation."
    turn = 1

    if conversation_id and not customer_id:
        raise HTTPException(
            status_code=400,
            detail="Authenticated customer context is required for conversations",
        )

    if customer_id and not conversation_id:
        conversation = await store.create_conversation(customer_id=customer_id)
        conversation_id = conversation["id"]

    if customer_id and conversation_id:
        conversation = await store.get_conversation(
            conversation_id=conversation_id,
            customer_id=customer_id,
        )
        if conversation is None:
            await audit.log(
                actor_key=principal.key_id,
                actor_role=principal.role,
                customer_id=customer_id,
                action="conversation.access_denied",
                resource=conversation_id,
                success=False,
            )
            raise HTTPException(
                status_code=404,
                detail="Conversation not found for this customer",
            )

        try:
            messages = await store.get_messages(
                conversation_id=conversation_id,
                customer_id=customer_id,
                limit=settings.CONVERSATION_HISTORY_LIMIT,
            )
        except PermissionError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

        history_text = format_history(
            messages,
            max_messages=settings.CONVERSATION_HISTORY_LIMIT,
        )
        turn = len([m for m in messages if m["role"] == "user"]) + 1

        await store.add_message(
            conversation_id=conversation_id,
            customer_id=customer_id,
            role="user",
            content=query,
        )

    result = await run_agent(
        query=query,
        embeddings=embeddings,
        qdrant=qdrant,
        chat=chat,
        medusa_client=medusa_client,
        authenticated=is_authenticated(principal),
        confirm_sensitive_action=body.confirm_sensitive_action,
        principal_role=principal.role,
        max_retries=body.max_retries,
        history_text=history_text,
        customer_id=customer_id,
        conversation_id=conversation_id,
    )

    if customer_id and conversation_id:
        await store.add_message(
            conversation_id=conversation_id,
            customer_id=customer_id,
            role="assistant",
            content=result.get("answer") or "",
            metadata={
                "intent": result.get("intent"),
                "sources": result.get("sources") or [],
            },
        )

        checkpoint_state = {
            "intent": result.get("intent"),
            "plan": result.get("plan"),
            "evaluation": result.get("evaluation"),
            "sources": result.get("sources"),
            "needs_auth": result.get("needs_auth"),
            "needs_approval": result.get("needs_approval"),
            "answer": result.get("answer"),
        }

        checkpoint = await store.save_checkpoint(
            conversation_id=conversation_id,
            customer_id=customer_id,
            turn=turn,
            state=checkpoint_state,
        )
        result["checkpoint_id"] = checkpoint["id"]
        result["turn"] = turn

    result["conversation_id"] = conversation_id
    result["customer_id"] = customer_id
    result["principal"] = {
        "role": principal.role,
        "customer_id": principal.customer_id,
    }

    await audit.log(
        actor_key=principal.key_id,
        actor_role=principal.role,
        customer_id=customer_id,
        action="chat.invoke",
        resource=conversation_id,
        success=True,
        detail={
            "intent": result.get("intent"),
            "needs_auth": result.get("needs_auth"),
            "needs_approval": result.get("needs_approval"),
        },
    )

    return result
