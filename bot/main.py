"""
import asyncio
import os
from datetime import date, datetime, timedelta

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramNetworkError, TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message
from dotenv import load_dotenv

from bot.database import (
    add_reminder,
    add_user,
    clear_active,
    delete_reminder,
    get_due_reminders,
    init_db,
    list_active_reminders,
    list_reminders_by_date,
    log_message,
    mark_done,
    set_status,
    stats,
)
from bot.keyboards import main_keyboard
from bot.parser import extract_text_and_time, format_reminder, parse_reminder_time

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

router = Router()


class ReminderForm(StatesGroup):
    waiting_text = State()
    waiting_time = State()


HELP_TEXT = """
# 🤖 Я чат-бот напоминаний.
#
# Что я умею:
# /start — запуск бота
# /help — помощь
# /add — добавить напоминание через диалог
# /add текст | время — быстрое добавление
# /list — список активных напоминаний
# /today — напоминания на сегодня
# /tomorrow — напоминания на завтра
# /done ID — отметить выполненным
# /delete ID — удалить напоминание
# /clear — удалить все активные
# /profile — данные пользователя
# /stats — статистика
# /examples — примеры запросов
# /cancel — отмена диалога
#
# Пример: напомни сдать проект через 10 минут
""".strip()

EXAMPLES_TEXT = """
# ✅ Примеры сообщений:
#
# 1. /add купить молоко | 20:30
# 2. /add сдать проект | 25.05.2026 09:00
# 3. напомни позвонить маме через 15 минут
# 4. напомни оплатить интернет завтра в 10:00
# 5. список
# 6. сегодня
# 7. удалить 3
# 8. выполнено 4
""".strip()

SIMPLE_ANSWERS = {
    "привет": "Привет! Я помогу не забыть важные дела 😊",
    "салам": "Салам! Напиши: напомни сделать домашку через 10 минут",
    "здравствуй": "Здравствуйте! Я бот для напоминаний.",
    "что ты умеешь": HELP_TEXT,
    "помощь": HELP_TEXT,
    "примеры": EXAMPLES_TEXT,
    "время": lambda: f"Сейчас: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
}


def safe_text(message: Message) -> str:
    return (message.text or "").strip()


async def answer_and_log(message: Message, text: str, **kwargs):
    await message.answer(text, **kwargs)
    log_message(message.from_user.id, safe_text(message), text[:500])


def build_list_text(rows, empty_text="Активных напоминаний нет."):
    if not rows:
        return empty_text
    return "📋 Ваши напоминания:\n\n" + "\n\n".join(format_reminder(row) for row in rows)


@router.message(Command("start"))
async def cmd_start(message: Message):
    add_user(message.from_user)
    text = (
        f"Привет, {message.from_user.full_name}! 👋\n"
        "Я бот-напоминание через Telegram Bot API.\n\n"
        "Нажмите кнопку или напишите: напомни сдать проект через 10 минут"
    )
    await answer_and_log(message, text, reply_markup=main_keyboard)


@router.message(Command("help"))
async def cmd_help(message: Message):
    add_user(message.from_user)
    await answer_and_log(message, HELP_TEXT, reply_markup=main_keyboard)


@router.message(Command("examples"))
async def cmd_examples(message: Message):
    await answer_and_log(message, EXAMPLES_TEXT, reply_markup=main_keyboard)


@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    add_user(message.from_user)
    text, remind_at = extract_text_and_time(safe_text(message))
    if text and remind_at:
        if remind_at <= datetime.now():
            await answer_and_log(message, "⚠️ Время уже прошло. Укажите будущую дату или время.")
            return
        reminder_id = add_reminder(message.from_user.id, text, remind_at)
        await answer_and_log(message, f"✅ Напоминание #{reminder_id} сохранено!\n📝 {text}\n🕒 {remind_at.strftime('%d.%m.%Y %H:%M')}")
        return

    await state.set_state(ReminderForm.waiting_text)
    await answer_and_log(message, "📝 Что вам напомнить? Например: сдать проект")


@router.message(ReminderForm.waiting_text)
async def process_reminder_text(message: Message, state: FSMContext):
    text = safe_text(message)
    if not text:
        await answer_and_log(message, "⚠️ Пустой ввод. Напишите текст напоминания.")
        return
    await state.update_data(reminder_text=text)
    await state.set_state(ReminderForm.waiting_time)
    await answer_and_log(
        message,
        "🕒 Когда напомнить?\n"
        "Форматы: 20:30, 25.05.2026 09:00, завтра в 10:00, через 15 минут",
    )


@router.message(ReminderForm.waiting_time)
async def process_reminder_time(message: Message, state: FSMContext):
    time_text = safe_text(message)
    remind_at = parse_reminder_time(time_text)
    if remind_at is None:
        await answer_and_log(message, "⚠️ Некорректный формат времени. Пример: 20:30 или через 10 минут")
        return
    if remind_at <= datetime.now():
        await answer_and_log(message, "⚠️ Это время уже прошло. Укажите будущую дату или время.")
        return
    data = await state.get_data()
    reminder_text = data.get("reminder_text")
    if not reminder_text:
        await state.clear()
        await answer_and_log(message, "⚠️ Нет текста напоминания. Начните заново: /add")
        return
    reminder_id = add_reminder(message.from_user.id, reminder_text, remind_at)
    await state.clear()
    await answer_and_log(
        message,
        f"✅ Напоминание #{reminder_id} сохранено!\n📝 {reminder_text}\n🕒 {remind_at.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=main_keyboard,
    )


@router.message(Command("list"))
async def cmd_list(message: Message):
    rows = list_active_reminders(message.from_user.id)
    await answer_and_log(message, build_list_text(rows), reply_markup=main_keyboard)


@router.message(Command("today"))
async def cmd_today(message: Message):
    rows = list_reminders_by_date(message.from_user.id, date.today())
    await answer_and_log(message, build_list_text(rows, "На сегодня активных напоминаний нет."))


@router.message(Command("tomorrow"))
async def cmd_tomorrow(message: Message):
    rows = list_reminders_by_date(message.from_user.id, date.today() + timedelta(days=1))
    await answer_and_log(message, build_list_text(rows, "На завтра активных напоминаний нет."))


@router.message(Command("delete"))
async def cmd_delete(message: Message):
    parts = safe_text(message).split()
    if len(parts) < 2 or not parts[1].isdigit():
        await answer_and_log(message, "⚠️ Укажите ID. Пример: /delete 3")
        return
    ok = delete_reminder(message.from_user.id, int(parts[1]))
    await answer_and_log(message, "🗑 Напоминание удалено." if ok else "⚠️ Напоминание не найдено.")


@router.message(Command("done"))
async def cmd_done(message: Message):
    parts = safe_text(message).split()
    if len(parts) < 2 or not parts[1].isdigit():
        await answer_and_log(message, "⚠️ Укажите ID. Пример: /done 3")
        return
    ok = mark_done(message.from_user.id, int(parts[1]))
    await answer_and_log(message, "✅ Отмечено как выполненное." if ok else "⚠️ Напоминание не найдено.")


@router.message(Command("clear"))
async def cmd_clear(message: Message):
    count = clear_active(message.from_user.id)
    await answer_and_log(message, f"🧹 Удалено активных напоминаний: {count}")


@router.message(Command("profile"))
async def cmd_profile(message: Message):
    add_user(message.from_user)
    await answer_and_log(
        message,
        f"👤 Ваш профиль:\nID: {message.from_user.id}\nИмя: {message.from_user.full_name}\nUsername: @{message.from_user.username}",
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    active, done, sent, messages = stats(message.from_user.id)
    await answer_and_log(
        message,
        f"📊 Статистика:\nАктивные: {active}\nВыполненные: {done}\nОтправленные: {sent}\nСообщений в истории: {messages}",
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await answer_and_log(message, "Диалог отменён.", reply_markup=main_keyboard)


@router.message(F.text)
async def handle_text(message: Message, state: FSMContext):
    add_user(message.from_user)
    text = safe_text(message)
    lower = text.lower()

    if not text:
        await answer_and_log(message, "⚠️ Пустой ввод. Напишите команду или /help")
        return

    if lower in SIMPLE_ANSWERS:
        answer = SIMPLE_ANSWERS[lower]
        await answer_and_log(message, answer() if callable(answer) else answer, reply_markup=main_keyboard)
        return

    if lower in ["➕ добавить", "добавить", "создать напоминание"]:
        await state.set_state(ReminderForm.waiting_text)
        await answer_and_log(message, "📝 Что вам напомнить?")
        return

    if lower in ["📋 список", "список", "мои напоминания"]:
        rows = list_active_reminders(message.from_user.id)
        await answer_and_log(message, build_list_text(rows), reply_markup=main_keyboard)
        return

    if lower in ["📅 сегодня", "сегодня"]:
        rows = list_reminders_by_date(message.from_user.id, date.today())
        await answer_and_log(message, build_list_text(rows, "На сегодня активных напоминаний нет."))
        return

    if lower in ["🌅 завтра", "завтра"]:
        rows = list_reminders_by_date(message.from_user.id, date.today() + timedelta(days=1))
        await answer_and_log(message, build_list_text(rows, "На завтра активных напоминаний нет."))
        return

    if lower in ["📊 статистика", "статистика"]:
        active, done, sent, messages = stats(message.from_user.id)
        await answer_and_log(message, f"📊 Активные: {active}\n✅ Выполненные: {done}\n🔔 Отправленные: {sent}\n💬 Сообщений: {messages}")
        return

    if lower.startswith("удалить ") and lower.split()[-1].isdigit():
        ok = delete_reminder(message.from_user.id, int(lower.split()[-1]))
        await answer_and_log(message, "🗑 Напоминание удалено." if ok else "⚠️ Напоминание не найдено.")
        return

    if lower.startswith("выполнено ") and lower.split()[-1].isdigit():
        ok = mark_done(message.from_user.id, int(lower.split()[-1]))
        await answer_and_log(message, "✅ Отмечено как выполненное." if ok else "⚠️ Напоминание не найдено.")
        return

    reminder_text, remind_at = extract_text_and_time(text)
    if reminder_text and remind_at:
        if remind_at <= datetime.now():
            await answer_and_log(message, "⚠️ Время уже прошло. Укажите будущую дату или время.")
            return
        reminder_id = add_reminder(message.from_user.id, reminder_text, remind_at)
        await answer_and_log(message, f"✅ Напоминание #{reminder_id} сохранено!\n📝 {reminder_text}\n🕒 {remind_at.strftime('%d.%m.%Y %H:%M')}")
        return

    await answer_and_log(
        message,
        "Я не понял команду 😅\nНапишите /help или пример: напомни сделать домашку через 10 минут",
        reply_markup=main_keyboard,
    )


@router.message()
async def handle_other(message: Message):
    await answer_and_log(message, "⚠️ Я понимаю только текстовые сообщения. Напишите /help")


async def reminder_worker(bot: Bot):
    while True:
        try:
            for row in get_due_reminders():
                try:
                    await bot.send_message(row["user_id"], f"🔔 Напоминание!\n\n{row['text']}")
                    set_status(row["id"], "sent")
                except (TelegramNetworkError, TelegramAPIError):
                    # Ошибка подключения или Telegram API. Бот попробует снова на следующем цикле.
                    continue
            await asyncio.sleep(30)
        except Exception:
            await asyncio.sleep(30)


async def main():
    if not TOKEN:
        print("Ошибка: не найден BOT_TOKEN. Создайте файл .env и вставьте токен от BotFather.")
        return

    init_db()
    bot = Bot(token=TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    worker_task = asyncio.create_task(reminder_worker(bot))
    try:
        print("Бот запущен. Нажмите Ctrl+C для остановки.")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        worker_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
    
"""

