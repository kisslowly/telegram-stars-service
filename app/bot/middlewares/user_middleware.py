from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

from app.core.db import AsyncSessionLocal
from app.repositories.user_repository import UserRepository


class UserMiddleware(BaseMiddleware):
    """Открывает сессию БД на update и подкладывает текущего пользователя в data."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user = None
        if isinstance(event, Update):
            if event.message:
                tg_user = event.message.from_user
            elif event.callback_query:
                tg_user = event.callback_query.from_user

        async with AsyncSessionLocal() as session:
            data["session"] = session
            if tg_user and not tg_user.is_bot:
                repo = UserRepository(session)
                user = await repo.get_or_create(tg_user.id, tg_user.username)
                await session.commit()
                data["db_user"] = user

            return await handler(event, data)
