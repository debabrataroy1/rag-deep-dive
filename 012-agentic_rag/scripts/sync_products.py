#!/usr/bin/env python3
"""Synchronize Qdrant product index with live Medusa catalog."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.medusa.client import MedusaClient
from app.medusa.service import MedusaProductService
from app.vectorstore.indexer import ProductIndexer
from app.vectorstore.qdrant import QdrantStore


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("sync_products")


async def run(page_size: int, batch_size: int, max_products: int | None):

    embeddings = OllamaEmbeddingService()
    qdrant = QdrantStore()

    await qdrant.initialize()

    async with httpx.AsyncClient(
        base_url=settings.MEDUSA_BASE_URL.rstrip("/"),
        headers={
            "x-publishable-api-key": settings.MEDUSA_PUBLISHABLE_KEY,
            "Content-Type": "application/json",
        },
        timeout=httpx.Timeout(30.0, connect=5.0),
    ) as http_client:

        medusa = MedusaProductService(MedusaClient(http_client))
        products = await medusa.get_all_products(
            page_size=page_size,
            max_products=max_products,
        )

        logger.info("Fetched %s products from Medusa", len(products))

        indexer = ProductIndexer(
            embeddings=embeddings,
            qdrant=qdrant,
            batch_size=batch_size,
        )

        result = await indexer.sync_products(products)

    await embeddings.close()
    await qdrant.close()

    logger.info(
        "Sync complete: upserted=%s deleted=%s unchanged=%s failed=%s "
        "medusa=%s qdrant_before=%s",
        result["upserted"],
        result["deleted"],
        result["unchanged"],
        result["failed_count"],
        result["medusa_count"],
        result["qdrant_before"],
    )

    if result["failed"]:
        for item in result["failed"][:10]:
            logger.error(
                "Failed product_id=%s error=%s",
                item["product_id"],
                item["error"],
            )

    return result


def main():

    parser = argparse.ArgumentParser(
        description="Sync Medusa products into Qdrant"
    )
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-products", type=int, default=None)

    args = parser.parse_args()

    result = asyncio.run(
        run(
            page_size=args.page_size,
            batch_size=args.batch_size,
            max_products=args.max_products,
        )
    )

    if result["failed_count"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
