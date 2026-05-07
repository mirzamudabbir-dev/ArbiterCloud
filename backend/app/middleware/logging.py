"""Request correlation middleware: binds request_id and tenant_id to structlog context (§6)."""
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

log = structlog.get_logger()


class RequestCorrelationMiddleware(BaseHTTPMiddleware):
    """Per-request: generate request_id, bind to structlog, log HTTP event, set response header."""

    async def dispatch(self, request: Request, call_next: object) -> Response:
        request_id = str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        start = time.perf_counter()
        response: Response = await call_next(request)  # type: ignore[operator]
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        # tenant_id is set on request.state by auth dependencies after the first await
        tenant_id: str | None = getattr(request.state, "tenant_id", None)
        if tenant_id is not None:
            structlog.contextvars.bind_contextvars(tenant_id=str(tenant_id))

        log.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )

        response.headers["X-Request-ID"] = request_id
        return response
