from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage

from app.core.config import settings

bot = Bot(
    token=settings.TELEGRAM_BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)

storage = RedisStorage.from_url(settings.REDIS_URL)
dispatcher = Dispatcher(storage=storage)


def register_all() -> None:
    """Регистрирует все хендлеры и middlewares. Вызывается один раз при старте."""
    from app.bot.handlers import history, purchase, start, support  # noqa: PLC0415
    from app.bot.middlewares.logging_middleware import LoggingMiddleware  # noqa: PLC0415
    from app.bot.middlewares.throttling_middleware import ThrottlingMiddleware  # noqa: PLC0415
    from app.bot.middlewares.user_middleware import UserMiddleware  # noqa: PLC0415

    dispatcher.update.middleware(LoggingMiddleware())
    dispatcher.update.middleware(ThrottlingMiddleware())
    dispatcher.update.middleware(UserMiddleware())

    dispatcher.include_router(start.router)
    dispatcher.include_router(purchase.router)
    dispatcher.include_router(history.router)
    dispatcher.include_router(support.router)


register_all()
