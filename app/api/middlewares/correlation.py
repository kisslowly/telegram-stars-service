"""
FastAPI middleware для сквозного Correlation ID.

Принимает X-Correlation-ID из HTTP-заголовка или генерирует новый UUID.
Устанавливает значение в contextvars для последующего логирования и аудита.
"""
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import correlation_id_ctx


class FastAPICorrelationMiddleware(BaseHTTPMiddleware):
    """Пробрасывает Correlation ID через все слои приложения."""

    async def dispatch(self, request: Request, call_next) -> Response:
        corr_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
        token = correlation_id_ctx.set(corr_id)
        try:
            response: Response = await call_next(request)
            response.headers["X-Correlation-ID"] = corr_id
            return response
        finally:
            correlation_id_ctx.reset(token)
