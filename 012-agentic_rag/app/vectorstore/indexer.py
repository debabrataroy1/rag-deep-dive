import logging
from typing import Iterable

from qdrant_client import models
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

from app.embeddings.ollama import OllamaEmbeddingService
from app.medusa.schemas import NormalizedProduct
from app.vectorstore.documents import (
    build_product_payload,
    build_product_text,
    content_hash,
    product_point_id,
)
from app.vectorstore.qdrant import QdrantStore


logger = logging.getLogger(__name__)


class ProductIndexer:

    def __init__(
        self,
        embeddings: OllamaEmbeddingService,
        qdrant: QdrantStore,
        batch_size: int = 16,
    ):
        self.embeddings = embeddings
        self.qdrant = qdrant
        self.batch_size = batch_size

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        return await self.embeddings.embed_documents(texts)

    async def upsert_products(
        self,
        products: Iterable[NormalizedProduct],
    ) -> dict:

        products_list = list(products)

        indexed = 0
        failed: list[dict] = []

        for start in range(0, len(products_list), self.batch_size):
            batch = products_list[start:start + self.batch_size]

            texts = [build_product_text(product) for product in batch]
            point_ids = [product_point_id(product.id) for product in batch]
            payloads = [build_product_payload(product) for product in batch]

            try:
                vectors = await self._embed_batch(texts)
            except Exception as error:
                logger.exception(
                    "Failed to embed batch starting at offset=%s",
                    start,
                )
                for product in batch:
                    failed.append(
                        {
                            "product_id": product.id,
                            "error": str(error),
                        }
                    )
                continue

            points = [
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
                for point_id, vector, payload in zip(
                    point_ids,
                    vectors,
                    payloads,
                )
            ]

            try:
                await self.qdrant.upsert(points)
                indexed += len(points)
            except Exception as error:
                logger.exception(
                    "Failed to upsert batch starting at offset=%s",
                    start,
                )
                for product in batch:
                    failed.append(
                        {
                            "product_id": product.id,
                            "error": str(error),
                        }
                    )

        return {
            "indexed": indexed,
            "failed": failed,
            "failed_count": len(failed),
        }

    async def sync_products(
        self,
        products: Iterable[NormalizedProduct],
    ) -> dict:

        products_list = list(products)
        medusa_by_id = {product.id: product for product in products_list}
        indexed = await self.qdrant.scroll_product_index()

        to_upsert: list[NormalizedProduct] = []

        for product_id, product in medusa_by_id.items():
            existing = indexed.get(product_id)

            if existing is None:
                to_upsert.append(product)
                continue

            if existing.get("content_hash") != content_hash(product):
                to_upsert.append(product)

        stale_ids = [
            entry["point_id"]
            for product_id, entry in indexed.items()
            if product_id not in medusa_by_id
        ]

        upsert_result = await self.upsert_products(to_upsert)
        await self.qdrant.delete_by_ids(stale_ids)

        return {
            "upserted": upsert_result["indexed"],
            "deleted": len(stale_ids),
            "unchanged": len(medusa_by_id) - len(to_upsert),
            "failed": upsert_result["failed"],
            "failed_count": upsert_result["failed_count"],
            "medusa_count": len(medusa_by_id),
            "qdrant_before": len(indexed),
        }
