import asyncio
import os
import random

from aiogram import Bot, Dispatcher, types, F
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ====== ЖЁСТКОЕ ПОДКЛЮЧЕНИЕ .env ИЗ ПАПКИ С СКРИПТОМ ======
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
from dotenv import load_dotenv
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)
# ==========================================================

from zoom_utils import create_zoom_meeting  # импорт после load_dotenv

TOKEN = (os.getenv("BOT_TOKEN") or "").strip()
if ":" not in TOKEN or len(TOKEN) < 25:
    raise RuntimeError(
        "BOT_TOKEN не найден или в неверном формате. "
        "Убедись, что в файле .env рядом с main.py есть строка без кавычек:\n"
        "BOT_TOKEN=1234567890:AA...\n"
        "И запусти: python main.py"
    )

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
    user_selection[message.from_user.id] = {}  # сбрасываем контекст диалога
    await message.answer("Выберите класс:", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("class_"))
async def choose_level(callback: types.CallbackQuery):
    selected_class = callback.data.split("_")[1]
    sel = user_selection.setdefault(callback.from_user.id, {})
    sel["class"] = selected_class

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Light", callback_data=f"level_{selected_class}_light")],
        [InlineKeyboardButton(text="Pro", callback_data=f"level_{selected_class}_pro")]
    ])
    await callback.message.answer("Выберите уровень сложности:", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("level_"))
async def input_nicknames(callback: types.CallbackQuery):
    _, selected_class, level = callback.data.split("_")
    sel = user_selection.setdefault(callback.from_user.id, {})
    sel["level"] = level
    await callback.message.answer("Введите никнеймы капитанов двух команд (через запятую):")

# Защищённые обработчики, чтобы не было KeyError при нарушении последовательности шагов
@dp.message(lambda msg: (msg.from_user.id in user_selection)
            and ("class" in user_selection[msg.from_user.id])
            and ("level" in user_selection[msg.from_user.id])
            and ("captains" not in user_selection[msg.from_user.id]))
async def get_captains(message: types.Message):
    captains = [nick.strip().lstrip("@").lower() for nick in message.text.split(",") if nick.strip()]
    user_selection[message.from_user.id]["captains"] = captains
    await message.answer("Теперь введите никнейм жюри:")

@dp.message(lambda msg: (msg.from_user.id in user_selection)
            and ("class" in user_selection[msg.from_user.id])
            and ("level" in user_selection[msg.from_user.id])
            and ("captains" in user_selection[msg.from_user.id])
            and ("jury" not in user_selection[msg.from_user.id]))
async def get_jury(message: types.Message):
    sel = user_selection.get(message.from_user.id, {})
    if "class" not in sel or "level" not in sel:
        await message.answer("⚠️ Сначала выберите класс и уровень через меню.")
        return

    jury = [message.text.strip().lstrip("@").lower()] if message.text.strip() else []
    sel["jury"] = jury

    selected_class = sel["class"]
    level = sel["level"]

    # ───── РАНДОМНЫЙ ВЫБОР КОМПЛЕКТА + СООТВЕТСТВУЮЩЕГО РЕШЕНИЯ ─────
    base = f"{selected_class}_{level}"
    tasks_dir = os.path.join(BASE_DIR, "tasks")
    solutions_dir = os.path.join(BASE_DIR, "solutions")

    try:
        candidates = [
            name for name in os.listdir(tasks_dir)
            if name.startswith(base)
            and name.endswith(".pdf")
            and not name.endswith("_sol.pdf")
        ]
    except FileNotFoundError:
        candidates = []

    if candidates:
        task_filename = random.choice(sorted(candidates))
    else:
        task_filename = f"{base}.pdf"  # fallback

    suffix = task_filename[len(base):-4]  # '' или '_2'/'_3'/...
    solution_filename = f"{base}{suffix}_sol.pdf"

    task_path = os.path.join(tasks_dir, task_filename)
    solution_path = os.path.join(solutions_dir, solution_filename)
    # ────────────────────────────────────────────────────────────────

    # Рассылаем капитанам задания
    for nick in sel.get("captains", []):
        uid = user_ids.get(nick)
        if uid:
            await bot.send_message(uid, f"📄 Материалы для капитана команды (класс {selected_class}, уровень {level})")
            if os.path.exists(task_path):
                await bot.send_document(uid, types.FSInputFile(task_path), caption="Задания для вашей команды")
        else:
            await message.answer(f"⚠ Капитан @{nick} не зарегистрирован в боте (не нажал /start)")

    # Рассылаем жюри решения
    for nick in sel.get("jury", []):
        uid = user_ids.get(nick)
        if uid:
            await bot.send_message(uid, f"📄 Решения к бою (класс {selected_class}, уровень {level})")
            if os.path.exists(solution_path):
                await bot.send_document(uid, types.FSInputFile(solution_path), caption="Решения для жюри")
        else:
            await message.answer(f"⚠ Судья @{nick} не зарегистрирован в боте (не нажал /start)")

    # Zoom — создаём встречу и шлём ссылку
    zoom_link = create_zoom_meeting()
    if zoom_link:
        for nick in sel.get("captains", []) + sel.get("jury", []):
            uid = user_ids.get(nick)
            if uid:
                await bot.send_message(uid, f"🔗 Ссылка на Zoom-конференцию: {zoom_link}")
    else:
        await message.answer("⚠ Не удалось создать Zoom-встречу. Проверь ZOOM_CLIENT_ID / ZOOM_CLIENT_SECRET / ZOOM_ACCOUNT_ID в .env.")

    await message.answer("✅ Материалы успешно разосланы участникам и жюри.")

async def main():
    # Ранняя валидация токена у Telegram — чтобы сразу увидеть проблему
    me = await bot.get_me()
    print(f"OK: @{me.username} (id={me.id})")
    print("Бот запущен и ждёт команды...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())