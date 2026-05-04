from typing import Annotated

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.notifications import notifications_client
from app.config import get_settings
from app.db.models import Invoice
from app.db.session import get_session
from app.logging import logger

router = APIRouter()
settings = get_settings()
stripe.api_key = settings.STRIPE_API_KEY


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    stripe_signature: str = Header(default="", alias="stripe-signature"),
):
    """Stripe webhook receiver. Signature verification is mandatory — never
    trust the body alone, since the URL is publicly reachable."""
    raw = await request.body()
    try:
        event = stripe.Webhook.construct_event(
            payload=raw, sig_header=stripe_signature, secret=settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError) as exc:
        logger.warning("stripe_webhook_signature_failed", error=str(exc))
        raise HTTPException(status_code=400, detail="invalid_signature") from exc

    if event["type"] == "invoice.paid":
        invoice_obj = event["data"]["object"]
        stripe_invoice_id = invoice_obj["id"]
        result = await session.execute(
            select(Invoice).where(Invoice.stripe_invoice_id == stripe_invoice_id)
        )
        local_invoice = result.scalar_one_or_none()
        if local_invoice and local_invoice.status != "paid":
            local_invoice.status = "paid"
            await session.commit()
            await notifications_client.emit(
                "invoice.paid",
                {
                    "user_id": local_invoice.user_id,
                    "invoice_id": local_invoice.id,
                    "amount_cents": int(local_invoice.amount_cents),
                    "currency": local_invoice.currency,
                },
            )
    else:
        logger.info("stripe_event_ignored", type=event["type"])

    return {"received": True}
