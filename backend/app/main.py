from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import sentry_sdk
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.api.router import router
from app.config import Settings
from app.core.exceptions import (
    AccountDeactivatedError,
    AuthenticationError,
    AuthorizationError,
    CarbonPlatformError,
    ModeViolationError,
    NotFoundError,
    TenantIsolationError,
)
from app.core.observability import configure_logging, configure_otel
from app.jobs.aging import degrade_aged_profiles
from app.jobs.pod_sync import enqueue_due_pod_syncs
from app.middleware.logging import RequestCorrelationMiddleware
from app.middleware.sentry import SentryTenantMiddleware

configure_logging()

settings = Settings()

if settings.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        traces_sample_rate=0.1,
        environment=settings.app_env,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_otel(app, settings.otel_service_name, settings.otel_exporter_otlp_endpoint)
    scheduler = AsyncIOScheduler()
    scheduler.add_job(degrade_aged_profiles, "interval", days=1)
    scheduler.add_job(enqueue_due_pod_syncs, "interval", minutes=5)
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(
    title="Carbon Optimization Platform",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.all_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SentryTenantMiddleware)
app.add_middleware(RequestCorrelationMiddleware)

app.include_router(router)


@app.get("/metrics", include_in_schema=False, tags=["ops"])
async def prometheus_metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/healthz", tags=["ops"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(AccountDeactivatedError)
async def _handle_account_deactivated_error(
    request: Request, exc: AccountDeactivatedError
) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "type": "https://errors.carbonplatform.io/account-deactivated",
            "title": "Account Deactivated",
            "status": 403,
            "detail": str(exc),
            "code": "account_deactivated",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(AuthenticationError)
async def _handle_authentication_error(request: Request, exc: AuthenticationError) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={
            "type": "https://errors.carbonplatform.io/authentication-error",
            "title": "Unauthorized",
            "status": 401,
            "detail": str(exc),
            "code": "authentication_error",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(AuthorizationError)
async def _handle_authorization_error(request: Request, exc: AuthorizationError) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "type": "https://errors.carbonplatform.io/authorization-error",
            "title": "Forbidden",
            "status": 403,
            "detail": str(exc),
            "code": "authorization_error",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(ModeViolationError)
async def _handle_mode_violation(request: Request, exc: ModeViolationError) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "type": "https://errors.carbonplatform.io/mode-violation",
            "title": "Forbidden",
            "status": 403,
            "detail": str(exc),
            "code": "shadow_mode_restriction",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(NotFoundError)
async def _handle_not_found(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "type": "https://errors.carbonplatform.io/not-found",
            "title": "Not Found",
            "status": 404,
            "detail": str(exc),
            "code": "not_found",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(TenantIsolationError)
async def _handle_tenant_isolation(request: Request, exc: TenantIsolationError) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "type": "https://errors.carbonplatform.io/tenant-isolation",
            "title": "Forbidden",
            "status": 403,
            "detail": str(exc),
            "code": "tenant_isolation_error",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(CarbonPlatformError)
async def _handle_platform_error(request: Request, exc: CarbonPlatformError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "type": "https://errors.carbonplatform.io/bad-request",
            "title": "Bad Request",
            "status": 400,
            "detail": str(exc),
            "code": "bad_request",
        },
        media_type="application/problem+json",
    )


@app.exception_handler(Exception)
async def _handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    # Catch-all so unhandled errors go through FastAPI's ExceptionMiddleware
    # (which is inside CORSMiddleware). Without this, Starlette's outermost
    # ServerErrorMiddleware generates the 500 before CORS headers are added.
    log = __import__("structlog").get_logger()
    log.error("unhandled_exception", path=str(request.url.path), error=repr(exc))
    return JSONResponse(
        status_code=500,
        content={
            "type": "about:blank",
            "title": "Internal Server Error",
            "status": 500,
            "detail": "An unexpected error occurred.",
            "code": "internal_error",
        },
        media_type="application/problem+json",
    )
