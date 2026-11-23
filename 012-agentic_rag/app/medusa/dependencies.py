
import httpx

from fastapi import Request

from app.medusa.client import MedusaClient


def get_medusa_client(request: Request) -> MedusaClient:

    http_client: httpx.AsyncClient = (
        request.app.state.medusa_http_client
    )

    return MedusaClient(http_client)
