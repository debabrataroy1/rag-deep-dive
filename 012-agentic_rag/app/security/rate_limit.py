import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, status

from app.config import settings
from app.security.auth import get_principal
from app.security.models import Principal


class InMemoryRateLimiter:

    def __init__(self):
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:

        now = time.time()
        bucket = self._hits[key]

        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()

        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
            )

        bucket.append(now)


rate_limiter = InMemoryRateLimiter()


async def enforce_rate_limit(
    request: Request,
    principal: Principal = Depends(get_principal),
) -> Principal:

    if settings.SECURITY_ENABLED:
        host = request.client.host if request.client else "unknown"
        identity = principal.key_id or host

        rate_limiter.check(
            key=f"api:{identity}",
            limit=settings.RATE_LIMIT_PER_MINUTE,
            window_seconds=60,
        )

    request.state.principal = principal
    return principal
