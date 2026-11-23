
# app/medusa/schemas.py

from pydantic import BaseModel, Field


class ProductImage(BaseModel):
    url: str


class ProductVariant(BaseModel):
    id: str
    title: str | None = None
    sku: str | None = None
    currency_code: str | None = None
    calculated_price: float | None = None
    options: dict[str, str] = Field(default_factory=dict)


class NormalizedProduct(BaseModel):

    id: str
    title: str
    handle: str

    description: str | None = None
    subtitle: str | None = None
    status: str | None = None

    thumbnail: str | None = None

    images: list[ProductImage] = Field(
        default_factory=list
    )

    categories: list[str] = Field(
        default_factory=list
    )

    variants: list[ProductVariant] = Field(
        default_factory=list
    )

    tags: list[str] = Field(
        default_factory=list
    )

    metadata: dict = Field(
        default_factory=dict
    )
