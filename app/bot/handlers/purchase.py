from decimal import Decimal

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.main_menu import confirm_order_keyboard, pay_keyboard, stars_amount_keyboard
from app.bot.states.purchase_states import PurchaseStates
from app.core.logging import get_logger
from app.integrations.telegram import TelegramAPIError, get_telegram_client
from app.models.order import OrderStatus
from app.models.user import User
from app.schemas.order import MAX_STARS, MIN_STARS, OrderCreate
from app.schemas.payment import SuccessfulPayment
from app.services.notification_service import NotificationService
from app.services.order_service import OrderService
from app.services.payment_service import OrderForPaymentNotFoundError, PaymentService
from app.tasks.order_tasks import task_process_order
from app.tasks.payment_tasks import task_send_stars_for_order

router = Router(name="purchase")
logger = get_logger(__name__)


@router.callback_query(F.data == "menu:buy")
async def cb_start_purchase(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(PurchaseStates.choosing_amount)
    await callback.message.edit_text(
        "Сколько Stars хотите приобрести?", reply_markup=stars_amount_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "buy:amount:custom")
async def cb_custom_amount(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(PurchaseStates.entering_custom_amount)
    await callback.message.edit_text(f"Введите количество Stars ({MIN_STARS}-{MAX_STARS}):")
    await callback.answer()


@router.message(PurchaseStates.entering_custom_amount)
async def process_custom_amount(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not text.isdigit() or not (MIN_STARS <= int(text) <= MAX_STARS):
        await message.answer(f"Некорректное значение. Введите число от {MIN_STARS} до {MAX_STARS}.")
        return

    stars_amount = int(text)
    await state.set_state(PurchaseStates.confirming_order)
    await message.answer(
        f"Вы выбрали {stars_amount} ⭐. Подтвердить покупку?",
        reply_markup=confirm_order_keyboard(stars_amount),
    )


@router.callback_query(F.data.startswith("buy:amount:"))
async def cb_preset_amount(callback: CallbackQuery, state: FSMContext) -> None:
    stars_amount = int(callback.data.split(":")[-1])
    await state.set_state(PurchaseStates.confirming_order)
    await callback.message.edit_text(
        f"Вы выбрали {stars_amount} ⭐. Подтвердить покупку?",
        reply_markup=confirm_order_keyboard(stars_amount),
    )
    await callback.answer()


@router.callback_query(F.data == "buy:cancel")
async def cb_cancel_purchase(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Покупка отменена.")
    await callback.answer()


@router.callback_query(F.data.startswith("buy:confirm:"))
async def cb_confirm_purchase(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    """
    Хэндлер подтверждения покупки.
    Разгрузка Event Loop:
    1. Немедленно отвечаем callback.answer() — Telegram не ждёт.
    2. Тяжёлая логика (создание заказа + инвойс через Telegram API)
       делегируется в Celery-задачу `task_process_order`.
    3. Показываем пользователю индикатор ожидания.
    """
    stars_amount = int(callback.data.split(":")[-1])
    telegram_id = callback.from_user.id

    # Немедленный ответ Telegram — пользователь видит "запрос принят"
    await callback.answer("⏳ Создаём заказ...", show_alert=False)

    # Отправляем задачу в Celery — вся тяжёлая работа в фоне
    task_process_order.delay(telegram_id=telegram_id, stars_amount=stars_amount)

    # Обновляем сообщение на индикатор ожидания
    await callback.message.edit_text(
        "⏳ Создаём счёт на оплату...\n"
        "Пожалуйста, подождите немного. Результат появится в этом сообщении."
    )


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery, session: AsyncSession) -> None:
    """
    Атомарная проверка PreCheckoutQuery (Telegram требует ответ < 10 секунд).
    Использует SELECT FOR UPDATE для блокировки строки заказа — гарантирует,
    что два параллельных pre_checkout_query для одного заказа
    не приведут к двойной оплате.
    """
    from app.repositories.order_repository import OrderRepository

    repo = OrderRepository(session)

    # Атомарное чтение с SELECT FOR UPDATE — проверка статуса заказа
    order = await repo.get_by_invoice_payload_for_update(pre_checkout_query.invoice_payload)

    if not order:
        await pre_checkout_query.answer(ok=False, error_message="Заказ не найден или устарел.")
        logger.warning("pre_checkout_order_not_found", payload=pre_checkout_query.invoice_payload)
        return

    if order.status != OrderStatus.INVOICE_SENT:
        # Заказ уже оплачен, просрочен или отменён
        await pre_checkout_query.answer(
            ok=False,
            error_message="Этот заказ больше не действителен. Создайте новый.",
        )
        logger.warning("pre_checkout_invalid_status", order_id=order.id, status=order.status.value)
        return

    # Всё в порядке — подтверждаем оплату
    await pre_checkout_query.answer(ok=True)
    logger.info("pre_checkout_accepted", order_id=order.id)


@router.message(F.successful_payment)
async def process_successful_payment(message: Message, session: AsyncSession, state: FSMContext) -> None:
    payment_data = SuccessfulPayment(
        currency=message.successful_payment.currency,
        total_amount=message.successful_payment.total_amount,
        invoice_payload=message.successful_payment.invoice_payload,
        telegram_payment_charge_id=message.successful_payment.telegram_payment_charge_id,
        provider_payment_charge_id=message.successful_payment.provider_payment_charge_id,
    )

    payment_service = PaymentService(session)
    try:
        order_id = await payment_service.process_successful_payment(message.from_user.id, payment_data)
    except OrderForPaymentNotFoundError:
        await message.answer("Оплата получена, но заказ не найден. Обратитесь в поддержку.")
        return

    notifications = NotificationService(session)
    from app.models.notification import NotificationType

    await notifications.notify_user(
        message.from_user.id,
        NotificationType.PAYMENT_CONFIRMED,
        {"stars": payment_data.total_amount},
    )

    task_send_stars_for_order.delay(order_id)
    await state.clear()