import asyncio
import os
from datetime import date, datetime, timedelta

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramNetworkError, TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message
from dotenv import load_dotenv

from bot.database import (
    add_reminder,
    add_user,
    clear_active,
    delete_reminder,
    get_due_reminders,
    init_db,
    list_active_reminders,
    list_reminders_by_date,
    log_message,
    mark_done,
    set_status,
    stats,
)
from bot.keyboards import main_keyboard
from bot.parser import extract_text_and_time, format_reminder, parse_reminder_time

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

router = Router()


class ReminderForm(StatesGroup):
    waiting_text = State()
    waiting_time = State()


HELP_TEXT = """
🤖 I am a reminder chatbot.

What I can do:
/start — start the bot
/help — help
/add — add a reminder
/add text | time — quick reminder
/list — active reminders
/today — today's reminders
/tomorrow — tomorrow's reminders
/done ID — mark as completed
/delete ID — delete reminder
/clear — delete all active reminders
/profile — user information
/stats — statistics
/examples — examples
/cancel — cancel dialog

Example: remind me to submit project in 10 minutes
""".strip()

EXAMPLES_TEXT = """
✅ Message examples:

1. /add buy milk | 20:30
2. /add submit project | 25.05.2026 09:00
3. remind me to call mom in 15 minutes
4. remind me to pay internet tomorrow at 10:00
5. list
6. today
7. delete 3
8. done 4
""".strip()

