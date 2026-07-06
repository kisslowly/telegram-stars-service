from pydantic import BaseModel


class SuccessfulPayment(BaseModel):
    """Соответствует объекту Telegram Bot API `successful_payment`."""

    currency: str
    total_amount: int
    invoice_payload: str
    telegram_payment_charge_id: str
    provider_payment_charge_id: str | None = None


class TelegramWebhookUpdate(BaseModel):
    """Минимальная типизация входящего update от Telegram (полная валидация — в aiogram)."""

    update_id: int
    model_config = {"extra": "allow"}


class RefundRequest(BaseModel):
    order_uuid: str
    reason: str | None = None
