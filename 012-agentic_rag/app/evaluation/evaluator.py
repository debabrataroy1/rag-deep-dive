import time
from typing import Any


def score_intent(actual: str | None, expected: str | None) -> bool:
    if not expected:
        return True
    return (actual or "") == expected


def score_tools(actual_tools: list[str], expected_tools: list[str]) -> bool:
    if not expected_tools:
        return True
    actual_set = set(actual_tools)
    return all(tool in actual_set for tool in expected_tools)


def score_title_keywords(
    sources: list[dict[str, Any]],
    keywords: list[str],
) -> bool:
    if not keywords:
        return True

    haystack = " ".join(
        str(source.get("title") or "")
        for source in sources
    ).lower()

    return any(keyword.lower() in haystack for keyword in keywords)


def score_source_types(
    sources: list[dict[str, Any]],
    expected_types: list[str],
) -> bool:
    if not expected_types:
        return True

    actual_types = {
        str(source.get("type") or "")
        for source in sources
    }
    return all(item in actual_types for item in expected_types)


def score_answer_grounding(answer: str | None, sources: list[dict[str, Any]]) -> bool:
    text = (answer or "").strip()
    if not text:
        return False

    if not sources:
        return True

    # Prefer explicit citations when sources exist.
    citation_ids = [str(source.get("id") or "") for source in sources if source.get("id")]
    if any(cid and f"[{cid}]" in text for cid in citation_ids):
        return True

    # Fallback: mention at least one source title token.
    for source in sources:
        title = str(source.get("title") or "").strip()
        if title and title.split()[0].lower() in text.lower():
            return True

    return False


def evaluate_case_result(
    case: dict[str, Any],
    result: dict[str, Any],
    latency_ms: float,
) -> dict[str, Any]:

    tools = [
        item.get("tool")
        for item in (result.get("tool_results") or [])
        if item.get("tool")
    ]
    sources = result.get("sources") or []

    checks = {
        "intent": score_intent(result.get("intent"), case.get("expected_intent")),
        "tools": score_tools(tools, case.get("expected_tools") or []),
        "title_keywords": score_title_keywords(
            sources,
            case.get("expected_title_keywords") or [],
        ),
        "source_types": score_source_types(
            sources,
            case.get("expected_source_types") or [],
        ),
        "grounding": score_answer_grounding(result.get("answer"), sources),
    }

    if case.get("confirm_sensitive_action") is False and case.get("id") == "order_cancel_approval":
        checks["needs_approval"] = bool(result.get("needs_approval"))

    if case.get("requires_auth") and case.get("id") == "order_status_auth":
        # When authenticated principal is used, needs_auth should be false.
        checks["auth_ok"] = result.get("needs_auth") is False

    passed = all(checks.values())

    return {
        "id": case.get("id"),
        "passed": passed,
        "checks": checks,
        "latency_ms": round(latency_ms, 2),
        "intent": result.get("intent"),
        "tools": tools,
        "source_count": len(sources),
    }


class Timer:

    def __enter__(self):
        self.start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.elapsed_ms = (time.perf_counter() - self.start) * 1000
