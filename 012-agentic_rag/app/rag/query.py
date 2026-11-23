import re
from dataclasses import dataclass, field


FILLER_PATTERNS = [
    r"\bplease\b",
    r"\bcan you\b",
    r"\bcould you\b",
    r"\bi (?:am |'m )?looking for\b",
    r"\bi need\b",
    r"\bi want\b",
    r"\bshow me\b",
    r"\btell me about\b",
    r"\bwhat (?:are|is)\b",
]


@dataclass
class ProcessedQuery:

    original: str
    rewritten: str
    keywords: list[str] = field(default_factory=list)
    category_hint: str | None = None
    document_type: str = "product"


def preprocess_query(query: str) -> ProcessedQuery:

    cleaned = " ".join(query.strip().split())
    rewritten = cleaned

    for pattern in FILLER_PATTERNS:
        rewritten = re.sub(pattern, " ", rewritten, flags=re.IGNORECASE)

    rewritten = re.sub(r"[^\w\s\-₹$]", " ", rewritten)
    rewritten = " ".join(rewritten.split()).strip() or cleaned

    keywords = [
        token.lower()
        for token in re.findall(r"[A-Za-z0-9₹$]+", rewritten)
        if len(token) > 2
    ]

    category_hint = None
    category_match = re.search(
        r"\b(?:in|for|under)\s+(shoes|shirts|pants|socks|joggers|sweatpants|shorts)\b",
        cleaned,
        flags=re.IGNORECASE,
    )
    if category_match:
        category_hint = category_match.group(1).lower()

    return ProcessedQuery(
        original=cleaned,
        rewritten=rewritten,
        keywords=keywords,
        category_hint=category_hint,
        document_type="product",
    )