SIMPLE_ANSWERS = {
    "hello": "Hello! I will help you remember important tasks 😊",
    "hi": "Hi! Write: remind me to do homework in 10 minutes",
    "what can you do": HELP_TEXT,
    "help": HELP_TEXT,
    "examples": EXAMPLES_TEXT,
    "time": lambda: f"Current time: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
}


def safe_text(message: Message) -> str:
    return (message.text or "").strip()


def clean_button_text(text: str) -> str:
    text = text.lower().strip()
    for emoji in ["➕", "📋", "📅", "🌅", "📊", "❓"]:
        text = text.replace(emoji, "")
    return text.strip()


async def answer_and_log(message: Message, text: str, **kwargs):
    await message.answer(text, **kwargs)
    log_message(message.from_user.id, safe_text(message), text[:500])


def build_list_text(rows, empty_text="No active reminders."):
    if not rows:
        return empty_text
    return "📋 Your reminders:\n\n" + "\n\n".join(format_reminder(row) for row in rows)


@router.message(Command("start"))
async def cmd_start(message: Message):
    add_user(message.from_user)
    text = (
        f"Hello, {message.from_user.full_name}! 👋\n"
        "I am a Telegram Reminder Bot.\n\n"
        "Press a button or type: remind me to submit project in 10 minutes"
    )
    await answer_and_log(message, text, reply_markup=main_keyboard)


