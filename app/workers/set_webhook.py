"""
Утилита для установки/снятия Telegram webhook. Запускать вручную при
деплое: `python -m app.workers.set_webhook set` или `... unset`.
"""
import asyncio
import sys

from app.bot.loader import bot
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def set_webhook() -> None:
    await bot.set_webhook(
        url=settings.TELEGRAM_WEBHOOK_URL,
        secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
        drop_pending_updates=True,
        allowed_updates=["message", "callback_query", "pre_checkout_query"],
    )
    logger.info("webhook_set", url=settings.TELEGRAM_WEBHOOK_URL)


async def unset_webhook() -> None:
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("webhook_unset")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "set"
    asyncio.run(set_webhook() if action == "set" else unset_webhook())
