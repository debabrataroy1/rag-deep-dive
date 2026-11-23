from typing import Any

from app.medusa.client import MedusaAPIError, MedusaClient
from app.medusa.service import MedusaProductService


async def inventory_price_tool(
    *,
    product_ids: list[str],
    medusa_client: MedusaClient,
    max_price: float | None = None,
    **_: Any,
) -> dict[str, Any]:

    service = MedusaProductService(medusa_client)
    items = []
    errors = []

    for product_id in product_ids[:5]:
        try:
            product = await service.get_product(product_id)

            variant_summaries = []
            min_price = None
            currency = None

            for variant in product.variants:
                price = variant.calculated_price
                if price is not None:
                    min_price = price if min_price is None else min(min_price, price)
                    currency = currency or variant.currency_code

                variant_summaries.append(
                    {
                        "variant_id": variant.id,
                        "title": variant.title,
                        "sku": variant.sku,
                        "currency_code": variant.currency_code,
                        "calculated_price": variant.calculated_price,
                        "options": variant.options,
                    }
                )

            within_budget = None
            if max_price is not None and min_price is not None:
                within_budget = min_price <= max_price

            items.append(
                {
                    "product_id": product.id,
                    "title": product.title,
                    "handle": product.handle,
                    "min_price": min_price,
                    "currency_code": currency,
                    "within_budget": within_budget,
                    "max_price_filter": max_price,
                    "variants": variant_summaries,
                    "availability_note": (
                        "Live variant prices from Medusa. "
                        "Detailed warehouse inventory may require additional Medusa modules."
                    ),
                }
            )

        except (MedusaAPIError, ValueError) as error:
            errors.append(
                {
                    "product_id": product_id,
                    "error": str(error),
                }
            )

    return {
        "tool": "inventory_price",
        "items": items,
        "errors": errors,
    }
