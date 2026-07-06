from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.integrations.telegram import get_telegram_client
from app.models.order import OrderStatus
from app.models.order_event import OrderEvent
from app.models.payment import Payment, PaymentStatus
from app.repositories.order_repository import OrderRepository
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import SuccessfulPayment

logger = get_logger(__name__)


class PaymentAlreadyProcessedError(Exception):
    pass


class OrderForPaymentNotFoundError(Exception):
    pass


class PaymentService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.orders = OrderRepository(session)
        self.payments = PaymentRepository(session)

    async def process_successful_payment(self, telegram_id: int, payment_data: SuccessfulPayment) -> int:
        """
        Обрабатывает `successful_payment` от Telegram идемпотентно.

        Защита от race condition (2 уровня):
        1. **UNIQUE constraint** на `payments.telegram_charge_id`:
           повторный webhook с тем же charge_id не может создать дубль на уровне БД.
        2. **SELECT FOR UPDATE** блокирует строку заказа на время транзакции,
           чтобы второй параллельный webhook дождался завершения первого.

        Если платёж уже зафиксирован — операция пропускается без ошибки.
        Возвращает ID заказа, чтобы вызывающий код мог поставить задачу в Celery.
        """
        # Первая проверка: charge_id уже обработан? (вне транзакции — быстрое "no-op")
        existing = await self.payments.get_by_telegram_charge_id(
            payment_data.telegram_payment_charge_id
        )
        if existing and existing.status == PaymentStatus.CONFIRMED:
            logger.info("payment_already_processed", charge_id=payment_data.telegram_payment_charge_id)
            return existing.order_id

        # Единая транзакция: всё или ничего
        async with self.session.begin():
            # SELECT FOR UPDATE — блокируем строку заказа.
            # Второй параллельный webhook будет ждать здесь.
            order = await self.orders.get_by_invoice_payload_for_update(
                payment_data.invoice_payload
            )
            if not order:
                raise OrderForPaymentNotFoundError(
                    f"Заказ с payload={payment_data.invoice_payload} не найден"
                )

            # Защита от повторного подтверждения
            if order.status not in (OrderStatus.CREATED, OrderStatus.INVOICE_SENT):
                logger.warning(
                    "payment_for_already_processed_order",
                    order_id=order.id,
                    status=order.status.value,
                )
                return order.id

            # Ищем/создаём запись платежа (с SELECT FOR UPDATE)
            payment = await self.payments.get_by_order_id_for_update(order.id)
            if payment is None:
                payment = Payment(order_id=order.id)

            # Проверка идемпотентности внутри транзакции
            if payment.telegram_charge_id == payment_data.telegram_payment_charge_id and payment.status == PaymentStatus.CONFIRMED:
                logger.info(
                    "payment_already_processed_in_transaction",
                    charge_id=payment_data.telegram_payment_charge_id,
                )
                return payment.order_id

            payment.telegram_charge_id = payment_data.telegram_payment_charge_id
            payment.provider_charge_id = payment_data.provider_payment_charge_id
            payment.paid_amount = Decimal(str(payment_data.total_amount))
            payment.currency = payment_data.currency
            payment.raw_update = payment_data.model_dump()
            payment.status = PaymentStatus.CONFIRMED

            if payment.id is None:
                self.session.add(payment)

            # Обновляем заказ
            order.telegram_payment_charge_id = payment_data.telegram_payment_charge_id
            order.provider_payment_charge_id = payment_data.provider_payment_charge_id
            order.status = OrderStatus.PAID

            # Событие аудита
            self.session.add(OrderEvent(
                order_id=order.id,
                event="payment_confirmed",
                payload={"charge_id": payment_data.telegram_payment_charge_id},
            ))

            logger.info("payment_confirmed", order_id=order.id, charge_id=payment_data.telegram_payment_charge_id)

        return order.id

    async def refund(self, order_id: int, telegram_id: int) -> None:
        async with self.session.begin():
            # SELECT FOR UPDATE — блокируем строки
            payment = await self.payments.get_by_order_id_for_update(order_id)
            order = await self.orders.get_by_id_for_update(order_id)

            if not order or not order.telegram_payment_charge_id:
                raise OrderForPaymentNotFoundError("Нет данных об оплате для возврата")

            if payment:
                payment.status = PaymentStatus.REFUNDED

            order.status = OrderStatus.REFUNDED

            self.session.add(OrderEvent(
                order_id=order.id,
                event="payment_refunded",
            ))

        # Telegram API вызываем после завершения транзакции
        client = get_telegram_client()
        await client.refund_star_payment(telegram_id, order.telegram_payment_charge_id)

        logger.info("payment_refunded", order_id=order.id)
