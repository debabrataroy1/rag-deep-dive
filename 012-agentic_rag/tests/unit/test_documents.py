from app.medusa.schemas import NormalizedProduct
from app.vectorstore.documents import (
    build_product_payload,
    build_product_text,
    product_point_id,
)


def test_stable_point_ids():
    first = product_point_id("prod_123")
    second = product_point_id("prod_123")
    assert first == second
    assert first != product_point_id("prod_456")


def test_product_document_payload():
    product = NormalizedProduct(
        id="prod_123",
        title="Running Shoes",
        handle="running-shoes",
        description="Lightweight cushioned shoes",
        categories=["shoes"],
        tags=["running"],
    )

    text = build_product_text(product)
    payload = build_product_payload(product)

    assert "Running Shoes" in text
    assert payload["product_id"] == "prod_123"
    assert payload["document_type"] == "product"
    assert payload["source"] == "medusa"
    assert "content_hash" in payload
