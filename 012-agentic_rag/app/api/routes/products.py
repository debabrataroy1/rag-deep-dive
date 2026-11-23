
# app/api/routes/products.py
from fastapi import APIRouter, Depends, HTTPException, Query

from app.medusa.client import MedusaClient, MedusaAPIError
from app.medusa.dependencies import get_medusa_client
from app.medusa.service import MedusaProductService


router = APIRouter(
    prefix="/products",
    tags=["Products"]
)


@router.get("")
async def list_products(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    client: MedusaClient = Depends(get_medusa_client)
):

    try:

        service = MedusaProductService(client)

        return await service.get_products(
            limit=limit,
            offset=offset
        )

    except MedusaAPIError as error:

        raise HTTPException(
            status_code=502,
            detail=error.message
        )


@router.get("/{product_id}")
async def get_product(
    product_id: str,
    client: MedusaClient = Depends(get_medusa_client)
):

    try:

        service = MedusaProductService(client)

        return await service.get_product(product_id)

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except MedusaAPIError as error:

        raise HTTPException(
            status_code=(
                404 if error.status_code == 404 else 502
            ),
            detail=error.message
        )