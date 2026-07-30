from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from stockhub.core.config import get_settings
from stockhub.core.database import close_database
from stockhub.core.errors import install_exception_handlers
from stockhub.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from stockhub.core.redis import close_redis
from stockhub.modules.billing.router import router as billing_router
from stockhub.modules.catalog.router import router as catalog_router
from stockhub.modules.health.router import router as health_router
from stockhub.modules.identity.router import router as identity_router
from stockhub.modules.inventory.router import router as inventory_router
from stockhub.modules.notification.router import router as notification_router
from stockhub.modules.organization.router import router as organization_router
from stockhub.modules.realtime.router import router as realtime_router
from stockhub.modules.reporting.router import router as reporting_router
from stockhub.modules.sales.router import router as sales_router
from stockhub.modules.warehouse.router import router as warehouse_router
from stockhub.modules.workforce.router import router as workforce_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    yield
    await close_redis()
    await close_database()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Tenant-isolated transactional API for StockHub AI.",
    openapi_url=f"{settings.api_prefix}/openapi.json",
    docs_url=f"{settings.api_prefix}/docs",
    redoc_url=f"{settings.api_prefix}/redoc",
    lifespan=lifespan,
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key", "X-Request-ID"],
)
install_exception_handlers(app)

app.include_router(health_router)
app.include_router(identity_router, prefix=settings.api_prefix)
app.include_router(catalog_router, prefix=settings.api_prefix)
app.include_router(billing_router, prefix=settings.api_prefix)
app.include_router(inventory_router, prefix=settings.api_prefix)
app.include_router(notification_router, prefix=settings.api_prefix)
app.include_router(organization_router, prefix=settings.api_prefix)
app.include_router(warehouse_router, prefix=settings.api_prefix)
app.include_router(realtime_router, prefix=settings.api_prefix)
app.include_router(sales_router, prefix=settings.api_prefix)
app.include_router(workforce_router, prefix=settings.api_prefix)
app.include_router(reporting_router, prefix=settings.api_prefix)
