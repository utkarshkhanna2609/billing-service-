from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ulid import ULID

from app.clients.identity import identity_client
from app.clients.notifications import notifications_client
from app.db.models import Invoice, Subscription
from app.db.session import get_session
from app.security import CallerIdentity, require_gateway_user

router = APIRouter()


class CreateSubscription(BaseModel):
    plan: str = Field(pattern="^(free|starter|pro|premium|enterprise)$")


class SubscriptionOut(BaseModel):
    id: str
    user_id: str
    plan: str
    status: str

    class Config:
        from_attributes = True


PLAN_PRICE_CENTS = {"free": 0, "starter": 1900, "pro": 4900, "enterprise": 19900}


@router.post(
    "/subscriptions",
    status_code=status.HTTP_201_CREATED,
    response_model=SubscriptionOut,
)
async def create_subscription(
    body: CreateSubscription,
    caller: Annotated[CallerIdentity, Depends(require_gateway_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    user = await identity_client.get_user(caller.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user_not_found")

    sub = Subscription(id=str(ULID()), user_id=caller.user_id, plan=body.plan, status="active")
    session.add(sub)
    await session.flush()

    price = PLAN_PRICE_CENTS[body.plan]
    if price > 0:
        invoice = Invoice(
            id=str(ULID()),
            subscription_id=sub.id,
            user_id=caller.user_id,
            amount_cents=Decimal(price),
            currency="usd",
            status="open",
        )
        session.add(invoice)

    await session.commit()

    await notifications_client.emit(
        "subscription.create",
        {"user_id": caller.user_id, "email": caller.email, "plan": body.plan, "subscription_id": sub.id},
    )
    return sub


@router.get("/subscriptions/me", response_model=list[SubscriptionOut])
async def list_my_subscriptions(
    caller: Annotated[CallerIdentity, Depends(require_gateway_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    user_id: str | None = None,
):
    target_id = user_id or caller.user_id
    result = await session.execute(
        select(Subscription).where(Subscription.user_id == target_id)
    )
    return list(result.scalars())
