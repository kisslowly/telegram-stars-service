from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

STARS_PRESETS = [50, 100, 250, 500, 1000, 2500]


def main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⭐ Купить Stars", callback_data="menu:buy")
    builder.button(text="🧾 История заказов", callback_data="menu:history")
    builder.button(text="🆘 Поддержка", callback_data="menu:support")
    builder.adjust(1)
    return builder.as_markup()


def stars_amount_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for amount in STARS_PRESETS:
        builder.button(text=f"{amount} ⭐", callback_data=f"buy:amount:{amount}")
    builder.button(text="✏️ Другое количество", callback_data="buy:amount:custom")
    builder.button(text="⬅️ Назад", callback_data="menu:back")
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


def confirm_order_keyboard(stars_amount: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data=f"buy:confirm:{stars_amount}")
    builder.button(text="❌ Отмена", callback_data="buy:cancel")
    builder.adjust(2)
    return builder.as_markup()


def pay_keyboard(invoice_link: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="💳 Оплатить", url=invoice_link)]]
    )
