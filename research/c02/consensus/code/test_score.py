"""Small executable checks using fabricated values only."""
from decimal import Decimal as D
import unittest

from score import bh, derive, directions, dm, metrics, rounded
from verify import compare_losses, F


class ScoringTests(unittest.TestCase):
    def test_sign_boundaries(self):
        self.assertEqual(derive(D("2"), D("1.05"), D(1))["hit"], 1)
        self.assertEqual(derive(D("2"), D("0.95"), D(1))["hit"], 0)
        self.assertEqual(derive(D("1"), D("0.95"), D(1))["hit"], 0)
        self.assertEqual(derive(D("0"), D(".049999999999"), D(0))["hit"], "")
        self.assertEqual(derive(D("1"), D("0.99"), None)["hit"], "")

    def test_exact_gap_membership(self):
        gaps = ("0.0499999", "-0.05", "0.0999999", "0.10", "-0.1999999", "-0.20")
        data = {i: (D(g), D(0), D(1)) for i, g in enumerate(gaps)}
        result = metrics([{}]*len(gaps), "archive", data)
        self.assertEqual(tuple(result[k+"_n"] for k in ("gap005", "gap010", "gap020")), (5, 3, 1))
        self.assertEqual(result["gap010_hits"], 1)
        self.assertEqual(result["gap020_hits"], 0)
        self.assertEqual(result["gap010_mean_surprise"], 1.0)

    def test_negative_and_positive_prints(self):
        for sign in (-1, 1):
            self.assertEqual(rounded(sign*D("0.15")), str(sign*D("0.2")))
            self.assertEqual(rounded(sign*D("0.04999")), "0.0")
        self.assertEqual(derive(D("3.0"), D("2.95"), D("3.1"))["model_correct"], 1)

    def test_flats_and_exact_tails(self):
        stat = directions([(D(1), D(0))]+[(D(-1), D(-1))]*5)
        self.assertEqual((stat["hits"], stat["flats"], stat["n"]), (5, 1, 6))
        self.assertEqual(stat["binom_p"], 14/64)
        self.assertEqual(stat["nonflat_rate"], 1)
        self.assertEqual(stat["nonflat_p"], 2/32)

    def test_missing_and_tiny_samples(self):
        s = metrics([], "archive", {})
        self.assertEqual(s["n"], 0)
        for name in ("dm", "model_mae", "consensus_rmse", "gap010_rate", "gap020_binom_p"):
            self.assertIsNone(s[name])
        self.assertEqual(dm({i: D(i) for i in range(4)}), (None, None))
        self.assertEqual(dm({i: D(3) for i in range(30)}), (None, None))

    def test_dated_losses(self):
        # Two blocks separated by 20 calendar months must not be compressed into adjacent months.
        losses = {i: D(x) for i, x in zip((0, 1, 2, 23, 24, 25), (1, 1, 3, -2, 3, -1))}
        stat, p = dm(losses)
        other, p2 = compare_losses({i: F(x) for i, x in losses.items()})
        self.assertAlmostEqual(stat, other, 12)
        self.assertAlmostEqual(p, p2, 12)
        self.assertGreater(stat, 0)
        self.assertNotAlmostEqual(stat, dm(dict(enumerate(losses.values())))[0])

    def test_adjustment(self):
        rows = [{"dm_p": x, "dm_q": None} for x in (None, 0.1, 0.02, 0.03)]
        bh([(r, "dm_p") for r in rows])
        self.assertIsNone(rows[0]["dm_q"])
        self.assertAlmostEqual(rows[1]["dm_q"], 0.4/3)
        self.assertAlmostEqual(rows[2]["dm_q"], 0.06)
        self.assertAlmostEqual(rows[3]["dm_q"], 0.06)


if __name__ == "__main__":
    unittest.main()
