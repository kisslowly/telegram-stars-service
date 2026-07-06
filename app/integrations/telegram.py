"""
Тонкая обёртка над Telegram Bot API для операций, специфичных для этого
сервиса: инвойсы (в т.ч. Stars/XTR), подтверждение pre-checkout,
возвраты и отправка сообщений.

Архитектурные решения:
1. **Dependency Injection**: класс принимает `httpx.AsyncClient` опционально.
   Позволяет переиспользовать клиент (connection pooling) и внедрять
   мок-клиент для тестов. Токен также можно передать динамически —
   поддержка multi-bot без привязки к глобальному settings.
2. **Flood Control (HTTP 429)**: aiogram `TelegramRetryAfter` перехватывается
   и делает асинхронный sleep на `retry_after` секунд с повторной попыткой.
3. **Reraise**: используется tenacity для TransportError (сетевые ошибки),
   а 429 обрабатывается отдельным retry-декоратором внутри `_call`.
"""
import asyncio
from typing import Any

import httpx
from aiogram.exceptions import TelegramRetryAfter
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"


class TelegramAPIError(Exception):
    def __init__(self, method: str, description: str, error_code: int | None = None):
        self.method = method
        self.description = description
        self.error_code = error_code
        super().__init__(f"Telegram API error in {method}: [{error_code}] {description}")


class StarsDeliveryNotConfigured(Exception):
    """Точка доставки Stars не настроена под реальный партнёрский API."""


class TelegramClient:
    """
    Клиент для Telegram Bot API.

    Принимает опциональный `httpx.AsyncClient` (DI) — если не передан,
    создаёт собственный. Токен можно передать явно или через settings.

    Все методы защищены от Flood Control (HTTP 429) через retry со sleep.
    """

    def __init__(
        self,
        token: str | None = None,
        client: httpx.AsyncClient | None = None,
        timeout: float = 15.0,
    ):
        self._token = token or settings.TELEGRAM_BOT_TOKEN
        self._base_url = f"{TELEGRAM_API_BASE}/bot{self._token}"
        self._client = client
        self._own_client = client is None  # Нужно ли закрывать клиент при чистке
        self._timeout = timeout

    async def _get_client(self) -> httpx.AsyncClient:
        """Возвращает HTTP-клиент (свой или внедрённый)."""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
            self._own_client = True
        return self._client

    async def close(self) -> None:
        """Закрывает собственный клиент (если был создан внутри)."""
        if self._own_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Базовый HTTP-вызов к Telegram API.

        Flood Control (429): перехватываем `TelegramRetryAfter`,
        ждём `retry_after` секунд (asyncio.sleep) и повторяем.
        Максимум 3 попытки, затем выбрасываем исключение.
        """
        last_exc: Exception | None = None
        max_attempts = 3

        for attempt in range(1, max_attempts + 1):
            client = await self._get_client()
            try:
                response = await client.post(f"{self._base_url}/{method}", json=payload)
                data = response.json()

                if not data.get("ok"):
                    error_code = data.get("error_code")
                    description = data.get("description", "unknown error")

                    # Обработка Flood Control (HTTP 429)
                    if error_code == 429:
                        retry_after = data.get("parameters", {}).get("retry_after", 5)
                        logger.warning(
                            "telegram_flood_control",
                            method=method,
                            retry_after=retry_after,
                            attempt=attempt,
                        )
                        await asyncio.sleep(float(retry_after))
                        last_exc = TelegramRetryAfter(
                            retry_after=retry_after,
                            method=method,
                        )
                        continue  # Повторяем попытку

                    raise TelegramAPIError(
                        method=method,
                        description=description,
                        error_code=error_code,
                    )

                return data["result"]

            except httpx.TransportError as exc:
                logger.error("telegram_transport_error", method=method, error=str(exc))
                last_exc = exc
                if attempt < max_attempts:
                    # Exponential backoff перед повторной попыткой
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise

        # Все попытки исчерпаны — выбрасываем последнее исключение
        raise TelegramAPIError(
            method=method,
            description=f"All {max_attempts} attempts failed: {last_exc}",
            error_code=429 if isinstance(last_exc, TelegramRetryAfter) else None,
        )

    async def create_invoice_link(
        self,
        title: str,
        description: str,
        payload: str,
        stars_amount: int,
    ) -> str:
        """
        Создаёт ссылку на инвойс для оплаты в Stars (currency=XTR).
        Для XTR provider_token не используется, а `prices` содержит
        единственный LabeledPrice с amount = количество Stars.
        """
        body = {
            "title": title,
            "description": description,
            "payload": payload,
            "currency": settings.TELEGRAM_STARS_CURRENCY,
            "prices": [{"label": title, "amount": stars_amount}],
        }
        if settings.TELEGRAM_STARS_CURRENCY != "XTR":
            body["provider_token"] = settings.TELEGRAM_PAYMENTS_PROVIDER_TOKEN
        return await self._call("createInvoiceLink", body)

    async def answer_pre_checkout_query(
        self, pre_checkout_query_id: str, ok: bool, error_message: str | None = None
    ) -> bool:
        body: dict[str, Any] = {"pre_checkout_query_id": pre_checkout_query_id, "ok": ok}
        if error_message:
            body["error_message"] = error_message
        return await self._call("answerPreCheckoutQuery", body)

    async def refund_star_payment(self, user_id: int, telegram_payment_charge_id: str) -> bool:
        """Возврат оплаты, совершённой в Stars (метод refundStarPayment)."""
        return await self._call(
            "refundStarPayment",
            {"user_id": user_id, "telegram_payment_charge_id": telegram_payment_charge_id},
        )

    async def send_message(self, chat_id: int, text: str, **kwargs: Any) -> dict[str, Any]:
        body = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", **kwargs}
        return await self._call("sendMessage", body)

    async def get_my_star_balance(self) -> int:
        result = await self._call("getMyStarBalance", {})
        return result.get("amount", 0)

    async def deliver_stars(self, telegram_id: int, stars_amount: int, reference: str) -> str:
        """
        Точка расширения доставки Stars клиенту. Не вызывает несуществующий
        метод Bot API — вместо этого делегирует в настраиваемый обработчик,
        который нужно реализовать под актуальный официальный механизм
        (партнёрский API Telegram/Fragment) перед запуском в продакшн.
        """
        raise StarsDeliveryNotConfigured(
            "Настройте app.integrations.telegram.TelegramClient.deliver_stars "
            "под актуальный официальный механизм выдачи Stars, прежде чем "
            "включать эту функцию в продакшене."
        )


def get_telegram_client(
    token: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> TelegramClient:
    """
    Фабрика для TelegramClient. Поддерживает Dependency Injection:
    можно передать готовый `httpx.AsyncClient` для переиспользования
    соединений или мок-клиент для тестов.
    """
    return TelegramClient(token=token, client=client)
