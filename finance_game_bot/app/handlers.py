from __future__ import annotations

from datetime import datetime
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, Message

from finance_game_bot.app.config import AppConfig
from finance_game_bot.app.database import GameDatabase
from finance_game_bot.app.engine import GameEngine
from finance_game_bot.app.keyboards import decision_keyboard, main_menu_keyboard, teacher_menu_keyboard
from finance_game_bot.app.reports import (
    build_rating_text,
    build_round_result_text,
    build_scenario_text,
    build_student_final_text,
    build_teacher_results_text,
    export_results_csv,
)


def build_router(*, database: GameDatabase, engine: GameEngine, config: AppConfig) -> Router:
    router = Router()

    def is_teacher(telegram_id: int) -> bool:
        return telegram_id in config.teacher_ids

    async def send_current_question(message: Message, user: dict, game: dict) -> None:
        step = game["current_step"]
        month = int(game["current_month"])
        text_parts = []
        if not game["pending_decisions"]:
            text_parts.append(engine.month_intro(month, game["state"]))
            text_parts.append("")
        text_parts.append(engine.prompt_for_step(step))
        await message.answer(
            "\n".join(text_parts),
            reply_markup=decision_keyboard(step, engine.options_for_step(step)),
        )

    async def start_new_game(message: Message, user: dict) -> None:
        active_game = database.get_active_game(user["id"])
        if active_game:
            await message.answer("У вас уже есть активная игра. Используйте /continue.")
            return
        if not (user.get("group_name") or "").strip():
            database.set_pending_action(user["telegram_id"], "awaiting_group_for_newgame")
            await message.answer("Перед стартом напишите название учебной группы одним сообщением.")
            return

        first_step = engine.decision_order[0]
        database.create_game(
            user_id=user["id"],
            scenario=engine.scenario_name(),
            initial_state=engine.initial_state(),
            first_step=first_step,
        )
        fresh_game = database.get_active_game(user["id"])
        await message.answer(
            "Новая игра создана. Ваша задача - удержать деньги, прибыль и устойчивость бизнеса."
        )
        await send_current_question(message, user, fresh_game)

    def user_menu(user: dict) -> object:
        has_active_game = database.get_active_game(user["id"]) is not None
        return main_menu_keyboard(has_active_game=has_active_game, is_teacher=is_teacher(user["telegram_id"]))

    @router.message(Command("start"))
    async def cmd_start(message: Message) -> None:
        role = "teacher" if is_teacher(message.from_user.id) else "student"
        user = database.upsert_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name,
            role=role,
        )
        await message.answer(
            "Добро пожаловать в игру \"Финансовый штурвал\".\n"
            "Ваша задача - спасти компанию за 6 месяцев.\n"
            "Важно не просто увеличить прибыль, а сохранить деньги и устойчивость бизнеса.",
            reply_markup=user_menu(user),
        )

    @router.message(Command("help"))
    async def cmd_help(message: Message) -> None:
        await message.answer(
            "Команды:\n"
            "/newgame - начать новую игру\n"
            "/continue - продолжить активную игру\n"
            "/rules - правила игры\n"
            "/result - последний результат\n"
            "/rating - рейтинг студентов\n"
            "/teacher - режим преподавателя"
        )

    @router.message(Command("rules"))
    async def cmd_rules(message: Message) -> None:
        await message.answer(
            "Игра идет 6 месяцев. В каждом месяце вы принимаете 7 управленческих решений.\n"
            "Цель: не уйти в кассовый разрыв, удержать прибыль, снизить запасы и дебиторку, не раздувая кредит."
        )

    @router.message(Command("newgame"))
    async def cmd_newgame(message: Message) -> None:
        user = database.get_user_by_telegram_id(message.from_user.id)
        if not user:
            await cmd_start(message)
            user = database.get_user_by_telegram_id(message.from_user.id)
        await start_new_game(message, user)

    @router.message(Command("continue"))
    async def cmd_continue(message: Message) -> None:
        user = database.get_user_by_telegram_id(message.from_user.id)
        if not user:
            await cmd_start(message)
            return
        game = database.get_active_game(user["id"])
        if not game:
            await message.answer("Активной игры нет. Используйте /newgame.")
            return
        await send_current_question(message, user, game)

    @router.message(Command("result"))
    async def cmd_result(message: Message) -> None:
        user = database.get_user_by_telegram_id(message.from_user.id)
        if not user:
            await cmd_start(message)
            return
        active_game = database.get_active_game(user["id"])
        if active_game:
            last_round = database.get_last_round(active_game["id"])
            if last_round:
                await message.answer(build_round_result_text(last_round))
                return
        finished_game = database.get_last_finished_game(user["id"])
        if finished_game and finished_game["final_summary"]:
            rounds = database.get_rounds(finished_game["id"])
            await message.answer(build_student_final_text(finished_game["final_summary"], rounds))
            return
        await message.answer("Пока нет сохраненного результата.")

    @router.message(Command("rating"))
    async def cmd_rating(message: Message) -> None:
        await message.answer(build_rating_text(database.get_rating()))

    @router.message(Command("teacher"))
    async def cmd_teacher(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Режим преподавателя доступен только по списку Telegram ID.")
            return
        await message.answer(
            "Режим преподавателя открыт.",
            reply_markup=teacher_menu_keyboard(),
        )

    @router.message(Command("results"))
    async def cmd_results(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Недостаточно прав.")
            return
        await message.answer(build_teacher_results_text(database.list_finished_games()))

    @router.message(Command("groups"))
    async def cmd_groups(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Недостаточно прав.")
            return
        groups = database.list_groups()
        await message.answer("Группы:\n" + ("\n".join(f"- {group}" for group in groups) if groups else "Пока пусто."))

    @router.message(Command("addgroup"))
    async def cmd_addgroup(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Недостаточно прав.")
            return
        _, _, tail = (message.text or "").partition(" ")
        group_name = tail.strip()
        if not group_name:
            await message.answer("Использование: /addgroup Название группы")
            return
        database.add_group(group_name)
        await message.answer(f"Группа '{group_name}' добавлена.")

    @router.message(Command("scenario"))
    async def cmd_scenario(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Недостаточно прав.")
            return
        await message.answer(build_scenario_text(engine.scenario))

    @router.message(Command("export"))
    async def cmd_export(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Недостаточно прав.")
            return
        rows = database.export_rows()
        if not rows:
            await message.answer("Экспортировать пока нечего.")
            return
        filename = f"results_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
        path = export_results_csv(rows, config.export_dir / filename)
        await message.answer_document(FSInputFile(path), caption="CSV с результатами готов.")

    @router.message(Command("reset"))
    async def cmd_reset(message: Message) -> None:
        if not is_teacher(message.from_user.id):
            await message.answer("Недостаточно прав.")
            return
        _, _, tail = (message.text or "").partition(" ")
        if not tail.strip().isdigit():
            await message.answer("Использование: /reset TELEGRAM_ID")
            return
        success = database.reset_user_games(int(tail.strip()))
        if not success:
            await message.answer("Пользователь не найден.")
            return
        await message.answer("Активные игры пользователя сброшены.")

    @router.message(F.text == "Начать игру")
    async def text_newgame(message: Message) -> None:
        await cmd_newgame(message)

    @router.message(F.text == "Продолжить игру")
    async def text_continue(message: Message) -> None:
        await cmd_continue(message)

    @router.message(F.text == "Правила")
    async def text_rules(message: Message) -> None:
        await cmd_rules(message)

    @router.message(F.text == "Мой результат")
    async def text_result(message: Message) -> None:
        await cmd_result(message)

    @router.message(F.text == "Рейтинг")
    async def text_rating(message: Message) -> None:
        await cmd_rating(message)

    @router.message(F.text == "Режим преподавателя")
    async def text_teacher(message: Message) -> None:
        await cmd_teacher(message)

    @router.message(F.text == "Результаты группы")
    async def text_results(message: Message) -> None:
        await cmd_results(message)

    @router.message(F.text == "Рейтинг студентов")
    async def text_teacher_rating(message: Message) -> None:
        await cmd_rating(message)

    @router.message(F.text == "Выгрузить CSV")
    async def text_export(message: Message) -> None:
        await cmd_export(message)

    @router.message(F.text == "Сценарий игры")
    async def text_scenario(message: Message) -> None:
        await cmd_scenario(message)

    @router.callback_query(F.data.startswith("decision:"))
    async def on_decision(callback: CallbackQuery) -> None:
        if not callback.from_user:
            await callback.answer()
            return
        user = database.get_user_by_telegram_id(callback.from_user.id)
        if not user:
            await callback.answer("Сначала отправьте /start", show_alert=True)
            return
        game = database.get_active_game(user["id"])
        if not game:
            await callback.answer("Активная игра не найдена.", show_alert=True)
            return

        _, step, option_id = callback.data.split(":", maxsplit=2)
        if step != game["current_step"]:
            await callback.answer("Этот шаг уже неактуален.", show_alert=True)
            return

        decisions = dict(game["pending_decisions"])
        decisions[step] = option_id
        next_step = engine.step_after(step)
        database.save_decision(game_id=game["id"], decisions=decisions, next_step=next_step)

        await callback.answer("Решение сохранено.")
        await callback.message.edit_reply_markup(reply_markup=None)

        if next_step is not None:
            updated_game = database.get_active_game(user["id"])
            await send_current_question(callback.message, user, updated_game)
            return

        previous_round = database.get_last_round(game["id"])
        result = engine.apply_month(
            month=int(game["current_month"]),
            state=game["state"],
            decisions=decisions,
            previous_round=previous_round,
        )
        database.add_round(game_id=game["id"], result=result)
        rounds = database.get_rounds(game["id"])
        await callback.message.answer(build_round_result_text(result))

        if int(game["current_month"]) >= engine.total_months():
            summary = engine.calculate_final_summary(rounds)
            database.finish_game(
                game_id=game["id"],
                final_summary=summary,
                final_state=result["state_after"],
            )
            await callback.message.answer(build_student_final_text(summary, rounds))
            return

        database.advance_game(
            game_id=game["id"],
            next_month=int(game["current_month"]) + 1,
            next_state=result["state_after"],
            first_step=engine.decision_order[0],
        )
        next_game = database.get_active_game(user["id"])
        await send_current_question(callback.message, user, next_game)

    @router.message()
    async def on_text(message: Message) -> None:
        user = database.get_user_by_telegram_id(message.from_user.id)
        if not user:
            await cmd_start(message)
            return
        pending_action = user.get("pending_action")
        if pending_action == "awaiting_group_for_newgame":
            group_name = (message.text or "").strip()
            if not group_name:
                await message.answer("Название группы не должно быть пустым.")
                return
            database.set_user_group(user["telegram_id"], group_name)
            database.set_pending_action(user["telegram_id"], None)
            refreshed_user = database.get_user_by_telegram_id(user["telegram_id"])
            await message.answer(f"Группа '{group_name}' сохранена.")
            await start_new_game(message, refreshed_user)
            return
        await message.answer("Не понял сообщение. Используйте меню или команды.")

    return router
