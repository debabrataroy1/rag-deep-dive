import json
import re
from typing import Any


INTENT_PATTERNS: list[tuple[str, list[str]]] = [
    ("order_cancel", [r"\bcancel (?:my )?order\b", r"\bcancellation\b"]),
    ("order_status", [r"\border status\b", r"\bwhere is my order\b", r"\btrack(?:ing)?\b"]),
    ("policy", [r"\breturn\b", r"\brefund\b", r"\bshipping\b", r"\bdelivery policy\b", r"\bfaq\b"]),
    ("product_compare", [r"\bcompare\b", r"\bvs\.?\b", r"\bdifference between\b"]),
    ("recommendation", [r"\brecommend\b", r"\bsuggest\b", r"\bunder\b.*\b(?:rs|inr|₹|\$)\b"]),
    ("product_detail", [r"\bspec(?:s|ification)?\b", r"\bdetails?\b about\b"]),
    ("product_search", [r"\bfind\b", r"\blooking for\b", r"\bneed\b", r"\bshow\b"]),
]


def rule_based_intent(query: str) -> str:

    lowered = query.lower()

    product_cues = (
        "shoe",
        "shirt",
        "pant",
        "jogger",
        "sweat",
        "sock",
        "hoodie",
        "buy",
        "need",
        "find",
    )
    policy_cues = ("return", "refund", "shipping", "delivery", "faq")

    if any(cue in lowered for cue in product_cues) and any(
        cue in lowered for cue in policy_cues
    ):
        return "mixed"

    for intent, patterns in INTENT_PATTERNS:
        if any(re.search(pattern, lowered) for pattern in patterns):
            return intent

    if any(cue in lowered for cue in policy_cues):
        return "policy"

    return "product_search"


def extract_max_price(query: str) -> float | None:

    patterns = [
        r"(?:under|below|less than)\s*₹\s*([0-9,]+)",
        r"(?:under|below|less than)\s*(?:rs\.?|inr)\s*([0-9,]+)",
        r"(?:under|below|less than)\s*\$\s*([0-9,]+)",
        r"(?:under|below|less than)\s*([0-9,]+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, query, flags=re.IGNORECASE)
        if match:
            return float(match.group(1).replace(",", ""))

    return None


def extract_order_id(query: str) -> str | None:

    match = re.search(r"\b(?:order[_\s-]?)?(ord_[a-z0-9]+)\b", query, flags=re.IGNORECASE)
    if match:
        return match.group(1)

    match = re.search(r"\border\s+#?([A-Za-z0-9_-]{6,})\b", query, flags=re.IGNORECASE)
    if match:
        return match.group(1)

    return None


def default_plan_for_intent(intent: str, query: str) -> dict[str, Any]:

    max_price = extract_max_price(query)
    order_id = extract_order_id(query)

    if intent == "policy":
        return {
            "tools": ["policy_search"],
            "product_ids": [],
            "search_query": query,
            "policy_query": query,
            "max_price": max_price,
            "order_id": order_id,
        }

    if intent in {"order_status", "order_cancel"}:
        return {
            "tools": ["order_lookup", "policy_search"],
            "product_ids": [],
            "search_query": query,
            "policy_query": query,
            "max_price": max_price,
            "order_id": order_id,
        }

    if intent == "product_compare":
        return {
            "tools": ["product_search", "product_detail", "inventory_price"],
            "product_ids": [],
            "search_query": query,
            "policy_query": "",
            "max_price": max_price,
            "order_id": order_id,
        }

    if intent == "mixed" or ("return" in query.lower() and any(
        word in query.lower() for word in ("shoe", "shirt", "pant", "product", "buy", "need")
    )):
        return {
            "tools": ["product_search", "inventory_price", "policy_search"],
            "product_ids": [],
            "search_query": query,
            "policy_query": query,
            "max_price": max_price,
            "order_id": order_id,
        }

    tools = ["product_search"]
    if max_price is not None or intent in {"recommendation", "product_detail"}:
        tools.append("inventory_price")

    if intent == "product_detail":
        tools.append("product_detail")

    return {
        "tools": tools,
        "product_ids": [],
        "search_query": query,
        "policy_query": "",
        "max_price": max_price,
        "order_id": order_id,
    }


def parse_json_object(text: str) -> dict[str, Any] | None:

    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return None

    try:
        data = json.loads(match.group(0))
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        return None

    return None
