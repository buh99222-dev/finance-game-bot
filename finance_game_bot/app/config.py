from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(slots=True)
class AppConfig:
    bot_token: str
    teacher_ids: set[int]
    db_path: Path
    scenario_path: Path
    export_dir: Path


def load_config(base_dir: Path) -> AppConfig:
    load_dotenv(base_dir / ".env")

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is not set")

    teacher_ids_raw = os.getenv("TEACHER_IDS", "")
    teacher_ids = {
        int(chunk.strip())
        for chunk in teacher_ids_raw.split(",")
        if chunk.strip()
    }

    return AppConfig(
        bot_token=bot_token,
        teacher_ids=teacher_ids,
        db_path=base_dir / "game.db",
        scenario_path=base_dir / "data" / "scenario.json",
        export_dir=base_dir / "exports",
    )
