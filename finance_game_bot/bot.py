from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher

from finance_game_bot.app.config import load_config
from finance_game_bot.app.database import GameDatabase
from finance_game_bot.app.engine import GameEngine
from finance_game_bot.app.handlers import build_router
from finance_game_bot.app.scenario import load_scenario


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    base_dir = Path(__file__).resolve().parent
    config = load_config(base_dir)
    scenario = load_scenario(config.scenario_path)

    config.export_dir.mkdir(parents=True, exist_ok=True)

    database = GameDatabase(config.db_path)
    database.initialize()

    engine = GameEngine(scenario=scenario)
    bot = Bot(token=config.bot_token)
    dispatcher = Dispatcher()
    dispatcher.include_router(build_router(database=database, engine=engine, config=config))

    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