@router.message(Command("help"))
async def cmd_help(message: Message):
    add_user(message.from_user)
    await answer_and_log(message, HELP_TEXT, reply_markup=main_keyboard)


@router.message(Command("examples"))
async def cmd_examples(message: Message):
    await answer_and_log(message, EXAMPLES_TEXT, reply_markup=main_keyboard)


@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    add_user(message.from_user)
    text, remind_at = extract_text_and_time(safe_text(message))

    if text and remind_at:
        if remind_at <= datetime.now():
            await answer_and_log(message, "⚠️ This time has already passed. Please enter a future time.")
            return

        reminder_id = add_reminder(message.from_user.id, text, remind_at)

        await answer_and_log(
            message,
            f"✅ Reminder #{reminder_id} saved!\n"
            f"📝 {text}\n"
            f"🕒 {remind_at.strftime('%d.%m.%Y %H:%M')}",
        )
        return

    await state.set_state(ReminderForm.waiting_text)
    await answer_and_log(message, "📝 What should I remind you about?")


@router.message(ReminderForm.waiting_text)
async def process_reminder_text(message: Message, state: FSMContext):
    text = safe_text(message)

    if not text:
        await answer_and_log(message, "⚠️ Empty input. Please write the reminder text.")
        return

    await state.update_data(reminder_text=text)
    await state.set_state(ReminderForm.waiting_time)

    await answer_and_log(
        message,
        "🕒 When should I remind you?\n"
        "Formats: 20:30, 25.05.2026 09:00, tomorrow at 10:00, in 15 minutes",
    )


