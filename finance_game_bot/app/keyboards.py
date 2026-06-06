from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_keyboard(*, has_active_game: bool, is_teacher: bool) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = [
        [KeyboardButton(text="Начать игру")],
        [KeyboardButton(text="Правила"), KeyboardButton(text="Мой результат")],
        [KeyboardButton(text="Рейтинг")],
    ]
    if has_active_game:
        rows.insert(1, [KeyboardButton(text="Продолжить игру")])
    if is_teacher:
        rows.append([KeyboardButton(text="Режим преподавателя")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def teacher_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Результаты группы"), KeyboardButton(text="Рейтинг студентов")],
            [KeyboardButton(text="Выгрузить CSV"), KeyboardButton(text="Сценарий игры")],
        ],
        resize_keyboard=True,
    )


def decision_keyboard(step: str, options: list[dict[str, object]]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for option in options:
        builder.button(
            text=str(option["label"]),
            callback_data=f"decision:{step}:{option['id']}",
        )
    builder.adjust(1)
    return builder.as_markup()
