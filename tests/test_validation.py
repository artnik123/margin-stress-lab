import unittest

from margin_stress_lab.validation import implied, tree, coverage
from margin_stress_lab.pricing import black76


class ValidationTests(unittest.TestCase):
    def test_roundtrip(self):
        for kind in ("call", "put"):
            for strike in (80, 100, 120):
                p = black76(kind, 100, strike, 0.42, 60)
                self.assertAlmostEqual(implied(kind, 100, strike, 60, p), 0.42)

    def test_bounds(self):
        for value in (4, 100):
            with self.assertRaises(ValueError):
                implied("call", 100, 95, 60, value)

    def test_parity(self):
        args = (101, 88, 0.4, 90, 128)
        self.assertAlmostEqual(tree("call", *args) - tree("put", *args), 13)

    def test_convergence(self):
        for k in (90, 100, 110):
            args = ("put", 100, k, 0.32, 90)
            self.assertLess(abs(tree(*args, 512) - black76(*args)), 0.01)

    def test_exceptions(self):
        r = coverage([0] * 250 + [-0.5, 0])
        self.assertEqual(r["exceptions"], 1)
        self.assertEqual(coverage([0] * 270)["exceptions"], 0)
