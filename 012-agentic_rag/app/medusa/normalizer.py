
# app/medusa/normalizer.py

from typing import Any

from app.medusa.schemas import (
    NormalizedProduct,
    ProductImage,
    ProductVariant
)


class ProductNormalizer:

    @staticmethod
    def normalize_image(image: dict) -> ProductImage | None:

        url = image.get("url")

        if not url:
            return None

        return ProductImage(url=url)

    @staticmethod
    def normalize_category(category: dict) -> str | None:

        return category.get("name")

    @staticmethod
    def normalize_variant(
        variant: dict
    ) -> ProductVariant:

        calculated_price = variant.get("calculated_price") or {}

        calculated_amount = calculated_price.get("calculated_amount")

        options = {}

        for option in variant.get("options", []):

            option_title = option.get("option", {}).get("title")
            option_value = option.get("value")

            if option_title and option_value:
                options[option_title] = option_value

        return ProductVariant(
            id=variant["id"],
            title=variant.get("title"),
            sku=variant.get("sku"),
            currency_code=calculated_price.get("currency_code"),
            calculated_price=calculated_amount,
            options=options
        )

    @classmethod
    def normalize(
        cls,
        product: dict[str, Any]
    ) -> NormalizedProduct:

        images = [
            cls.normalize_image(image)
            for image in product.get("images", [])
        ]

        categories = [
            cls.normalize_category(category)
            for category in product.get("categories", [])
        ]

        variants = [
            cls.normalize_variant(variant)
            for variant in product.get("variants", [])
        ]

        tags = [
            tag["value"]
            for tag in product.get("tags", [])
            if tag.get("value")
        ]

        return NormalizedProduct(
            id=product["id"],
            title=product["title"],
            handle=product["handle"],
            description=product.get("description"),
            subtitle=product.get("subtitle"),
            status=product.get("status"),
            thumbnail=product.get("thumbnail"),
            images=[
                image for image in images if image is not None
            ],
            categories=[
                category for category in categories if category
            ],
            variants=variants,
            tags=tags,
            metadata=product.get("metadata") or {}
        )