@router.message(ReminderForm.waiting_time)
async def process_reminder_time(message: Message, state: FSMContext):
    time_text = safe_text(message)
    remind_at = parse_reminder_time(time_text)

    if remind_at is None:
        await answer_and_log(message, "⚠️ Incorrect time format. Example: 20:30 or in 10 minutes")
        return

    if remind_at <= datetime.now():
        await answer_and_log(message, "⚠️ This time has already passed. Please enter a future time.")
        return

    data = await state.get_data()
    reminder_text = data.get("reminder_text")

    if not reminder_text:
        await state.clear()
        await answer_and_log(message, "⚠️ Reminder text is missing. Start again: /add")
        return

    reminder_id = add_reminder(message.from_user.id, reminder_text, remind_at)
    await state.clear()

    await answer_and_log(
        message,
        f"✅ Reminder #{reminder_id} saved!\n"
        f"📝 {reminder_text}\n"
        f"🕒 {remind_at.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=main_keyboard,
    )


@router.message(Command("list"))
async def cmd_list(message: Message):
    rows = list_active_reminders(message.from_user.id)
    await answer_and_log(message, build_list_text(rows), reply_markup=main_keyboard)


@router.message(Command("today"))
async def cmd_today(message: Message):
    rows = list_reminders_by_date(message.from_user.id, date.today())
    await answer_and_log(message, build_list_text(rows, "No reminders for today."))


@router.message(Command("tomorrow"))
async def cmd_tomorrow(message: Message):
    rows = list_reminders_by_date(message.from_user.id, date.today() + timedelta(days=1))
    await answer_and_log(message, build_list_text(rows, "No reminders for tomorrow."))


@router.message(Command("delete"))
async def cmd_delete(message: Message):
    parts = safe_text(message).split()

    if len(parts) < 2 or not parts[1].isdigit():
        await answer_and_log(message, "⚠️ Enter ID. Example: /delete 3")
        return

    ok = delete_reminder(message.from_user.id, int(parts[1]))
    await answer_and_log(message, "🗑 Reminder deleted." if ok else "⚠️ Reminder not found.")


@router.message(Command("done"))
async def cmd_done(message: Message):
    parts = safe_text(message).split()

    if len(parts) < 2 or not parts[1].isdigit():
        await answer_and_log(message, "⚠️ Enter ID. Example: /done 3")
        return

    ok = mark_done(message.from_user.id, int(parts[1]))
    await answer_and_log(message, "✅ Marked as completed." if ok else "⚠️ Reminder not found.")


@router.message(Command("clear"))
async def cmd_clear(message: Message):
    count = clear_active(message.from_user.id)
    await answer_and_log(message, f"🧹 Active reminders deleted: {count}")


