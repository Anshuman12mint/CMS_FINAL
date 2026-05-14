from __future__ import annotations

import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


logger = logging.getLogger("cms.requests")


class RequestContextMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, requestIdHeaderName: str) -> None:
        super().__init__(app)
        self.requestIdHeaderName = requestIdHeaderName

    async def dispatch(self, request: Request, call_next):
        requestId = request.headers.get(self.requestIdHeaderName) or uuid4().hex
        request.state.requestId = requestId
        startedAt = perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            durationMs = (perf_counter() - startedAt) * 1000
            logger.exception(
                "request_failed request_id=%s method=%s path=%s duration_ms=%.2f",
                requestId,
                request.method,
                request.url.path,
                durationMs,
            )
            raise

        durationMs = (perf_counter() - startedAt) * 1000
        response.headers[self.requestIdHeaderName] = requestId
        logger.info(
            "request_completed request_id=%s method=%s path=%s status_code=%s duration_ms=%.2f",
            requestId,
            request.method,
            request.url.path,
            response.status_code,
            durationMs,
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

