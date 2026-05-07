"""Injects tenant_id into Sentry scope on every request (§6)."""
import sentry_sdk
import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

log = structlog.get_logger()


class SentryTenantMiddleware(BaseHTTPMiddleware):
    """After the auth dependencies run, inject tenant_id as a Sentry tag."""

    async def dispatch(self, request: Request, call_next: object) -> Response:
        response: Response = await call_next(request)  # type: ignore[operator]
        tenant_id: str | None = getattr(request.state, "tenant_id", None)
        if tenant_id is not None:
            with sentry_sdk.configure_scope() as scope:
                scope.set_tag("tenant_id", str(tenant_id))
        return response