@router.message(Command("profile"))
async def cmd_profile(message: Message):
    add_user(message.from_user)

    username = message.from_user.username
    username_text = f"@{username}" if username else "No username"

    await answer_and_log(
        message,
        f"👤 Your profile:\n"
        f"ID: {message.from_user.id}\n"
        f"Name: {message.from_user.full_name}\n"
        f"Username: {username_text}",
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    active, done, sent, messages = stats(message.from_user.id)

    await answer_and_log(
        message,
        f"📊 Statistics:\n"
        f"Active: {active}\n"
        f"Completed: {done}\n"
        f"Sent: {sent}\n"
        f"Messages in history: {messages}",
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await answer_and_log(message, "Dialog cancelled.", reply_markup=main_keyboard)


@router.message(F.text)
async def handle_text(message: Message, state: FSMContext):
    add_user(message.from_user)

    text = safe_text(message)
    lower = text.lower()
    clean_lower = clean_button_text(text)

    if not text:
        await answer_and_log(message, "⚠️ Empty input. Type a command or /help")
        return

    if lower in SIMPLE_ANSWERS:
        answer = SIMPLE_ANSWERS[lower]
        await answer_and_log(message, answer() if callable(answer) else answer, reply_markup=main_keyboard)
        return

    if clean_lower in ["add", "create reminder", "new reminder"]:
        await state.set_state(ReminderForm.waiting_text)
        await answer_and_log(message, "📝 What should I remind you about?")
        return

    if clean_lower in ["list", "my reminders"]:
        rows = list_active_reminders(message.from_user.id)
        await answer_and_log(message, build_list_text(rows), reply_markup=main_keyboard)
        return

    if clean_lower == "today":
        rows = list_reminders_by_date(message.from_user.id, date.today())
        await answer_and_log(message, build_list_text(rows, "No reminders for today."))
        return

    if clean_lower == "tomorrow":
        rows = list_reminders_by_date(message.from_user.id, date.today() + timedelta(days=1))
        await answer_and_log(message, build_list_text(rows, "No reminders for tomorrow."))
        return

    if clean_lower in ["statistics", "stats"]:
        active, done, sent, messages = stats(message.from_user.id)

        await answer_and_log(
            message,
            f"📊 Statistics:\n"
            f"Active: {active}\n"
            f"Completed: {done}\n"
            f"Sent: {sent}\n"
            f"Messages: {messages}",
        )
        return

    if clean_lower == "help":
        await answer_and_log(message, HELP_TEXT, reply_markup=main_keyboard)
        return

    if clean_lower.startswith("delete ") and clean_lower.split()[-1].isdigit():
        ok = delete_reminder(message.from_user.id, int(clean_lower.split()[-1]))
        await answer_and_log(message, "🗑 Reminder deleted." if ok else "⚠️ Reminder not found.")
        return

    if clean_lower.startswith("done ") and clean_lower.split()[-1].isdigit():
        ok = mark_done(message.from_user.id, int(clean_lower.split()[-1]))
        await answer_and_log(message, "✅ Marked as completed." if ok else "⚠️ Reminder not found.")
        return

    reminder_text, remind_at = extract_text_and_time(text)

    if reminder_text and remind_at:
        if remind_at <= datetime.now():
            await answer_and_log(message, "⚠️ This time has already passed. Please enter a future time.")
            return

        reminder_id = add_reminder(message.from_user.id, reminder_text, remind_at)

        await answer_and_log(
            message,
            f"✅ Reminder #{reminder_id} saved!\n"
            f"📝 {reminder_text}\n"
            f"🕒 {remind_at.strftime('%d.%m.%Y %H:%M')}",
        )
        return

    await answer_and_log(
        message,
        "I didn't understand the command 😅\n"
        "Type /help or example: remind me to do homework in 10 minutes",
        reply_markup=main_keyboard,
    )


@router.message()
async def handle_other(message: Message):
    await answer_and_log(message, "⚠️ I understand only text messages. Type /help")


async def reminder_worker(bot: Bot):
    while True:
        try:
            for row in get_due_reminders():
                try:
                    await bot.send_message(row["user_id"], f"🔔 Reminder!\n\n{row['text']}")
                    set_status(row["id"], "sent")
                except (TelegramNetworkError, TelegramAPIError):
                    continue

            await asyncio.sleep(30)

        except Exception:
            await asyncio.sleep(30)


async def main():
    if not TOKEN:
        print("Error: BOT_TOKEN not found. Create .env file and paste your token from BotFather.")
        return

    init_db()

    bot = Bot(token=TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    worker_task = asyncio.create_task(reminder_worker(bot))

    try:
        print("Bot started. Press Ctrl+C to stop.")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        worker_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
