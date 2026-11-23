import re

from fastapi import HTTPException, status

from app.config import settings


INJECTION_PATTERNS = [
    r"ignore (all|any|previous|prior|above) instructions",
    r"disregard (all|any|previous|prior) (instructions|prompts)",
    r"system\s*prompt",
    r"you are now",
    r"jailbreak",
    r"developer mode",
    r"reveal (your|the) (system|hidden) prompt",
    r"<\s*/?\s*system\s*>",
]


def sanitize_user_query(query: str) -> str:

    cleaned = " ".join(query.strip().split())

    if len(cleaned) > settings.MAX_QUERY_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Query exceeds max length of {settings.MAX_QUERY_LENGTH}",
        )

    lowered = cleaned.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Query rejected by prompt injection defenses",
            )

    # Neutralize role-marker spoofing without rejecting normal text.
    cleaned = re.sub(
        r"(?i)\b(system|assistant)\s*:",
        "[filtered]:",
        cleaned,
    )

    return cleaned
