from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


class GameDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL UNIQUE,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    role TEXT NOT NULL DEFAULT 'student',
                    group_name TEXT,
                    pending_action TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS teacher_groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS games (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    scenario TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_month INTEGER NOT NULL,
                    current_step TEXT,
                    pending_decisions_json TEXT NOT NULL DEFAULT '{}',
                    state_json TEXT NOT NULL,
                    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    finished_at TEXT,
                    final_score INTEGER,
                    final_status TEXT,
                    final_summary_json TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS rounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    game_id INTEGER NOT NULL,
                    month INTEGER NOT NULL,
                    event_text TEXT NOT NULL,
                    price_decision TEXT NOT NULL,
                    delay_decision TEXT NOT NULL,
                    purchase_decision TEXT NOT NULL,
                    stock_decision TEXT NOT NULL,
                    credit_decision TEXT NOT NULL,
                    expenses_decision TEXT NOT NULL,
                    receivables_decision TEXT NOT NULL,
                    revenue REAL NOT NULL,
                    gross_margin REAL NOT NULL,
                    profit REAL NOT NULL,
                    cash_flow REAL NOT NULL,
                    cash_balance REAL NOT NULL,
                    receivables REAL NOT NULL,
                    inventory REAL NOT NULL,
                    credit REAL NOT NULL,
                    risk_score INTEGER NOT NULL,
                    risk_level TEXT NOT NULL,
                    comment TEXT NOT NULL,
                    state_before_json TEXT NOT NULL,
                    state_after_json TEXT NOT NULL,
                    decisions_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(game_id) REFERENCES games(id)
                );
                """
            )
            connection.commit()

    def upsert_user(
        self,
        *,
        telegram_id: int,
        username: str | None,
        first_name: str | None,
        last_name: str | None,
        role: str,
    ) -> dict[str, Any]:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO users (telegram_id, username, first_name, last_name, role, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    last_name = excluded.last_name,
                    role = excluded.role,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (telegram_id, username, first_name, last_name, role),
            )
            connection.commit()
        return self.get_user_by_telegram_id(telegram_id)

    def get_user_by_telegram_id(self, telegram_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE telegram_id = ?",
                (telegram_id,),
            ).fetchone()
        return dict(row) if row else None

    def set_user_group(self, telegram_id: int, group_name: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE users
                SET group_name = ?, updated_at = CURRENT_TIMESTAMP
                WHERE telegram_id = ?
                """,
                (group_name.strip(), telegram_id),
            )
            connection.commit()

    def set_pending_action(self, telegram_id: int, action: str | None) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE users
                SET pending_action = ?, updated_at = CURRENT_TIMESTAMP
                WHERE telegram_id = ?
                """,
                (action, telegram_id),
            )
            connection.commit()

    def add_group(self, name: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO teacher_groups (name) VALUES (?)",
                (name.strip(),),
            )
            connection.commit()

    def list_groups(self) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT name FROM teacher_groups
                UNION
                SELECT DISTINCT COALESCE(group_name, '') AS name FROM users WHERE COALESCE(group_name, '') <> ''
                ORDER BY name
                """
            ).fetchall()
        return [row["name"] for row in rows]

    def create_game(self, *, user_id: int, scenario: str, initial_state: dict[str, Any], first_step: str) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO games (
                    user_id,
                    scenario,
                    status,
                    current_month,
                    current_step,
                    pending_decisions_json,
                    state_json
                )
                VALUES (?, ?, 'active', 1, ?, '{}', ?)
                """,
                (user_id, scenario, first_step, json.dumps(initial_state, ensure_ascii=False)),
            )
            connection.commit()
            return int(cursor.lastrowid)

    def get_active_game(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM games
                WHERE user_id = ? AND status = 'active'
                ORDER BY started_at DESC, id DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        return self._deserialize_game(row)

    def get_last_finished_game(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM games
                WHERE user_id = ? AND status = 'finished'
                ORDER BY finished_at DESC, id DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        return self._deserialize_game(row)

    def save_decision(
        self,
        *,
        game_id: int,
        decisions: dict[str, str],
        next_step: str | None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE games
                SET pending_decisions_json = ?, current_step = ?
                WHERE id = ?
                """,
                (json.dumps(decisions, ensure_ascii=False), next_step, game_id),
            )
            connection.commit()

    def add_round(self, *, game_id: int, result: dict[str, Any]) -> None:
        decisions = result["decisions"]
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO rounds (
                    game_id,
                    month,
                    event_text,
                    price_decision,
                    delay_decision,
                    purchase_decision,
                    stock_decision,
                    credit_decision,
                    expenses_decision,
                    receivables_decision,
                    revenue,
                    gross_margin,
                    profit,
                    cash_flow,
                    cash_balance,
                    receivables,
                    inventory,
                    credit,
                    risk_score,
                    risk_level,
                    comment,
                    state_before_json,
                    state_after_json,
                    decisions_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    game_id,
                    result["month"],
                    result["event"]["title"],
                    decisions["price"],
                    decisions["delay"],
                    decisions["purchase"],
                    decisions["stock"],
                    decisions["credit"],
                    decisions["expenses"],
                    decisions["receivables"],
                    result["revenue"],
                    result["gross_margin"],
                    result["profit"],
                    result["cash_flow"],
                    result["cash_balance"],
                    result["receivables"],
                    result["inventory"],
                    result["credit"],
                    result["risk_score"],
                    result["risk_level"],
                    result["comment"],
                    json.dumps(result["state_before"], ensure_ascii=False),
                    json.dumps(result["state_after"], ensure_ascii=False),
                    json.dumps(decisions, ensure_ascii=False),
                ),
            )
            connection.commit()

    def advance_game(
        self,
        *,
        game_id: int,
        next_month: int,
        next_state: dict[str, Any],
        first_step: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE games
                SET current_month = ?, current_step = ?, pending_decisions_json = '{}', state_json = ?
                WHERE id = ?
                """,
                (next_month, first_step, json.dumps(next_state, ensure_ascii=False), game_id),
            )
            connection.commit()

    def finish_game(self, *, game_id: int, final_summary: dict[str, Any], final_state: dict[str, Any]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE games
                SET
                    status = 'finished',
                    current_step = NULL,
                    pending_decisions_json = '{}',
                    state_json = ?,
                    finished_at = ?,
                    final_score = ?,
                    final_status = ?,
                    final_summary_json = ?
                WHERE id = ?
                """,
                (
                    json.dumps(final_state, ensure_ascii=False),
                    datetime.utcnow().isoformat(timespec="seconds"),
                    final_summary["final_score"],
                    final_summary["final_status"],
                    json.dumps(final_summary, ensure_ascii=False),
                    game_id,
                ),
            )
            connection.commit()

    def get_last_round(self, game_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM rounds
                WHERE game_id = ?
                ORDER BY month DESC
                LIMIT 1
                """,
                (game_id,),
            ).fetchone()
        return self._deserialize_round(row)

    def get_rounds(self, game_id: int) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM rounds
                WHERE game_id = ?
                ORDER BY month
                """,
                (game_id,),
            ).fetchall()
        return [self._deserialize_round(row) for row in rows]

    def get_rating(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    users.telegram_id,
                    users.username,
                    TRIM(COALESCE(users.first_name, '') || ' ' || COALESCE(users.last_name, '')) AS display_name,
                    games.final_score,
                    games.final_status
                FROM games
                JOIN users ON users.id = games.user_id
                WHERE games.status = 'finished'
                ORDER BY games.final_score DESC, games.finished_at ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_finished_games(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    users.telegram_id,
                    users.username,
                    users.group_name,
                    TRIM(COALESCE(users.first_name, '') || ' ' || COALESCE(users.last_name, '')) AS display_name,
                    games.id,
                    games.finished_at,
                    games.final_score,
                    games.final_status,
                    games.final_summary_json
                FROM games
                JOIN users ON users.id = games.user_id
                WHERE games.status = 'finished'
                ORDER BY games.finished_at DESC, games.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["final_summary"] = json.loads(item["final_summary_json"]) if item["final_summary_json"] else {}
            result.append(item)
        return result

    def export_rows(self) -> list[dict[str, Any]]:
        rows = self.list_finished_games(limit=500)
        export_data: list[dict[str, Any]] = []
        for row in rows:
            summary = row["final_summary"]
            export_data.append(
                {
                    "display_name": row["display_name"] or row["username"] or f"user_{row['telegram_id']}",
                    "username": row["username"] or "",
                    "group_name": row["group_name"] or "",
                    "finished_at": row["finished_at"] or "",
                    "final_score": row["final_score"] or 0,
                    "final_status": row["final_status"] or "",
                    "cash_balance": summary.get("cash_balance", 0),
                    "total_profit": summary.get("total_profit", 0),
                    "average_margin": summary.get("average_margin", 0),
                    "receivables": summary.get("receivables", 0),
                    "inventory": summary.get("inventory", 0),
                    "credit": summary.get("credit", 0),
                    "max_risk": summary.get("max_risk", 0),
                    "main_mistake": summary.get("main_mistake", ""),
                }
            )
        return export_data

    def reset_user_games(self, telegram_id: int) -> bool:
        user = self.get_user_by_telegram_id(telegram_id)
        if not user:
            return False
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE games
                SET status = 'cancelled', current_step = NULL, finished_at = ?
                WHERE user_id = ? AND status = 'active'
                """,
                (datetime.utcnow().isoformat(timespec="seconds"), user["id"]),
            )
            connection.commit()
        return True

    def _deserialize_game(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        item = dict(row)
        item["pending_decisions"] = json.loads(item["pending_decisions_json"])
        item["state"] = json.loads(item["state_json"])
        item["final_summary"] = json.loads(item["final_summary_json"]) if item["final_summary_json"] else None
        return item

    def _deserialize_round(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        item = dict(row)
        item["state_before"] = json.loads(item["state_before_json"])
        item["state_after"] = json.loads(item["state_after_json"])
        item["decisions"] = json.loads(item["decisions_json"])
        return item

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection
