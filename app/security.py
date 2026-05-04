"""Inbound auth: trust caller identity from edge-gateway via signed headers."""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from fastapi import Header, HTTPException, status

from app.config import get_settings

settings = get_settings()


@dataclass(frozen=True)
class CallerIdentity:
    user_id: str
    email: str
    request_id: str


def _expected_sig(user_id: str, email: str, request_id: str) -> str:
    payload = f"{user_id}\n{email}\n{request_id}".encode()
    return hmac.new(
        settings.INTERNAL_HMAC_SECRET.encode(), payload, hashlib.sha256
    ).hexdigest()


def require_gateway_user(
    x_user_id: str = Header(...),
    x_user_email: str = Header(...),
    x_user_sig: str = Header(...),
    x_request_id: str = Header(default=""),
) -> CallerIdentity:
    """Verifies the HMAC signature attached by edge-gateway. End-user traffic
    must arrive through the gateway — services never trust raw user headers."""
    expected = _expected_sig(x_user_id, x_user_email, x_request_id)
    if not hmac.compare_digest(expected, x_user_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid_user_signature",
        )
    return CallerIdentity(user_id=x_user_id, email=x_user_email, request_id=x_request_id)


def require_internal_api_key(x_internal_api_key: str = Header(default="")) -> None:
    """Service-to-service auth for /internal/* endpoints."""
    if not hmac.compare_digest(x_internal_api_key, settings.INTERNAL_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="internal_api_key_required",
        )
