import json
import unittest
from pathlib import Path

from margin_stress_lab.reverse import first_shortfall


class ReverseTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parents[1] / "examples/demo.json").read_bytes())

    def test_boundary(self):
        self.assertEqual(first_shortfall(self.data, "X", -1, 10, 1000)["move_bp"], -560)
        self.assertEqual(first_shortfall(self.data, "X", 1, 10, 1000)["move_bp"], 730)

    def test_no_hit(self):
        self.assertIsNone(first_shortfall(self.data, "X", 1, 20, 200))
