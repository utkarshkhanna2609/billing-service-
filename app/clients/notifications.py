"""HTTP client for notifications-service. Fire-and-forget event emission."""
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


class NotificationsClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.NOTIFICATIONS_SERVICE_URL,
            timeout=settings.HTTP_TIMEOUT_SECONDS,
            headers={"x-internal-api-key": settings.INTERNAL_API_KEY},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def emit(self, event: str, payload: dict[str, Any]) -> None:
        body = {"event": event, "payload": payload}
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(settings.HTTP_MAX_RETRIES + 1),
                wait=wait_exponential(multiplier=0.1, max=1.0),
                retry=retry_if_exception_type(
                    (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout)
                ),
                reraise=True,
            ):
                with attempt:
                    resp = await self._client.post("/internal/events", json=body)
                    resp.raise_for_status()
        except Exception as exc:
            # Notification failure must not break the user-facing request.
            logger.error("notifications_emit_failed", event=event, error=str(exc))


notifications_client = NotificationsClient()
