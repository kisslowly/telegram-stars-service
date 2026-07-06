from aiogram.types import Update
from fastapi import APIRouter, Header, HTTPException, Request, status

from app.bot.loader import bot, dispatcher
from app.core.config import settings
from app.core.redis import is_duplicate_webhook
from app.core.security import verify_telegram_webhook_secret

router = APIRouter(tags=["telegram"])


@router.post(settings.TELEGRAM_WEBHOOK_PATH, status_code=status.HTTP_200_OK)
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict:
    """
    Единая точка входа для Telegram webhook. Секретный токен и дедупликация
    update_id защищают от подделки запросов и повторной обработки.
    """
    verify_telegram_webhook_secret(x_telegram_bot_api_secret_token)

    raw_update = await request.json()
    update_id = str(raw_update.get("update_id", ""))
    if update_id and await is_duplicate_webhook(update_id):
        return {"ok": True, "duplicate": True}

    try:
        update = Update.model_validate(raw_update)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Некорректный update") from exc

    await dispatcher.feed_update(bot, update)
    return {"ok": True}
