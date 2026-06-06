from __future__ import annotations

from copy import deepcopy
from statistics import mean
from typing import Any


class GameEngine:
    def __init__(self, scenario: dict[str, Any]) -> None:
        self.scenario = scenario
        self.initial_state_template = scenario["initial_state"]
        self.decision_order: list[str] = scenario["decision_order"]
        self.events_by_month = {event["month"]: event for event in scenario["events"]}
        self.decision_maps = {
            step: {option["id"]: option for option in definition["options"]}
            for step, definition in scenario["decisions"].items()
        }

    def initial_state(self) -> dict[str, float]:
        return deepcopy(self.initial_state_template)

    def scenario_name(self) -> str:
        return str(self.scenario["name"])

    def total_months(self) -> int:
        return int(self.scenario["months"])

    def event_for_month(self, month: int) -> dict[str, Any]:
        return self.events_by_month[month]

    def prompt_for_step(self, step: str) -> str:
        return str(self.scenario["decisions"][step]["prompt"])

    def options_for_step(self, step: str) -> list[dict[str, Any]]:
        return list(self.scenario["decisions"][step]["options"])

    def option_by_id(self, step: str, option_id: str) -> dict[str, Any]:
        return self.decision_maps[step][option_id]

    def step_after(self, step: str) -> str | None:
        index = self.decision_order.index(step)
        if index + 1 >= len(self.decision_order):
            return None
        return self.decision_order[index + 1]

    def month_intro(self, month: int, state: dict[str, float]) -> str:
        event = self.event_for_month(month)
        return (
            f"Месяц {month}/{self.total_months()}\n"
            f"Событие: {event['title']}\n\n"
            "Стартовые показатели:\n"
            f"- Деньги: {state['cash']:,.0f} ₽\n"
            f"- Дебиторка: {state['receivables']:,.0f} ₽\n"
            f"- Запасы: {state['inventory']:,.0f} ₽\n"
            f"- Кредит: {state['credit']:,.0f} ₽\n"
            f"- Цена: {state['unit_price']:,.0f} ₽\n"
            f"- Себестоимость: {state['unit_cost']:,.0f} ₽"
        ).replace(",", " ")

    def apply_month(
        self,
        *,
        month: int,
        state: dict[str, float],
        decisions: dict[str, str],
        previous_round: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        current_state = deepcopy(state)
        event = self.event_for_month(month)

        price_option = self.option_by_id("price", decisions["price"])
        delay_option = self.option_by_id("delay", decisions["delay"])
        purchase_option = self.option_by_id("purchase", decisions["purchase"])
        stock_option = self.option_by_id("stock", decisions["stock"])
        credit_option = self.option_by_id("credit", decisions["credit"])
        expenses_option = self.option_by_id("expenses", decisions["expenses"])
        receivables_option = self.option_by_id("receivables", decisions["receivables"])

        base_sales_volume = float(self.initial_state_template["sales_volume"])
        base_fixed_costs = float(self.initial_state_template["fixed_costs"])

        unit_price = current_state["unit_price"] * (1 + float(price_option["price_delta"]))
        unit_cost = current_state["unit_cost"] * (1 + float(event.get("unit_cost_delta", 0.0)))
        annual_credit_rate = max(
            current_state["annual_credit_rate"] + float(event.get("credit_rate_delta", 0.0)),
            0.0,
        )

        volume_factor = (
            1
            + float(price_option["volume_delta"])
            + float(delay_option["volume_delta"])
            + float(expenses_option["volume_delta"])
            + float(receivables_option["volume_delta"])
            + float(event.get("volume_delta", 0.0))
        )
        sales_volume = max(int(round(base_sales_volume * max(volume_factor, 0.1))), 0)

        revenue = unit_price * sales_volume
        cogs = unit_cost * sales_volume
        gross_profit = revenue - cogs
        gross_margin = (gross_profit / revenue * 100) if revenue else 0.0

        fixed_costs = base_fixed_costs * (1 + float(expenses_option["fixed_cost_delta"]))
        interest = current_state["credit"] * annual_credit_rate / 12

        supplier_payments = cogs * 0.5
        loan_delta = float(credit_option["credit_delta"])
        loan_inflow = max(float(credit_option["cash_delta"]), 0.0)
        loan_repayment = abs(loan_delta) if loan_delta < 0 else 0.0

        current_collections = revenue * float(delay_option["current_payment_share"])
        old_receivables_collection = current_state["receivables"] * float(delay_option["old_receivables_collection_rate"])
        stock_cash = float(stock_option["cash_inflow"])
        receivables_cash = float(receivables_option["cash_inflow"])
        factoring_amount = float(receivables_option.get("factoring_amount", 0.0))
        receivables_cost = float(receivables_option["extra_cost"])

        inflows = current_collections + old_receivables_collection + stock_cash + loan_inflow + receivables_cash
        payments = supplier_payments + fixed_costs + interest + loan_repayment + receivables_cost
        cash_flow = inflows - payments
        end_cash = current_state["cash"] + cash_flow

        unpaid_revenue = revenue * (1 - float(delay_option["current_payment_share"]))
        end_receivables = max(
            current_state["receivables"] + unpaid_revenue - old_receivables_collection - factoring_amount,
            0.0,
        )

        purchases = cogs * float(purchase_option["purchase_factor"])
        end_inventory = max(
            current_state["inventory"] + purchases - cogs + float(stock_option["inventory_delta"]),
            0.0,
        )

        end_credit = max(current_state["credit"] + max(loan_delta, 0.0) - loan_repayment, 0.0)

        profit = gross_profit - fixed_costs - interest + float(stock_option["profit_impact"]) - receivables_cost

        end_state = {
            "cash": end_cash,
            "receivables": end_receivables,
            "inventory": end_inventory,
            "credit": end_credit,
            "unit_price": unit_price,
            "unit_cost": unit_cost,
            "annual_credit_rate": annual_credit_rate,
            "sales_volume": float(sales_volume),
            "fixed_costs": base_fixed_costs,
        }

        risk_score, risk_level = self._calculate_risk(
            revenue=revenue,
            gross_margin=gross_margin,
            profit=profit,
            cash_balance=end_cash,
            cash_flow=cash_flow,
            receivables=end_receivables,
            inventory=end_inventory,
            credit=end_credit,
            previous_round=previous_round,
        )

        comment = self._build_comment(
            state_before=current_state,
            revenue=revenue,
            gross_margin=gross_margin,
            profit=profit,
            cash_balance=end_cash,
            receivables=end_receivables,
            inventory=end_inventory,
            credit=end_credit,
            previous_round=previous_round,
            expenses_option=expenses_option,
            purchase_option=purchase_option,
        )

        return {
            "month": month,
            "event": event,
            "decisions": decisions,
            "state_before": current_state,
            "state_after": end_state,
            "unit_price": unit_price,
            "unit_cost": unit_cost,
            "sales_volume": sales_volume,
            "revenue": revenue,
            "cogs": cogs,
            "gross_profit": gross_profit,
            "gross_margin": gross_margin,
            "fixed_costs": fixed_costs,
            "interest": interest,
            "profit": profit,
            "cash_flow": cash_flow,
            "cash_balance": end_cash,
            "receivables": end_receivables,
            "inventory": end_inventory,
            "credit": end_credit,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "comment": comment,
        }

    def calculate_final_summary(self, rounds: list[dict[str, Any]]) -> dict[str, Any]:
        last_round = rounds[-1]
        initial = self.initial_state_template
        total_profit = sum(float(round_item["profit"]) for round_item in rounds)
        average_margin = mean(float(round_item["gross_margin"]) for round_item in rounds)
        max_risk = max(int(round_item["risk_score"]) for round_item in rounds)

        baseline_profit_per_month = (
            initial["unit_price"] * initial["sales_volume"]
            - initial["unit_cost"] * initial["sales_volume"]
            - initial["fixed_costs"]
            - initial["credit"] * initial["annual_credit_rate"] / 12
        )
        profit_target = max(baseline_profit_per_month * self.total_months(), 1.0)

        cash_score = self._ratio_score(last_round["cash_balance"], initial["cash"], allow_overflow=False)
        profit_score = self._ratio_score(total_profit, profit_target, allow_overflow=False)
        margin_score = self._ratio_score(average_margin, initial["gross_margin_pct"], allow_overflow=False)
        inventory_score = self._reduction_score(initial["inventory"], last_round["inventory"], target_reduction=0.4)
        receivables_score = self._reduction_score(initial["receivables"], last_round["receivables"], target_reduction=0.4)
        credit_score = 100.0 if last_round["credit"] <= initial["credit"] else max(
            0.0,
            100.0 - ((last_round["credit"] - initial["credit"]) / initial["credit"]) * 120.0,
        )

        weighted_score = (
            cash_score * 0.25
            + profit_score * 0.20
            + margin_score * 0.15
            + inventory_score * 0.15
            + receivables_score * 0.15
            + credit_score * 0.10
        )
        final_score = int(round(max(0.0, min(100.0, weighted_score))))

        return {
            "final_score": final_score,
            "final_status": self._status_for_score(final_score),
            "cash_balance": last_round["cash_balance"],
            "total_profit": total_profit,
            "average_margin": average_margin,
            "receivables": last_round["receivables"],
            "inventory": last_round["inventory"],
            "credit": last_round["credit"],
            "max_risk": max_risk,
            "main_mistake": self._main_mistake(rounds),
            "best_decision": self._best_decision(rounds),
            "recommendations": self._recommendations(rounds),
            "criteria": {
                "cash": round(cash_score, 1),
                "profit": round(profit_score, 1),
                "margin": round(margin_score, 1),
                "inventory": round(inventory_score, 1),
                "receivables": round(receivables_score, 1),
                "credit": round(credit_score, 1),
            },
        }

    def _calculate_risk(
        self,
        *,
        revenue: float,
        gross_margin: float,
        profit: float,
        cash_balance: float,
        cash_flow: float,
        receivables: float,
        inventory: float,
        credit: float,
        previous_round: dict[str, Any] | None,
    ) -> tuple[int, str]:
        score = 0
        if cash_balance < 0:
            score += 50
        elif cash_balance <= 300_000:
            score += 30
        if revenue and receivables > revenue * 0.7:
            score += 15
        if revenue and inventory > revenue * 0.8:
            score += 15
        if revenue and credit > revenue * 0.5:
            score += 10
        if gross_margin < 20:
            score += 10
        if previous_round and cash_flow < 0 and float(previous_round["cash_flow"]) < 0:
            score += 20
        if profit < 0:
            score += 10
        return score, self._risk_level(score)

    def _risk_level(self, score: int) -> str:
        if score <= 25:
            return "Низкий"
        if score <= 50:
            return "Средний"
        if score <= 75:
            return "Высокий"
        if score <= 100:
            return "Критический"
        return "Аварийный"

    def _status_for_score(self, score: int) -> str:
        if score >= 85:
            return "Антикризисный директор"
        if score >= 70:
            return "Устойчивый управленец"
        if score >= 55:
            return "Финансовый оптимист с рисками"
        if score >= 40:
            return "Компания выжила, но случайно"
        return "Бизнес красиво умер в Excel"

    def _ratio_score(self, actual: float, target: float, *, allow_overflow: bool) -> float:
        if target <= 0:
            return 0.0
        ratio = actual / target
        if not allow_overflow:
            ratio = min(ratio, 1.0)
        return max(0.0, ratio) * 100.0

    def _reduction_score(self, initial_value: float, final_value: float, *, target_reduction: float) -> float:
        if initial_value <= 0:
            return 0.0
        reduction = (initial_value - final_value) / initial_value
        return max(0.0, min(reduction / target_reduction, 1.0)) * 100.0

    def _build_comment(
        self,
        *,
        state_before: dict[str, float],
        revenue: float,
        gross_margin: float,
        profit: float,
        cash_balance: float,
        receivables: float,
        inventory: float,
        credit: float,
        previous_round: dict[str, Any] | None,
        expenses_option: dict[str, Any],
        purchase_option: dict[str, Any],
    ) -> str:
        comments: list[str] = []
        previous_revenue = float(previous_round["revenue"]) if previous_round else float(self.initial_state_template["revenue"])
        previous_margin = float(previous_round["gross_margin"]) if previous_round else float(self.initial_state_template["gross_margin_pct"])

        if profit > 0 and cash_balance < 0:
            comments.append("Компания прибыльна на бумаге, но уже вошла в кассовый разрыв.")
        if revenue > previous_revenue and gross_margin < previous_margin:
            comments.append("Рост продаж достигнут за счет ухудшения качества выручки.")
        if receivables > state_before["receivables"] * 1.2:
            comments.append("Дебиторка растет слишком быстро: вы фактически кредитуете клиентов.")
        if inventory > state_before["inventory"] * 1.2:
            comments.append("Деньги зависают в запасах, закупки стоит пересмотреть.")
        if credit > state_before["credit"] * 1.5:
            comments.append("Кредит спасает текущий месяц, но усиливает будущую нагрузку.")
        if gross_margin < 20:
            comments.append("Маржа опустилась в опасную зону, нужна работа с ценой и себестоимостью.")
        if cash_balance > 1_000_000 and profit > 0:
            comments.append("Решения выглядят сбалансированными: есть и прибыль, и ликвидность.")
        if float(purchase_option["purchase_factor"]) < 1.0 and revenue < previous_revenue:
            comments.append("Экономия на закупках помогла деньгам, но уже бьет по продажам.")
        if float(expenses_option["fixed_cost_delta"]) <= -0.2 and revenue < previous_revenue:
            comments.append("Слишком резкое сокращение расходов ослабило коммерческий результат.")
        if not comments:
            comments.append("Месяц прошел без критических перекосов, но запас устойчивости еще можно усилить.")
        return " ".join(comments)

    def _main_mistake(self, rounds: list[dict[str, Any]]) -> str:
        if any(float(round_item["cash_balance"]) < 0 for round_item in rounds):
            return "Допустили кассовый разрыв и слишком поздно взялись за ликвидность."
        last_round = rounds[-1]
        if float(last_round["receivables"]) > float(self.initial_state_template["receivables"]):
            return "Поздно начали работать с дебиторской задолженностью."
        if float(last_round["inventory"]) > float(self.initial_state_template["inventory"]) * 0.9:
            return "Недостаточно быстро высвобождали деньги из запасов."
        if float(last_round["credit"]) > float(self.initial_state_template["credit"]):
            return "Рост кредита замаскировал системные проблемы бизнеса."
        return "Критических ошибок нет, но решения могли быть последовательнее."

    def _best_decision(self, rounds: list[dict[str, Any]]) -> str:
        for round_item in rounds:
            if round_item["decisions"]["receivables"] in {"strict_control", "factoring"}:
                return "Своевременная работа с дебиторкой помогла удержать ликвидность."
        for round_item in rounds:
            if round_item["decisions"]["purchase"] in {"reduce_20", "reduce_40"}:
                return "Контроль закупок помог разгрузить склад и высвободить деньги."
        return "Сбалансированное управление ценой и расходами дало лучший эффект."

    def _recommendations(self, rounds: list[dict[str, Any]]) -> list[str]:
        last_round = rounds[-1]
        recommendations: list[str] = []
        if float(last_round["receivables"]) > float(self.initial_state_template["receivables"]) * 0.8:
            recommendations.append("Ужесточите контроль оплаты клиентов и лимиты дебиторки.")
        if float(last_round["inventory"]) > float(self.initial_state_template["inventory"]) * 0.7:
            recommendations.append("Сократите закупки и быстрее выводите медленные позиции со склада.")
        if float(last_round["credit"]) > float(self.initial_state_template["credit"]):
            recommendations.append("Не закрывайте операционные проблемы новым кредитом без пересмотра модели продаж.")
        if float(last_round["cash_balance"]) < 300_000:
            recommendations.append("Держите запас ликвидности и заранее планируйте кассовые разрывы.")
        if not recommendations:
            recommendations.append("Сохраняйте баланс между ростом продаж и качеством денежного потока.")
        while len(recommendations) < 3:
            recommendations.append("Проверяйте, как каждое решение влияет одновременно на прибыль, деньги и риск.")
        return recommendations[:3]
