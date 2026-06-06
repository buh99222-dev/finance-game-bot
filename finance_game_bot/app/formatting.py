from __future__ import annotations

from typing import Iterable


def format_money(value: float) -> str:
    rounded = int(round(value))
    return f"{rounded:,}".replace(",", " ") + " ₽"


def format_percent(value: float) -> str:
    return f"{value:.1f}%"


def format_number(value: float) -> str:
    return f"{value:,.0f}".replace(",", " ")


def join_lines(lines: Iterable[str]) -> str:
    return "\n".join(line for line in lines if line)
