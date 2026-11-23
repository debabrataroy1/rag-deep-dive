
import logging
import httpx

from typing import Any
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log
)

from app.config import settings


logger = logging.getLogger(__name__)


class MedusaAPIError(Exception):

    def __init__(
        self,
        message: str,
        status_code: int | None = None
    ):
        self.message = message
        self.status_code = status_code

        super().__init__(message)


def should_retry(error: BaseException) -> bool:

    if not isinstance(error, MedusaAPIError):
        return False

    if error.status_code is None:
        return True

    return (
        error.status_code == 429
        or error.status_code >= 500
    )


class MedusaClient:

    def __init__(self, client: httpx.AsyncClient):

        self.client = client

    @retry(
        retry=retry_if_exception(should_retry),
        stop=stop_after_attempt(3),
        wait=wait_exponential(
            multiplier=1,
            min=1,
            max=5
        ),
        before_sleep=before_sleep_log(
            logger,
            logging.WARNING
        ),
        reraise=True
    )
    async def get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None
    ) -> dict[str, Any]:

        try:

            response = await self.client.get(
                endpoint,
                params=params
            )

            response.raise_for_status()

            return response.json()

        except httpx.HTTPStatusError as error:

            status_code = error.response.status_code

            logger.error(
                "Medusa API HTTP error: endpoint=%s status=%s",
                endpoint,
                status_code
            )

            raise MedusaAPIError(
                message=f"Medusa API returned HTTP {status_code}",
                status_code=status_code
            ) from error

        except httpx.RequestError as error:

            logger.warning(
                "Medusa connection error: endpoint=%s error=%s",
                endpoint,
                type(error).__name__
            )

            raise MedusaAPIError(
                message="Unable to connect to Medusa"
            ) from error

        except ValueError as error:

            raise MedusaAPIError(
                message="Invalid JSON response from Medusa"
            ) from error
