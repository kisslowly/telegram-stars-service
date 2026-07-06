"""
Celery-задачи для работы с заказами (создание, генерация инвойсов).

Вынесены из хэндлеров aiogram для разгрузки Event Loop:
- пользователь получает мгновенный callback.answer()
- вся тяжёлая работа (создание заказа + Telegram API) идёт в фоне
- результат приходит пользователю через edit_message_text / send_message
"""
import asyncio
from typing import Any

from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.db import get_session_ctx
from app.integrations.telegram import TelegramAPIError
from app.schemas.order import OrderCreate
from app.services.order_service import OrderNotFoundError, OrderService

logger = get_task_logger(__name__)


@shared_task(
    name="app.tasks.order_tasks.task_process_order",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def task_process_order(
    self,
    telegram_id: int,
    stars_amount: int,
    chat_id: int | None = None,
    message_id: int | None = None,
) -> dict[str, Any] | None:
    """
    Создаёт заказ и генерирует инвойс. Запускается в Celery-воркере,
    а не в Event Loop aiogram-хэндлера.

    После успешного создания:
    - отправляет пользователю сообщение со ссылкой на оплату
    - или обновляет существующее сообщение (если передан message_id)

    При ошибке повторяет с экспоненциальной задержкой.
    """
    return asyncio.run(
        _async_process_order(self, telegram_id, stars_amount, chat_id, message_id)
    )


async def _async_process_order(
    self,
    telegram_id: int,
    stars_amount: int,
    chat_id: int | None,
    message_id: int | None,
) -> dict[str, Any] | None:
    async with get_session_ctx() as session:
        service = OrderService(session)
        try:
            order = await service.create_order(
                OrderCreate(telegram_id=telegram_id, stars_amount=stars_amount)
            )
            invoice_link = await service.create_invoice_link(order)

            # Отправляем пользователю ссылку на оплату
            from app.bot.keyboards.main_menu import pay_keyboard
            from app.bot.loader import bot

            text = (
                f"✅ Счёт на {stars_amount} ⭐ создан.\n"
                f"Нажмите кнопку ниже, чтобы оплатить."
            )
            if message_id and chat_id:
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=message_id,
                    text=text,
                    reply_markup=pay_keyboard(invoice_link),
                )
            else:
                await bot.send_message(
                    chat_id=telegram_id,
                    text=text,
                    reply_markup=pay_keyboard(invoice_link),
                )

            return {"order_id": order.id, "uuid": str(order.uuid), "invoice_link": invoice_link}

        except PermissionError:
            from app.bot.loader import bot

            error_text = "Ваш аккаунт заблокирован для покупок. Обратитесь в поддержку."
            if message_id and chat_id:
                await bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=error_text)
            else:
                await bot.send_message(chat_id=telegram_id, text=error_text)
            return None

        except TelegramAPIError as exc:
            logger.error("invoice_creation_failed", telegram_id=telegram_id, error=str(exc))
            backoff = 10 * (2 ** self.request.retries)
            raise self.retry(exc=exc, countdown=backoff)

        except Exception as exc:
            logger.error("order_processing_failed", telegram_id=telegram_id, error=str(exc))
            backoff = 10 * (2 ** self.request.retries)
            raise self.retry(exc=exc, countdown=backoff)