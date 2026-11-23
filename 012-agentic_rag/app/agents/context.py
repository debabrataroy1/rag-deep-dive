from typing import Any


def format_history(
    messages: list[dict[str, Any]],
    max_messages: int = 8,
) -> str:

    if not messages:
        return "No prior conversation."

    recent = messages[-max_messages:]
    lines = []

    for message in recent:
        role = message.get("role", "user").upper()
        content = (message.get("content") or "").strip()
        if content:
            lines.append(f"{role}: {content}")

    return "\n".join(lines) if lines else "No prior conversation."


def build_contextual_query(
    query: str,
    messages: list[dict[str, Any]],
) -> str:
    """Keep the current user query primary; history is passed separately."""
    return query.strip()
