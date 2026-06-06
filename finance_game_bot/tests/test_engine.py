from __future__ import annotations

import unittest
from pathlib import Path

from finance_game_bot.app.engine import GameEngine
from finance_game_bot.app.scenario import load_scenario


class GameEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        scenario_path = Path(__file__).resolve().parents[1] / "data" / "scenario.json"
        cls.engine = GameEngine(load_scenario(scenario_path))

    def test_apply_month_returns_expected_metrics(self) -> None:
        result = self.engine.apply_month(
            month=1,
            state=self.engine.initial_state(),
            decisions={
                "price": "price_keep",
                "delay": "delay_45",
                "purchase": "plan",
                "stock": "stock_keep",
                "credit": "credit_none",
                "expenses": "expenses_keep",
                "receivables": "unchanged",
            },
            previous_round=None,
        )
        self.assertEqual(result["month"], 1)
        self.assertIn("cash_balance", result)
        self.assertIn("comment", result)
        self.assertGreater(result["revenue"], 0)
        self.assertGreater(result["state_after"]["unit_price"], 0)

    def test_final_summary_is_bounded(self) -> None:
        state = self.engine.initial_state()
        rounds = []
        previous = None
        for month in range(1, self.engine.total_months() + 1):
            result = self.engine.apply_month(
                month=month,
                state=state,
                decisions={
                    "price": "price_keep",
                    "delay": "delay_30",
                    "purchase": "reduce_20",
                    "stock": "stock_discount_20",
                    "credit": "credit_none",
                    "expenses": "expenses_keep",
                    "receivables": "soft_reminder",
                },
                previous_round=previous,
            )
            rounds.append(result)
            state = result["state_after"]
            previous = result
        summary = self.engine.calculate_final_summary(rounds)
        self.assertGreaterEqual(summary["final_score"], 0)
        self.assertLessEqual(summary["final_score"], 100)
        self.assertTrue(summary["final_status"])


if __name__ == "__main__":
    unittest.main()
