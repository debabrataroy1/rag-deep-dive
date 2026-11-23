from typing import Any

from app.security.models import Principal


SENSITIVE_ACTIONS = {"order_cancel"}


def evaluate_sensitive_action(
    *,
    intent: str,
    principal: Principal,
    confirmed: bool,
) -> dict[str, Any]:
    """
    Human-approval gate for destructive/sensitive commerce actions.
    """

    if intent not in SENSITIVE_ACTIONS:
        return {
            "required": False,
            "approved": True,
            "action": intent,
        }

    if principal.role not in {"customer", "support", "admin"}:
        return {
            "required": True,
            "approved": False,
            "action": intent,
            "reason": "Authentication required for sensitive actions",
        }

    if not confirmed:
        return {
            "required": True,
            "approved": False,
            "action": intent,
            "reason": (
                "Confirmation required. Resubmit with "
                "confirm_sensitive_action=true to proceed."
            ),
        }

    return {
        "required": True,
        "approved": True,
        "action": intent,
        "approved_by": principal.role,
    }
