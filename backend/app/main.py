from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import router
from app.config import Settings
from app.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    CarbonPlatformError,
    ModeViolationError,
    NotFoundError,
    TenantIsolationError,
)
from app.core.observability import configure_logging
from app.jobs.aging import degrade_aged_profiles

configure_logging()

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(degrade_aged_profiles, "interval", days=1)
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
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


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


@app.get("/healthz", tags=["ops"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
