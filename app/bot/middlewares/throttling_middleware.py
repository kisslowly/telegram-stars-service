from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

from app.core.config import settings
from app.core.redis import get_redis


class ThrottlingMiddleware(BaseMiddleware):
    """Простой rate limiter: не более N запросов в минуту на пользователя."""

    def __init__(self, limit_per_minute: int | None = None):
        self.limit = limit_per_minute or settings.RATE_LIMIT_PER_MINUTE

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = None
        if isinstance(event, Update):
            if event.message:
                user = event.message.from_user
            elif event.callback_query:
                user = event.callback_query.from_user

        if user is None:
            return await handler(event, data)

        client = get_redis()
        try:
            key = f"throttle:{user.id}"
            current = await client.incr(key)
            if current == 1:
                await client.expire(key, 60)
            if current > self.limit:
                return  # тихо игнорируем избыточные запросы
        finally:
            await client.aclose()

        return await handler(event, data)
