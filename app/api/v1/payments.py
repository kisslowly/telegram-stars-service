from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.redis import is_duplicate_webhook
from app.core.security import verify_telegram_webhook_secret
from app.schemas.payment import SuccessfulPayment
from app.services.payment_service import OrderForPaymentNotFoundError, PaymentService
from app.tasks.payment_tasks import task_send_stars_for_order

router = APIRouter(tags=["payments"])


@router.post("/payments/webhook", status_code=status.HTTP_200_OK)
async def payments_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict:
    """
    Отдельный webhook-эндпоинт для внешних платёжных провайдеров
    (если используются наравне с нативными Stars-инвойсами Telegram).
    Основная обработка successful_payment из Telegram происходит через
    /telegram/webhook (см. app/api/v1/webhook.py) и aiogram-хендлеры.
    """
    verify_telegram_webhook_secret(x_telegram_bot_api_secret_token)

    body = await request.json()
    update_id = str(body.get("update_id", ""))
    if update_id and await is_duplicate_webhook(f"payments:{update_id}"):
        return {"ok": True, "duplicate": True}

    message = body.get("message", {})
    successful_payment = message.get("successful_payment")
    if not successful_payment:
        return {"ok": True, "ignored": True}

    telegram_id = message.get("from", {}).get("id")
    payment_data = SuccessfulPayment(**successful_payment)

    service = PaymentService(session)
    try:
        order_id = await service.process_successful_payment(telegram_id, payment_data)
    except OrderForPaymentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    task_send_stars_for_order.delay(order_id)
    return {"ok": True}
