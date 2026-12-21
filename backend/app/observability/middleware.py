import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.observability.metrics import (
    http_active_requests,
    http_error_requests_total,
    http_request_duration_seconds,
    http_requests_total,
)


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.url.path in {"/metrics", "/api/v1/health"}:
            return await call_next(request)
        http_active_requests.inc()
        started = time.monotonic()
        status_class = "5xx"
        route = "unmatched"
        try:
            response = await call_next(request)
            status_class = f"{response.status_code // 100}xx"
            scoped_route = request.scope.get("route")
            route = (
                getattr(scoped_route, "path", None)
                if scoped_route is not None
                and hasattr(scoped_route, "path")
                else "unmatched"
            )
            return response
        finally:
            duration = time.monotonic() - started
            http_active_requests.dec()
            http_requests_total.labels(
                request.method,
                route,
                status_class,
            ).inc()
            http_request_duration_seconds.labels(
                request.method,
                route,
            ).observe(duration)
            if status_class in {"4xx", "5xx"}:
                http_error_requests_total.labels(
                    request.method,
                    route,
                    status_class,
                ).inc()
