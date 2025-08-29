import asyncio
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from zoom_utils import create_zoom_meeting
from dotenv import load_dotenv

load_dotenv()  # прочитаем .env локально (на Render переменные будут в настройках)

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN не задан")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())

# Хранилище user_ids после /start
user_ids = {}

# Временные переменные для хранения выбора и ников
user_selection = {}

@dp.message(F.text.startswith("/start"))
async def register_user(message: types.Message):
    username = message.from_user.username
    if username:
        user_ids[username.lower()] = message.from_user.id
        await message.answer("✅ Вы зарегистрированы. Если вы организатор, введите команду /run_battle для начала настройки боя.")
    else:
        await message.answer("❗ У вас должен быть установлен username в Telegram (например, @example), чтобы участвовать в бою.")

@dp.message(F.text.startswith("/run_battle"))
async def start_battle(message: types.Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="8 класс", callback_data="class_8")],
        [InlineKeyboardButton(text="9 класс", callback_data="class_9")]
    ])
    user_selection[message.from_user.id] = {}
    await message.answer("Выберите класс:", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("class_"))
async def choose_level(callback: types.CallbackQuery):
    selected_class = callback.data.split("_")[1]
    user_selection[callback.from_user.id]["class"] = selected_class

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Light", callback_data=f"level_{selected_class}_light")],
        [InlineKeyboardButton(text="Pro", callback_data=f"level_{selected_class}_pro")]
    ])
    await callback.message.answer("Выберите уровень сложности:", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("level_"))
async def input_nicknames(callback: types.CallbackQuery):
    _, selected_class, level = callback.data.split("_")
    user_selection[callback.from_user.id]["level"] = level
    await callback.message.answer("Введите никнеймы капитанов двух команд (через запятую):")

@dp.message(lambda msg: msg.from_user.id in user_selection and "captains" not in user_selection[msg.from_user.id])
async def get_captains(message: types.Message):
    captains = [nick.strip().lstrip("@").lower() for nick in message.text.split(",")]
    user_selection[message.from_user.id]["captains"] = captains
    await message.answer("Теперь введите никнейм жюри:")

@dp.message(lambda msg: msg.from_user.id in user_selection and "captains" in user_selection[msg.from_user.id] and "jury" not in user_selection[msg.from_user.id])
async def get_jury(message: types.Message):
    jury = [message.text.strip().lstrip("@").lower()]
    user_selection[message.from_user.id]["jury"] = jury

    sel = user_selection[message.from_user.id]
    selected_class = sel["class"]
    level = sel["level"]

    task_filename = f"{selected_class}_{level}.pdf"
    solution_filename = f"{selected_class}_{level}_sol.pdf"

    task_path = os.path.join(BASE_DIR, "tasks", task_filename)
    solution_path = os.path.join(BASE_DIR, "solutions", solution_filename)

    for nick in sel["captains"]:
        uid = user_ids.get(nick)
        if uid:
            await bot.send_message(uid, f"📄 Материалы для капитана команды (класс {selected_class}, уровень {level})")
            if os.path.exists(task_path):
                await bot.send_document(uid, types.FSInputFile(task_path), caption="Задания для вашей команды")
        else:
            await message.answer(f"⚠ Капитан @{nick} не зарегистрирован в боте (не нажал /start)")

    for nick in sel["jury"]:
        uid = user_ids.get(nick)
        if uid:
            await bot.send_message(uid, f"📄 Решения к бою (класс {selected_class}, уровень {level})")
            if os.path.exists(solution_path):
                await bot.send_document(uid, types.FSInputFile(solution_path), caption="Решения для жюри")
        else:
            await message.answer(f"⚠ Судья @{nick} не зарегистрирован в боте (не нажал /start)")

    zoom_link = create_zoom_meeting()
    for nick in sel["captains"] + sel["jury"]:
        uid = user_ids.get(nick)
        if uid:
            await bot.send_message(uid, f"🔗 Ссылка на Zoom-конференцию: {zoom_link}")

    await message.answer("✅ Материалы успешно разосланы участникам и жюри.")

async def main():
    print("Бот запущен и ждёт команды...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
