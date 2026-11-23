from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.persistence.conversations import ConversationStore
from app.security.audit import AuditLogger
from app.security.auth import ensure_role, resolve_customer_id
from app.security.models import Principal
from app.security.rate_limit import enforce_rate_limit


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


class CreateConversationRequest(BaseModel):

    customer_id: str | None = Field(default=None, min_length=1)
    metadata: dict = Field(default_factory=dict)


def get_conversation_store(request: Request) -> ConversationStore:
    return request.app.state.conversation_store


def get_audit_logger(request: Request) -> AuditLogger:
    return request.app.state.audit_logger


@router.post("")
async def create_conversation(
    body: CreateConversationRequest,
    principal: Principal = Depends(enforce_rate_limit),
    store: ConversationStore = Depends(get_conversation_store),
    audit: AuditLogger = Depends(get_audit_logger),
):

    ensure_role(principal, "customer", "support", "admin")
    customer_id = resolve_customer_id(principal, body.customer_id)

    if not customer_id:
        raise HTTPException(
            status_code=400,
            detail="customer_id is required",
        )

    conversation = await store.create_conversation(
        customer_id=customer_id,
        metadata=body.metadata,
    )

    await audit.log(
        actor_key=principal.key_id,
        actor_role=principal.role,
        customer_id=customer_id,
        action="conversation.create",
        resource=conversation["id"],
        success=True,
    )

    return conversation


@router.get("")
async def list_conversations(
    customer_id: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=20, ge=1, le=100),
    principal: Principal = Depends(enforce_rate_limit),
    store: ConversationStore = Depends(get_conversation_store),
):

    ensure_role(principal, "customer", "support", "admin")
    resolved = resolve_customer_id(principal, customer_id)

    if not resolved:
        raise HTTPException(
            status_code=400,
            detail="customer_id is required",
        )

    return {
        "customer_id": resolved,
        "conversations": await store.list_conversations(
            customer_id=resolved,
            limit=limit,
        ),
    }


@router.get("/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    customer_id: str | None = Query(default=None, min_length=1),
    principal: Principal = Depends(enforce_rate_limit),
    store: ConversationStore = Depends(get_conversation_store),
    audit: AuditLogger = Depends(get_audit_logger),
):

    ensure_role(principal, "customer", "support", "admin")
    resolved = resolve_customer_id(principal, customer_id)

    if not resolved:
        raise HTTPException(
            status_code=400,
            detail="customer_id is required",
        )

    conversation = await store.get_conversation(
        conversation_id=conversation_id,
        customer_id=resolved,
    )

    if conversation is None:
        await audit.log(
            actor_key=principal.key_id,
            actor_role=principal.role,
            customer_id=resolved,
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
            customer_id=resolved,
        )
    except PermissionError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    await audit.log(
        actor_key=principal.key_id,
        actor_role=principal.role,
        customer_id=resolved,
        action="conversation.read",
        resource=conversation_id,
        success=True,
    )

    return {
        **conversation,
        "messages": messages,
    }
