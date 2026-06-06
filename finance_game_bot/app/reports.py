from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from finance_game_bot.app.formatting import format_money, format_percent, join_lines


def build_round_result_text(result: dict[str, Any]) -> str:
    event_title = result.get("event_text")
    if not event_title and isinstance(result.get("event"), dict):
        event_title = result["event"].get("title", "")
    return join_lines(
        [
            f"Итоги месяца {result['month']}",
            f"Событие: {event_title}",
            "",
            f"Выручка: {format_money(result['revenue'])}",
            f"Валовая маржа: {format_percent(result['gross_margin'])}",
            f"Прибыль: {format_money(result['profit'])}",
            f"Денежный поток: {format_money(result['cash_flow'])}",
            f"Остаток денег: {format_money(result['cash_balance'])}",
            f"Дебиторка: {format_money(result['receivables'])}",
            f"Запасы: {format_money(result['inventory'])}",
            f"Кредит: {format_money(result['credit'])}",
            f"Риск: {result['risk_score']} баллов ({result['risk_level']})",
            "",
            result["comment"],
        ]
    )


def build_student_final_text(summary: dict[str, Any], rounds: list[dict[str, Any]]) -> str:
    month_lines = [
        f"{round_item['month']}. прибыль {format_money(round_item['profit'])}, риск {round_item['risk_score']}"
        for round_item in rounds
    ]
    recommendation_lines = [f"- {item}" for item in summary["recommendations"]]
    return join_lines(
        [
            f"Ваш результат: {summary['final_score']} баллов",
            f"Статус: {summary['final_status']}",
            "",
            f"Деньги на конец: {format_money(summary['cash_balance'])}",
            f"Прибыль за 6 месяцев: {format_money(summary['total_profit'])}",
            f"Средняя валовая маржа: {format_percent(summary['average_margin'])}",
            f"Дебиторка: {format_money(summary['receivables'])}",
            f"Запасы: {format_money(summary['inventory'])}",
            f"Кредит: {format_money(summary['credit'])}",
            f"Максимальный риск: {summary['max_risk']}",
            "",
            "Динамика по месяцам:",
            *month_lines,
            "",
            f"Главная ошибка: {summary['main_mistake']}",
            f"Лучшее решение: {summary['best_decision']}",
            "",
            "Рекомендации:",
            *recommendation_lines,
        ]
    )


def build_rating_text(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "Рейтинг пока пуст."
    lines = ["Рейтинг студентов:"]
    for index, row in enumerate(rows, start=1):
        name = row["display_name"] or row["username"] or f"user_{row['telegram_id']}"
        lines.append(f"{index}. {name} — {row['final_score']} баллов ({row['final_status']})")
    return "\n".join(lines)


def build_teacher_results_text(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "Пока нет завершенных игр."
    lines = ["Последние результаты:"]
    for row in rows:
        name = row["display_name"] or row["username"] or f"user_{row['telegram_id']}"
        group_name = row["group_name"] or "Без группы"
        lines.append(
            f"- {name} [{group_name}] — {row['final_score']} баллов, статус: {row['final_status']}"
        )
    return "\n".join(lines)


def build_scenario_text(scenario: dict[str, Any]) -> str:
    initial = scenario["initial_state"]
    lines = [
        f"Сценарий: {scenario['name']}",
        f"Раундов: {scenario['months']}",
        "",
        f"Стартовые деньги: {format_money(initial['cash'])}",
        f"Стартовая дебиторка: {format_money(initial['receivables'])}",
        f"Стартовые запасы: {format_money(initial['inventory'])}",
        f"Стартовый кредит: {format_money(initial['credit'])}",
        "",
        "События по месяцам:",
    ]
    for event in scenario["events"]:
        lines.append(f"- {event['month']}. {event['title']}")
    return "\n".join(lines)


def export_results_csv(rows: list[dict[str, Any]], path: Path) -> Path:
    fieldnames = [
        "display_name",
        "username",
        "group_name",
        "finished_at",
        "final_score",
        "final_status",
        "cash_balance",
        "total_profit",
        "average_margin",
        "receivables",
        "inventory",
        "credit",
        "max_risk",
        "main_mistake",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path
