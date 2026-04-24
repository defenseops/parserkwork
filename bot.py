import os
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
from parser import send_response

load_dotenv()

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
TG_CHAT_ID = int(os.getenv("TG_CHAT_ID"))

bot = Bot(token=TG_BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Временное хранилище ожидающих откликов: order_id -> order_url
pending_orders: dict[str, str] = {}


class RespondState(StatesGroup):
    waiting_for_text = State()


def order_keyboard(order_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Откликнуться", callback_data=f"respond:{order_id}"),
            InlineKeyboardButton(text="❌ Пропустить", callback_data=f"skip:{order_id}"),
        ]
    ])


async def send_order(order: dict):
    budget_str = f"💰 Бюджет: {order['budget_text']}" if order['budget_text'] else "💰 Бюджет: не указан"
    desc = order['description'][:400] + "..." if len(order['description']) > 400 else order['description']

    text = (
        f"🆕 <b>{order['title']}</b>\n\n"
        f"{desc}\n\n"
        f"{budget_str}\n"
        f"🔗 <a href='{order['url']}'>Открыть заказ</a>"
    )

    pending_orders[order["id"]] = order["url"]

    await bot.send_message(
        chat_id=TG_CHAT_ID,
        text=text,
        parse_mode="HTML",
        reply_markup=order_keyboard(order["id"]),
        disable_web_page_preview=True,
    )


@dp.callback_query(F.data.startswith("respond:"))
async def on_respond(callback: CallbackQuery, state: FSMContext):
    order_id = callback.data.split(":", 1)[1]
    order_url = pending_orders.get(order_id)

    if not order_url:
        await callback.answer("Заказ уже недоступен", show_alert=True)
        return

    await state.update_data(order_id=order_id, order_url=order_url)
    await state.set_state(RespondState.waiting_for_text)

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("✍️ Напиши текст отклика:")
    await callback.answer()


@dp.callback_query(F.data.startswith("skip:"))
async def on_skip(callback: CallbackQuery):
    order_id = callback.data.split(":", 1)[1]
    pending_orders.pop(order_id, None)

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("⏭ Заказ пропущен.")
    await callback.answer()


@dp.message(RespondState.waiting_for_text)
async def on_response_text(message: Message, state: FSMContext):
    data = await state.get_data()
    order_url = data.get("order_url")
    response_text = message.text

    await message.answer("⏳ Отправляю отклик...")

    success = await send_response(order_url, response_text)

    if success:
        await message.answer("✅ Отклик успешно отправлен!")
    else:
        await message.answer(
            "⚠️ Не удалось автоматически отправить отклик. "
            "Возможно, Kwork изменил вёрстку — открой заказ вручную:\n" + order_url
        )

    await state.clear()


@dp.message(Command("start"))
async def on_start(message: Message):
    await message.answer(
        "👋 Бот запущен!\n\n"
        "Я буду присылать тебе подходящие заказы с Kwork. "
        "Для каждого заказа ты сможешь откликнуться или пропустить его."
    )


@dp.message(Command("check"))
async def on_check(message: Message):
    from parser import check_new_orders
    await message.answer("🔍 Проверяю заказы...")
    orders = await check_new_orders()
    if orders:
        await message.answer(f"Найдено {len(orders)} новых заказов, отправляю...")
        for order in orders:
            await send_order(order)
    else:
        await message.answer("Новых подходящих заказов нет.")


async def start_bot():
    await dp.start_polling(bot)
