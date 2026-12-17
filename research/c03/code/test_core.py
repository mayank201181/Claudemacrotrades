"""Synthetic cases and source-agnostic safety checks. Does not load the observed panel."""
from datetime import UTC, datetime, timedelta
import unittest
import numpy as np

from c03io import when
from design import DRAWS, REGIMES, cells, registered
from engine import Events, Window, cell_rows, apply_tests
from ledger import add_scales, diff, is_pre
from state import States, Series, EMPTY, DAY, sec
from statistics_c03 import bh, drift, fit, label, estimate
from windows import BOUND, labels


class Protocol(unittest.TestCase):
    def test_grid(self):
        m = registered()
        keys = [r[:4] for r in cells()]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sum(k[2] == "DRIFT_1_5" for k in keys), m["drift_family"])

    def test_preclocks(self):
        r = dict(capture_utc="2020-01-01T01:00:00.001Z", commit_utc="2020-01-01T01:00:00Z",
                 repo_created_utc="2019-11-01T00:00:00Z", actual_field="blank",
                 release_utc="2020-01-08T01:00:00Z")
        self.assertTrue(is_pre(r))
        for key, value in (("actual_field", "present"), ("commit_utc", r["release_utc"]),
                           ("repo_created_utc", r["release_utc"]),
                           ("capture_utc", "2020-01-01T00:59:59Z"),
                           ("capture_utc", "2020-01-01T01:00:01Z")):
            self.assertFalse(is_pre({**r, key: value}))
        with self.assertRaises(ValueError):
            when("2025-01-01T00:00:00")

    def test_scale_and_zero_variance(self):
        rows = [dict(event="US_CORE_CPI", release_utc=(datetime(2012, 1, 1, tzinfo=UTC)
                     + timedelta(days=90*i)).isoformat(),
                     surprise=(-1)**i*.1 if i < 9 else 99., timing="retrospective" if i%2 else "pre_release")
                for i in range(10)]
        add_scales(rows)
        self.assertIsNone(rows[7]["sd_3y"])
        self.assertIsNone(rows[9]["pre_z"])
        self.assertAlmostEqual(rows[8]["sd_3y"], np.sqrt(.08/7))
        self.assertLess(rows[9]["sd_3y"], .2)
        # Discard an observation older than three calendar years.
        rows.append(dict(event="US_CORE_CPI", release_utc="2015-01-02T00:00:00Z",
                         surprise=9, timing="retrospective"))
        add_scales(rows)
        self.assertEqual(rows[-1]["scale_n"], 9)
        for r in rows:
            r["surprise"] = 0
        add_scales(rows)
        self.assertEqual(rows[-1]["sd_3y"], 0.)
        self.assertIsNone(rows[-1]["z"])
        self.assertEqual(diff("US_FED", "4.25", "4.00"), 25)
        self.assertEqual(diff("US_CPI", "0.3", "0.2"), .1)
        self.assertIsNone(diff("US_NFP", "10", ""))

    def test_start_and_observation(self):
        d = sec("2020-02-28T17:00:00Z")
        p = Series.make([(d-DAY, 2.), (d, 2.1), (d+3*DAY, 2.3), (d+4*DAY, 2.27), (d+12*DAY, 2.8)])
        w = Window(p, "US_2Y", np.array([d-1,d,d+1,d+4*DAY+1,d-DAY-1]))
        np.testing.assert_allclose(w.moves["D0"], [10.,30.,20.,np.nan,np.nan], atol=1e-10)
        np.testing.assert_allclose(w.moves["D1"], [30.,27.,17.,np.nan,np.nan], atol=1e-10)
        self.assertTrue(np.isnan(w.moves["D5"]).all())
        self.assertTrue(np.isnan(Window(EMPTY, "VIX", np.array([d])).moves["D0"][0]))

    def test_straddling_gap(self):
        d = sec("2019-01-06T00:00:00Z")
        p = Series.make([(d - 5*DAY, 2.), (d + 5*DAY, 2.1)])
        self.assertTrue(np.isnan(Window(p, "US_2Y", np.array([d])).moves["D0"][0]))

    def test_holidays_and_log_additivity(self):
        d = sec("2019-12-18T08:00:00Z")
        times = np.array([d+3600])
        p = Series.make([(d+i*DAY, 100.*np.exp(i*.0003)) for i in range(23)])
        w = Window(p, "GB_FX", times)
        for c, x in (("D0", .03), ("D1", .06), ("D5", .18), ("D20", .63), ("DRIFT_1_5", .15)):
            self.assertAlmostEqual(w.moves[c][0], x)
        self.assertAlmostEqual(w.aligned[0], .15)
        w = Window(Series.make([(d+i*DAY, 50.-i) for i in range(23)]), "VIX", times)
        self.assertEqual(w.moves["DRIFT_1_5"][0], -5)
        self.assertEqual(w.aligned[0], 5.)

    def test_policy_known_yesterday_and_vix(self):
        d = sec("2023-03-01T00:00:00Z")
        rates = Series.make([(d-DAY*j-3600, 1 if j>1 else 1.25) for j in range(190)] + [(d+1, .5)])
        vix = Series.make([(d-DAY*j, 24 if j == 0 else 17) for j in range(253)])
        s = States({"GB_POLICY": rates, "VIX": vix})
        a = s.snapshot("GB", d)
        self.assertEqual((a["policy"],a["vix_regime"]), ("hiking", "vix_low"))
        self.assertEqual(s.snapshot("GB", d+10)["policy"], "hiking")
        self.assertEqual(s.snapshot("GB", d+10)["vix_regime"], "vix_high")
        self.assertEqual(s.snapshot("GB", d+DAY)["policy"], "cutting")
        self.assertEqual(s.snapshot("GB", d+15*DAY)["policy"], "")
        self.assertEqual(s.snapshot("GB", d+8*DAY)["vix_regime"], "")
        self.assertEqual(s.snapshot("GB", d-2*DAY)["vix_regime"], "")

    def test_mask_split(self):
        days = np.array([sec("2019-12-31T00:00:00Z"), sec("2020-01-01T00:00:00Z"),
                         sec("2023-12-15T00:00:00Z")])
        m = labels(days, np.array([1,-1,9]), np.array([0,1,1]))
        self.assertEqual(set(m), set(REGIMES))
        self.assertEqual(m["hiking_vix_low"].tolist(), [True,False,False])
        self.assertEqual(m["2020_2026"].tolist(), [False,True,True])
        self.assertEqual(m["last_3y"].tolist(), [False,False,True])
        t = [BOUND-8*DAY, BOUND-2*DAY, BOUND+DAY]
        r = [dict(country="US", timing="pre_release", surprise=1, z=1, pre_z=1,
                  release_utc=datetime.fromtimestamp(x, UTC).isoformat()) for x in t]
        e = Events(r, States({}))
        w = Window(Series.make([(BOUND+i*DAY+10, 100.+i) for i in range(-10,20)]), "VIX", e.t)
        self.assertEqual(e.drift_mask(w, "is").tolist(), [True,False,False])
        self.assertEqual(e.drift_mask(w, "oos").tolist(), [False,False,True])

    def test_fit_and_units(self):
        x = np.arange(-5., 6.)
        y = 1. - 4*x
        t = (x * 32).astype(int)
        result = estimate(t, .1*x, x, y, x!=99, x==1, .1)
        self.assertAlmostEqual(result["slope_1sd"], -4)
        self.assertAlmostEqual(result["slope_step"], -4)
        self.assertAlmostEqual(result["r2"], 1)
        self.assertTrue(np.isnan(result["t_hac"]))
        self.assertEqual(result["n_at_consensus"], 1)
        self.assertEqual(result["hit_rate"], 1.)
        self.assertEqual(result["same_sign_share"], 0.)
        self.assertEqual(result["slope_pos_1sd"], -4.)
        self.assertTrue(np.isnan(fit(t,x*0+1,y)[0]))

    def test_bh_includes_empty(self):
        p = [.01, .04, np.nan, .05, 1., .25]
        np.testing.assert_allclose(bh(p), [.06,.1,np.nan,.1,1.,.375])

    def test_decision_logic(self):
        dev = dict(aligned_mean=-.25,p=.07)
        out = dict(aligned_mean=-.1,p=.06,q=.09,matched_n=9,matched_share=.9,matched_mean=-.1,placebo_p=.04)
        self.assertEqual(label(dev,out), ("TRADABLE DRIFT",1,1))
        for k,v in (("q",.1),("matched_share",.79),("matched_mean",.01),
                    ("matched_n",7),("placebo_p",.05)):
            self.assertEqual(label(dev,{**out,k:v})[0],"WATCH")
        self.assertEqual(label(dev,{**out,"aligned_mean":.1})[0],"NONE")
        test = drift(np.arange(8)*30, np.arange(1.,9.), np.ones(8,bool),
                     np.zeros((8,DRAWS)),np.ones(8),direction=-1)
        self.assertEqual(test["placebo_p"],1.)

    def test_random_controls(self):
        base = sec("2018-01-01T00:00:00Z")
        p = Series.make([(base + i*DAY,20.+np.sin(i*.25)) for i in range(365)])
        t = np.array([base+i*DAY-1200 for i in (23,35,88,127,215)])
        w = Window(p, "VIX", t)
        v = np.full(len(t),9)
        a = w.controls("US_CPI", np.ones(len(t),bool), States({}),v,v,"is")
        b = w.controls("US_CPI", np.ones(len(t),bool), States({}),v,v,"is")
        np.testing.assert_array_equal(a[0],b[0])
        self.assertTrue(np.all(a[1]>=47))
        self.assertTrue(np.isfinite(a[0]).all())
        self.assertTrue(np.isnan(w.controls("US_CPI", np.ones(len(t),bool), States({}),v,v,"oos")[0]).all())


if __name__ == "__main__":
    unittest.main()
