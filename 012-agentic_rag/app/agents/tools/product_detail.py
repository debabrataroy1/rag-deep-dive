from typing import Any

from app.medusa.client import MedusaAPIError, MedusaClient
from app.medusa.service import MedusaProductService


async def product_detail_tool(
    *,
    product_ids: list[str],
    medusa_client: MedusaClient,
    **_: Any,
) -> dict[str, Any]:

    service = MedusaProductService(medusa_client)
    products = []
    errors = []

    for product_id in product_ids[:5]:
        try:
            product = await service.get_product(product_id)
            products.append(product.model_dump())
        except (MedusaAPIError, ValueError) as error:
            errors.append(
                {
                    "product_id": product_id,
                    "error": str(error),
                }
            )

    return {
        "tool": "product_detail",
        "products": products,
        "errors": errors,
    }
