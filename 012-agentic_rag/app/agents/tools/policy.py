import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS_DIR = ROOT / "documents"


def _score_document(query: str, text: str) -> float:
    terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not terms:
        return 0.0

    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    overlap = len(terms & tokens)
    return overlap / max(len(terms), 1)


async def policy_search_tool(
    *,
    query: str,
    limit: int = 3,
    **_: Any,
) -> dict[str, Any]:

    if not DOCUMENTS_DIR.exists():
        return {
            "tool": "policy_search",
            "results": [],
            "error": "No policy documents found",
        }

    scored = []

    for path in sorted(DOCUMENTS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        score = _score_document(query, text)

        # Boost obvious policy filenames.
        name = path.stem.lower()
        if any(term in name for term in ("return", "shipping", "faq")):
            if any(term in query.lower() for term in ("return", "refund", "ship", "delivery", "cancel", "faq")):
                score += 0.35

        scored.append(
            {
                "document_type": "policy",
                "title": path.stem.replace("_", " ").title(),
                "path": str(path.relative_to(ROOT)),
                "source": "documents",
                "score": round(score, 4),
                "excerpt": text.strip()[:1200],
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)

    return {
        "tool": "policy_search",
        "query": query,
        "results": scored[:limit],
    }
