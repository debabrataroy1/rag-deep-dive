from typing import Literal

from pydantic import BaseModel, Field


Role = Literal["anonymous", "customer", "support", "admin"]


class Principal(BaseModel):

    key_id: str
    role: Role = "anonymous"
    customer_id: str | None = None


class SensitiveActionRequest(BaseModel):

    action: Literal["order_cancel"]
    order_id: str = Field(..., min_length=1)
    conversation_id: str | None = None
    reason: str | None = None
    confirmed: bool = False
