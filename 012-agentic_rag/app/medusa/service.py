
from app.medusa.client import MedusaClient
from app.medusa.normalizer import ProductNormalizer


class MedusaProductService:
    def __init__(self, client: MedusaClient):
        self.client = client

    async def get_products(self, limit: int = 20, offset: int = 0):
        response = await self.client.get(
            "/store/products",
            params={"limit": limit, "offset": offset}
        )

        products = [
            ProductNormalizer.normalize(product)
            for product in response.get("products", [])
        ]

        return {
            "products": products,
            "count": response.get("count", len(products)),
            "offset": response.get("offset", offset),
            "limit": response.get("limit", limit)
        }

    async def get_product(self, product_id: str):
        response = await self.client.get(
            f"/store/products/{product_id}"
        )

        product = response.get("product")

        if not product:
            raise ValueError(f"Product not found: {product_id}")

        return ProductNormalizer.normalize(product)

    async def get_all_products(
        self,
        page_size: int = 100,
        max_products: int | None = None
    ):
        if not 1 <= page_size <= 100:
            raise ValueError("page_size must be between 1 and 100")

        products_by_id = {}
        offset = 0
        total_count = None

        while True:
            response = await self.client.get(
                "/store/products",
                params={
                    "limit": page_size,
                    "offset": offset
                }
            )

            raw_products = response.get("products", [])
            total_count = response.get("count", total_count)

            if not raw_products:
                break

            for raw_product in raw_products:
                product = ProductNormalizer.normalize(raw_product)

                # Use product ID to avoid duplicate records.
                products_by_id[product.id] = product

                if (
                    max_products is not None
                    and len(products_by_id) >= max_products
                ):
                    return list(products_by_id.values())[:max_products]

            # Advance by the number actually returned.
            offset += len(raw_products)

            if total_count is not None and offset >= total_count:
                break

            # A short page usually means there are no more results.
            if len(raw_products) < page_size:
                break

        return list(products_by_id.values())
