"""
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Добавить"), KeyboardButton(text="📋 Список")],
        [KeyboardButton(text="📅 Сегодня"), KeyboardButton(text="🌅 Завтра")],
        [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="❓ Помощь")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Например: напомни позвонить маме через 10 минут",
)
"""
"""
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="➕ Add"),
            KeyboardButton(text="📋 List")
        ],
        [
            KeyboardButton(text="📅 Today"),
            KeyboardButton(text="🌅 Tomorrow")
        ],
        [
            KeyboardButton(text="📊 Statistics"),
            KeyboardButton(text="❓ Help")
        ]
    ],
    resize_keyboard=True,
    input_field_placeholder="For example: remind me to call mom in 10 minutes"
)
"""

from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="➕ Add"),
            KeyboardButton(text="📋 List"),
        ],
        [
            KeyboardButton(text="📅 Today"),
            KeyboardButton(text="🌅 Tomorrow"),
        ],
        [
            KeyboardButton(text="📊 Statistics"),
            KeyboardButton(text="❓ Help"),
        ],
    ],
    resize_keyboard=True,
    input_field_placeholder="For example: remind me to call mom in 10 minutes",
)