from typing import Annotated, Any, TypedDict


def merge_lists(left: list | None, right: list | None) -> list:
    return (left or []) + (right or [])


class AgentState(TypedDict, total=False):

    query: str
    history_text: str
    customer_id: str | None
    conversation_id: str | None
    intent: str
    plan: list[str]
    tool_results: Annotated[list[dict[str, Any]], merge_lists]
    evaluation: dict[str, Any]
    answer: str
    sources: list[dict[str, Any]]
    retries: int
    max_retries: int
    needs_auth: bool
    error: str | None
