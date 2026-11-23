from typing import Any


async def order_lookup_tool(
    *,
    order_id: str | None = None,
    authenticated: bool = False,
    intent: str | None = None,
    confirm_sensitive_action: bool = False,
    principal_role: str | None = None,
    **_: Any,
) -> dict[str, Any]:

    if not authenticated:
        return {
            "tool": "order_lookup",
            "needs_auth": True,
            "order_id": order_id,
            "message": (
                "Order lookup requires an authenticated customer session. "
                "Provide a valid X-API-Key for a customer, support, or admin principal."
            ),
        }

    if not order_id:
        return {
            "tool": "order_lookup",
            "needs_auth": False,
            "error": "order_id is required",
        }

    if intent == "order_cancel":
        if not confirm_sensitive_action:
            return {
                "tool": "order_lookup",
                "needs_auth": False,
                "needs_approval": True,
                "order_id": order_id,
                "message": (
                    "Order cancellation is a sensitive action and requires explicit "
                    "human confirmation. Resubmit with confirm_sensitive_action=true."
                ),
            }

        return {
            "tool": "order_lookup",
            "needs_auth": False,
            "needs_approval": False,
            "order_id": order_id,
            "approved_by": principal_role,
            "message": (
                f"Cancellation request for {order_id} is approved for submission. "
                "Live Medusa cancel execution can be wired to the customer order API next."
            ),
        }

    return {
        "tool": "order_lookup",
        "needs_auth": False,
        "order_id": order_id,
        "message": (
            f"Authenticated order lookup accepted for {order_id}. "
            "Live Medusa customer order status can be attached next."
        ),
    }
