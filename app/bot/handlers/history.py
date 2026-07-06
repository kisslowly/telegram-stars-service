from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.main_menu import main_menu_keyboard
from app.services.order_service import OrderService

router = Router(name="history")

_STATUS_EMOJI = {
    "created": "🕓",
    "invoice_sent": "🧾",
    "paid": "💳",
    "stars_pending": "⏳",
    "completed": "✅",
    "failed": "❌",
    "expired": "⌛",
    "refunded": "↩️",
    "cancelled": "🚫",
}


@router.callback_query(F.data == "menu:history")
async def cb_order_history(callback: CallbackQuery, session: AsyncSession) -> None:
    service = OrderService(session)
    orders, total = await service.list_user_orders(callback.from_user.id, page=1, page_size=10)

    if not orders:
        text = "У вас пока нет заказов."
    else:
        lines = ["🧾 <b>Последние заказы:</b>\n"]
        for order in orders:
            emoji = _STATUS_EMOJI.get(order.status.value, "•")
            lines.append(f"{emoji} {order.stars_amount} ⭐ — {order.status.value} ({order.created_at:%d.%m %H:%M})")
        text = "\n".join(lines)

    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()
