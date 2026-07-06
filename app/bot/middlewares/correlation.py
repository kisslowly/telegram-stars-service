"""
aiogram 3 middleware для сквозного Correlation ID.

Устанавливает correlation_id на основе update_id и actor_id из пользователя Telegram.
"""
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.core.logging import actor_id_ctx, correlation_id_ctx


class TelegramCorrelationMiddleware(BaseMiddleware):
    """Пробрасывает Correlation ID через Telegram-обработчики."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        update_id = getattr(event, "update_id", str(id(event)))
        correlation_id_ctx.set(f"tg-{update_id}")

        event_user = data.get("event_from_user")
        if event_user:
            actor_id_ctx.set(event_user.id)

        try:
            return await handler(event, data)
        finally:
            correlation_id_ctx.set("system")
            actor_id_ctx.set(None)