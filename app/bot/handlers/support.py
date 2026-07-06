from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards.main_menu import main_menu_keyboard

router = Router(name="support")

SUPPORT_TEXT = (
    "🆘 <b>Поддержка</b>\n\n"
    "Если у вас возникли вопросы по заказу или оплате, опишите проблему и "
    "укажите номер заказа — оператор ответит в ближайшее время.\n\n"
    "Также вы можете уточнить статус заказа в разделе «История заказов»."
)


@router.callback_query(F.data == "menu:support")
async def cb_support(callback: CallbackQuery) -> None:
    await callback.message.edit_text(SUPPORT_TEXT, reply_markup=main_menu_keyboard())
    await callback.answer()
