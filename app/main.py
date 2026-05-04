from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.clients.identity import identity_client
from app.clients.notifications import notifications_client
from app.config import get_settings
from app.db.models import Base
from app.db.session import engine
from app.logging import configure_logging, logger
from app.routes.subscriptions import router as subscriptions_router
from app.routes.webhooks import router as webhooks_router

settings = get_settings()
configure_logging(settings.LOG_LEVEL)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Auto-create tables on first run for the demo. Real deployments use Alembic.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("billing_service_started", port=settings.PORT)
    try:
        yield
    finally:
        await identity_client.aclose()
        await notifications_client.aclose()
        await engine.dispose()


app = FastAPI(title="billing-service", lifespan=lifespan)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, object]:
    return {"status": "ok", "identity_reachable": await identity_client.healthcheck()}


# Routes mounted under /api/billing — the gateway proxies /api/billing/* here.
app.include_router(subscriptions_router, prefix="/api/billing")
app.include_router(webhooks_router, prefix="/api/billing")
