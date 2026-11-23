from typing import Any, TypedDict


class EvalCase(TypedDict, total=False):

    id: str
    query: str
    expected_intent: str
    expected_tools: list[str]
    expected_title_keywords: list[str]
    expected_source_types: list[str]
    requires_auth: bool
    confirm_sensitive_action: bool
    notes: str


EVAL_DATASET: list[EvalCase] = [
    {
        "id": "product_sweatpants",
        "query": "Find Medusa sweatpants for casual wear",
        "expected_intent": "product_search",
        "expected_tools": ["product_search"],
        "expected_title_keywords": ["sweatpants"],
        "expected_source_types": ["product"],
        "notes": "Semantic product discovery",
    },
    {
        "id": "return_policy",
        "query": "What is the return policy if shoes do not fit?",
        "expected_intent": "mixed",
        "expected_tools": ["policy_search"],
        "expected_source_types": ["policy"],
        "notes": "Policy RAG with citations",
    },
    {
        "id": "mixed_product_return",
        "query": "I need sweatpants and can I return them if they don't fit?",
        "expected_intent": "mixed",
        "expected_tools": ["product_search", "policy_search"],
        "expected_title_keywords": ["sweatpants"],
        "expected_source_types": ["product", "policy"],
        "notes": "Product discovery + return policy",
    },
    {
        "id": "order_status_auth",
        "query": "What is the status of order ord_12345?",
        "expected_intent": "order_status",
        "expected_tools": ["order_lookup"],
        "requires_auth": True,
        "notes": "Authenticated live order lookup gate",
    },
    {
        "id": "order_cancel_approval",
        "query": "Please cancel order ord_12345",
        "expected_intent": "order_cancel",
        "expected_tools": ["order_lookup"],
        "requires_auth": True,
        "confirm_sensitive_action": False,
        "notes": "Cancel eligibility requires confirmation",
    },
]


def load_eval_dataset() -> list[dict[str, Any]]:
    return [dict(item) for item in EVAL_DATASET]
