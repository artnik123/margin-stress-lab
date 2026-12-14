import json
import unittest
from pathlib import Path

from margin_stress_lab.paths import run_paths as run
from margin_stress_lab.treasury import Treasury
from margin_stress_lab.factors import tail, generate, sensitivities
from margin_stress_lab.paths import evaluate, market_path


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parents[1] / "examples/paths.json").read_bytes())

    def bank(self):
        return Treasury(self.data["accounts"], self.data["routes"], 15)

    def test_pending_does_not_count_as_cash(self):
        bank = self.bank()
        first = bank.allocate(1, {"north": -9000, "south": 20000, "options": 0})
        self.assertEqual(first["north"], -9000)
        self.assertEqual(first["south"], 10992)
        second = bank.allocate(2, {"north": -9000, "south": 20000, "options": 0})
        self.assertEqual(second["north"], 0)
        self.assertEqual(len(bank.log), 1)

    def test_no_double_funding(self):
        self.data["routes"][0]["days"] = 3
        bank = self.bank()
        for day in range(1, 4):
            bank.allocate(day, {"north": 10000, "south": -4000, "options": 0})
        self.assertEqual(len(bank.log), 1)

    def test_conservation(self):
        bank = self.bank()
        for day in range(1, 15):
            x = 35000 * (-1) ** day
            free = bank.allocate(day, {"north": x, "south": -x, "options": 0})
            transit = sum(t["amount"] for t in bank.pending)
            self.assertEqual(sum(free.values()) + transit + sum(bank.fees.values()), 0)

    def test_currency(self):
        self.data["routes"][0]["target"] = "options"
        with self.assertRaises(ValueError):
            self.bank()

    def test_delta(self):
        rows = sensitivities(self.data["positions"])
        self.assertEqual([r["delta"] for r in rows[:2]], [10, -10])
        self.assertLess(rows[2]["vega_1pp"], 0)
        self.assertGreater(rows[3]["gamma"], 0)

    def test_empirical_tail(self):
        self.assertEqual(tail([1, 2, 3, 4, 5], 0.7), {"var": 4, "expected_shortfall": 4.67})

    def test_expiry(self):
        self.data["positions"][2]["days"] = 2
        with self.assertRaises(ValueError):
            run(self.data)

    def test_replay_worst(self):
        self.data["simulation"]["paths"] = 10
        worst = run(self.data)["simulation"]["worst"]
        self.assertEqual(worst["shocks"], list(generate(self.data["simulation"], worst["seed"])))
        result = evaluate(self.data, market_path(self.data, worst["shocks"]), self.data["routes"])
        self.assertEqual(result["days"], worst["days"])

    def test_delay_can_hurt(self):
        self.data["simulation"]["paths"] = 2
        p = run(self.data)["policies"]
        self.assertGreater(p["scheduled"]["gap_days"], p["passive"]["gap_days"])
        self.assertLess(p["instant"]["gap_days"], p["passive"]["gap_days"])

    def test_invalid_loading(self):
        self.data["simulation"]["factors"][0]["loading"] = 1.01
        with self.assertRaises(ValueError):
            run(self.data)
