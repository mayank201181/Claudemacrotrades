"""Independent synthetic checks for the panel engine. Run after freezing."""
import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

import atr
import panel
import stay
import guard
import headline
import durations


def tape(n=450):
    t = np.arange(n)
    c = 110+np.sin(t/5)+np.cos(t/4)
    return pd.DataFrame(dict(date=pd.bdate_range("2000-01-03", periods=n), close=c, value=c,
                             high=c+1, low=c-1, vol=1., block=0, segment="A", atr=2.,
                             is_proxy=False, clock="US"))


class Tests(unittest.TestCase):
    def test_middle_resets_and_threshold_is_strict(self):
        p = np.array([.8, .8, .8, .10, .2, .2, .15, .2, .16, .04, .16, .16, .16, .03])
        a = np.full(len(p), .1)
        for side, values in [(1, p), (-1, 1-p)]:
            r = panel.runs(values, side, atr=a, margin=.5)
            self.assertEqual(r.starts.tolist(), [3, 13])
            self.assertEqual(r.stops.tolist(), [10, 14])
            self.assertEqual(r.confirmed.tolist(), [12, 14])
            self.assertEqual(r.complete.tolist(), [True, False])
            self.assertEqual(r.entries(5).tolist(), [9])
            self.assertEqual(r.entries(1).tolist(), [3, 13])
            self.assertEqual(panel.runs(values, side, atr=a, margin=1).starts.tolist(), [3])
            self.assertEqual(panel.runs(values, side, mode="zero").starts.tolist(), [3, 9, 13])
            np.testing.assert_equal(panel.runs(values, side, mode="strict").starts, [3, 9, 13])

    def test_truncation_and_segments(self):
        p = np.array([.5, .5, .5, .1, .03, .01, .05, .04, .6, .6, .6, .1])
        r = panel.runs(p, segments=np.arange(len(p)) >= 5, atr=np.ones(len(p))*.1)
        np.testing.assert_equal(r.starts, [3, 11])
        np.testing.assert_equal(r.stops, [5, 12])
        np.testing.assert_equal(r.complete, [False, False])
        np.testing.assert_equal(r.entries(2), [4])

    def test_random_parity_with_independent_daily_loop(self):
        rng = np.random.default_rng(42)
        p = rng.random(2500)
        p[100] = np.nan
        p[1072:1085] = np.nan
        block = np.arange(len(p))//400
        atr_frac = rng.random(len(p))*.3
        for side in (1, -1):
            for m in (0, .5, 1.):
                r = panel.runs(p, side, segments=block, atr=atr_frac, margin=m)
                expected = stay.episodes(p.tolist(), side, segments=block.tolist(),
                                         atr_fraction=atr_frac.tolist(), m=m)
                actual = [(i, j-1, k) for i, j, k, done in zip(
                    r.starts, r.stops, r.confirmed, r.complete) if done]
                self.assertEqual(actual, [e for e in expected if e[-1] is not None])
                for k in panel.K:
                    hits = r.entries(k)
                    self.assertEqual(len(set(r.start[hits])), len(hits))
                    self.assertTrue(np.all(r.zone[hits] & (r.age[hits] >= k)))

    def test_forward_units_and_control_dates(self):
        f = tape()
        f.loc[220:, "block"] = 1
        f["value"] = f.close + 75
        v = panel.forward(f, "WTI", "native")
        y = panel.forward(f, "curve", "bp")
        self.assertAlmostEqual(v["r5"][210], (f.close[215]-f.close[210])/np.sqrt(5))
        self.assertTrue(np.isnan(v["r5"][215]))
        self.assertTrue(np.isnan(v["r2"][-1]))
        self.assertAlmostEqual(v["native5"][210], 100*y["native5"][210]/f.close[210])
        f["vol"] = 0.
        self.assertTrue(np.isnan(panel.forward(f, "curve", "bp")["r5"]).all())

    def test_simple_exit_atr_requires_fourteen_real(self):
        f = tape(150)
        f.loc[80, ["high", "low"]] = np.nan
        f.loc[110:, "block"] = 1
        real, absolute, _ = atr.components(f)
        self.assertEqual(real.iat[14], 2.)
        self.assertTrue(real.iloc[80:94].isna().all())
        self.assertTrue(absolute.iloc[80:94].notna().all())
        self.assertTrue(absolute.iloc[110:124].isna().all())
        self.assertEqual(real.iat[124], 2.)

    def test_overlap_control_bins(self):
        f = tape(1000)
        year = np.repeat([1999, 2001, 2015, 2016], 250)
        bins = np.arange(1000) % 9
        outside = np.arange(1000) % 2 == 0
        r = panel.forward(f, "quote", "native")
        control = panel.controls(r, bins, outside, year)
        eligible = (bins == bins[23]) & outside & np.isfinite(r["r5"])
        np.testing.assert_allclose(control["match_up5"][23], (r["r5"][eligible] > 0).mean())
        self.assertEqual(control["recent_match_n5"][23], np.sum(eligible & (year >= 2000)))
        self.assertFalse(control["same5"][746])
        early = (year <= 2015) & control["same5"]
        self.assertEqual(control["era_base_n5"][748], early.sum())

    def test_common_rotation_and_false_discovery(self):
        r = np.array([1., -1, 0, 1, -1, np.nan, 0., 1, -1, -1, np.nan])
        class Small(dict):
            meta = pd.DataFrame({"offset": [0, 6], "n": [6, 5]})
        x = Small(market=np.arange(len(r)), r2=r)
        shifts = np.arange(20)
        actual = guard.rotations(x, ("B", 1, 2), (np.array([0, 6]), np.array([3, 9])), shifts)
        expected = []
        for d in shifts:
            y = (r[:5] > 0).astype(float)
            z = (r[6:10] > 0).astype(float)
            expected.append(.5*(y[d%5]-y[(d+3)%5]+z[d%4]-z[(d+3)%4]))
        np.testing.assert_allclose(actual, expected, atol=1.e-12)
        np.testing.assert_allclose(guard.bh([.004, .02, .75]), [.012, .03, .75])

    def test_month_and_signed_payoff(self):
        w = headline.month_weights(np.array([12, 12, 12, 13]))
        self.assertAlmostEqual(w.sum(), 2.)
        out = headline.dist(np.array([1., -1., -3., 2.]), w, "_x")
        self.assertAlmostEqual(out["worst_tenth_mean_x"], -3.)
        self.assertAlmostEqual(out["mean_x"], .5)
        self.assertEqual(durations.eff(np.array([12, 12, 13]))[0], 2)
        self.assertAlmostEqual(durations.eff(np.array([12, 12, 13]))[1], 1.8)


if __name__ == "__main__":
    unittest.main()
