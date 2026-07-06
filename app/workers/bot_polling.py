"""
Точка входа для локальной разработки бота через long polling.
В продакшене используется webhook (см. app/api/v1/webhook.py) —
polling и webhook не должны запускаться одновременно на один и тот же бот.
"""
import asyncio

from app.bot.loader import bot, dispatcher
from app.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


async def main() -> None:
    configure_logging()
    logger.info("bot_polling_started")
    await bot.delete_webhook(drop_pending_updates=True)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
