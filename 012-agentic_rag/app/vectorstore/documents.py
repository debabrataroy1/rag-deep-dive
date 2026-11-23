import hashlib
import uuid
from datetime import datetime, timezone

from app.medusa.schemas import NormalizedProduct

PRODUCT_NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


def product_point_id(product_id: str) -> str:
    """Deterministic UUID so upserts replace instead of duplicating."""
    return str(uuid.uuid5(PRODUCT_NAMESPACE, product_id))


def build_product_text(product: NormalizedProduct) -> str:
    parts = [
        product.title,
        product.subtitle or "",
        product.description or "",
        " ".join(product.categories),
        " ".join(product.tags),
    ]
    return "\n".join(part for part in parts if part).strip()


def content_hash(product: NormalizedProduct) -> str:
    raw = "|".join(
        [
            product.title,
            product.subtitle or "",
            product.description or "",
            ",".join(product.categories),
            ",".join(product.tags),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_product_payload(product: NormalizedProduct) -> dict:
    category_id = product.categories[0] if product.categories else None

    return {
        "product_id": product.id,
        "document_type": "product",
        "title": product.title,
        "description": product.description,
        "categories": product.categories,
        "category_id": category_id,
        "handle": product.handle,
        "tags": product.tags,
        "content_hash": content_hash(product),
        "source": "medusa",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
