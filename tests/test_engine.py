import json
import unittest
from pathlib import Path

from margin_stress_lab.pricing import black76
from margin_stress_lab.engine import run


class EngineTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "demo.json"
        self.data = json.loads(path.read_text(encoding="utf-8"))

    def test_repeatable(self):
        self.assertEqual(run(self.data), run(self.data))

    def test_local_liquidity(self):
        r = run(self.data)["scenarios"]["split"]
        self.assertEqual((r["pnl"], r["funding"], r["funding_if_pooled"]), (0, 130, 0))
        self.assertEqual(r["accounts"]["north"]["binding_scan"], "down")

    def test_netting(self):
        self.data["positions"][1]["account"] = "north"
        self.assertEqual(run(self.data)["scenarios"]["split"]["funding"], 0)

    def test_parity(self):
        args = (101, 88, 0.4, 126)
        self.assertAlmostEqual(black76("call", *args) - black76("put", *args), 13)

    def test_expiry(self):
        self.assertEqual(black76("put", 95, 100, 0.3, 0), 5)
        self.assertEqual(black76("call", 95, 100, 0, 60), 0)

    def test_fx(self):
        self.data["scenarios"]["translation"] = {"fx": {"EUR": 0.1}}
        self.assertEqual(run(self.data)["scenarios"]["translation"]["pnl"], 13.2)

    def test_option_spread(self):
        r = run(self.data)["scenarios"]["joint"]["accounts"]["options"]
        self.assertLess(r["pnl_by_id"]["written"], 0)
        self.assertGreater(r["pnl_by_id"]["wing"], 0)

    def test_duplicate_id(self):
        self.data["positions"].append(self.data["positions"][0])
        with self.assertRaises(ValueError):
            run(self.data)

    def test_bad_price(self):
        self.data["scans"]["down"]["price"]["X"] = -1
        with self.assertRaises(ValueError):
            run(self.data)

    def test_unknown_factor(self):
        self.data["scenarios"]["typo"] = {"vol": {"Z": 0.1}}
        with self.assertRaises(ValueError):
            run(self.data)
