from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards.main_menu import main_menu_keyboard

router = Router(name="start")

WELCOME_TEXT = (
    "👋 Добро пожаловать в сервис покупки Telegram Stars!\n\n"
    "Здесь вы можете быстро и безопасно приобрести Stars через официальные "
    "платежи Telegram. Выберите действие в меню ниже."
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(WELCOME_TEXT, reply_markup=main_menu_keyboard())


@router.callback_query(F.data == "menu:back")
async def cb_back_to_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text(WELCOME_TEXT, reply_markup=main_menu_keyboard())
    await callback.answer()
