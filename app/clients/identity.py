"""HTTP client for identity-service. Uses INTERNAL_API_KEY on /internal/*."""
from __future__ import annotations

from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.logging import logger

settings = get_settings()


class IdentityClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.IDENTITY_SERVICE_URL,
            timeout=settings.HTTP_TIMEOUT_SECONDS,
            headers={"x-internal-api-key": settings.INTERNAL_API_KEY},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_user(self, user_id: str) -> dict[str, Any] | None:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(settings.HTTP_MAX_RETRIES + 1),
            wait=wait_exponential(multiplier=0.1, max=1.0),
            retry=retry_if_exception_type(
                (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout)
            ),
            reraise=True,
        ):
            with attempt:
                resp = await self._client.get(f"/internal/users/{user_id}")
                if resp.status_code == 404:
                    return None
                resp.raise_for_status()
                return resp.json()
        return None  # unreachable, satisfies type checker

    async def healthcheck(self) -> bool:
        try:
            resp = await self._client.get("/healthz")
            return resp.status_code == 200
        except httpx.HTTPError as exc:
            logger.warning("identity_healthcheck_failed", error=str(exc))
            return False


identity_client = IdentityClient()
