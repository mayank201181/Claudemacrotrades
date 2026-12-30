"""Synthetic checks for the reusable release engine. No network or project data."""
import unittest

import numpy as np
import pandas as pd

from lean_engine import (Rule, benjamini_hochberg, evaluate, metrics, prior, run_spec,
                         seasonal, walk, z)


class EngineTest(unittest.TestCase):
    def setUp(self):
        n = 84
        dt = pd.date_range("2015-01-01", periods=n, freq="MS", tz="UTC") + pd.Timedelta(days=20)
        i = np.arange(n)
        error = np.resize([-1., 0., 1., -2., 2., 1., -1.], n)
        self.y = pd.DataFrame(dict(release="r", period=dt.strftime("%Y-%m"),
                                   time_utc=dt, actual=100+error, consensus=100.))
        self.x = pd.DataFrame(dict(series="a", period=self.y.period, time_utc=dt-pd.Timedelta(days=5),
                                   actual=100+2*error+.1*i, consensus=100.))
        self.cut = dt[-1] - pd.Timedelta(days=1)
        self.a = Rule("model", "direct", ("a",))

    def panel(self, rule=None, y=None, x=None, **kwargs):
        return walk(self.y if y is None else y, self.x if x is None else x,
                    [rule or self.a], as_of=self.cut, **kwargs)

    def test_past_only_window_gap_and_clip(self):
        s = pd.Series([1., 2., np.nan, 3., 4., 5., 6., 1000.])
        self.assertAlmostEqual(prior(s,"mean").iloc[-1], 3.5)
        self.assertAlmostEqual(prior(s,"std").iloc[-1], np.std(np.arange(1,7), ddof=1))
        self.assertTrue(np.isnan(prior(s,"mean").iloc[-2]))
        self.assertEqual(z(s,60).iloc[-1], 3)

    def test_future_cannot_change_past_or_same_date_call(self):
        p, _ = self.panel()
        y, x = self.y.copy(), self.x.copy()
        y.loc[44:, "actual"] = 10000.
        x.loc[45:, "actual"] = -10000.
        q, _ = self.panel(y=y, x=x)
        cols = ["rule_sd","raw","lean","correction","ready","p","prior_calls","sd","base"]
        mask = p.time_utc <= y.loc[44,"time_utc"]
        pd.testing.assert_frame_equal(p.loc[mask,cols], q.loc[mask,cols])
        self.assertTrue(p[p.time_utc>self.cut].actual.isna().all())

    def test_availability_and_vintages(self):
        x = self.x.copy()
        x.loc[30,"time_utc"] = self.y.loc[30,"time_utc"]  # simultaneous
        x.loc[31,"time_utc"] = self.y.loc[31,"time_utc"] - pd.Timedelta(hours=96)
        x.loc[32,"time_utc"] = self.y.loc[32,"time_utc"] - pd.Timedelta(hours=96,seconds=1)
        x.loc[83,"time_utc"] = self.cut + pd.Timedelta(seconds=1)
        newer = x.iloc[[33]].copy()
        newer["time_utc"] += pd.Timedelta(minutes=10)
        newer["actual"] = 118.
        p, l = self.panel(rule=Rule("model","direct",("a",),lead_hours=96),
                          x=pd.concat([x,newer], ignore_index=True))
        self.assertTrue(p.loc[[30,31,83],"raw"].isna().all())
        self.assertEqual(p.loc[32,"components"], 1)
        self.assertEqual(p.loc[33,"raw"], 4.5)
        self.assertTrue(((l.time_utc_target-l.time_utc)>pd.Timedelta(hours=96)).all())
        self.assertFalse((l.time_utc > self.cut).any())
        with self.assertRaises(ValueError):
            self.panel(x=pd.concat([x,x.iloc[[5]]], ignore_index=True))

    def test_quorum_and_sign(self):
        b = self.x.assign(series="b").drop(index=51)
        x = pd.concat([self.x,b], ignore_index=True)
        pos, _ = self.panel(rule=Rule("model","surprise",("a","b"),minimum=2), x=x)
        neg, _ = self.panel(rule=Rule("model","surprise",("a","b"),minimum=2,sign=-1), x=x)
        self.assertFalse(pos.loc[51, "ready"])
        self.assertEqual(pos.loc[52,"components"],2)
        signal = pos.model.eq("model")
        pd.testing.assert_series_equal(pos.lean[signal], -neg.lean[signal])
        pd.testing.assert_series_equal(pos.lean[~signal], neg.lean[~signal])
        self.assertGreater(pos.lean[signal].abs().sum(), 0)

    def test_exact_threshold_is_silent(self):
        # Last 60 values contain 59 zeros and one nonzero correction. Force
        # the prospective value to exactly half the computed historical SD.
        x = self.x.copy()
        x["actual"] = 100.
        x.loc[80, "actual"] = 104.
        p, _ = self.panel(x=x)
        width = p.loc[83,"rule_sd"] / 2
        y = self.y.copy()
        y.loc[83,"consensus"] = 0.
        for ratio, expected in [(1.,0), (1.000001,1),(-1.,0),(-1.000001,-1)]:
            x.loc[83,"actual"] = 4 * width * ratio
            q, _ = self.panel(y=y, x=x)
            self.assertTrue(q.loc[83,"ready"])
            self.assertEqual(q.loc[83,"lean"], expected)
            if not expected:
                self.assertEqual(q.loc[83,"correction"], 0.)
                self.assertTrue(np.isnan(q.loc[83,"p"]))

    def test_holes_and_season(self):
        p, _ = self.panel(y=self.y.drop(41))
        broken = p[p.period.eq(self.y.loc[42, "period"]) & p.model.eq("repeat")]
        self.assertFalse(broken.ready.item())
        vec = pd.Series([1., 3., 5., 9., 18., 777.])
        m = pd.Series([1,2,1,2,1,2])
        known = seasonal(vec,m,pd.Series([False]+[True]*5))
        self.assertTrue(np.isnan(known[3]))
        self.assertEqual(known[5],21.)
        selected, _ = self.panel(exclude=(2020,2021))
        self.assertFalse(selected.year.isin([2020,2021]).any())

    def test_week_and_holiday_boundaries(self):
        y = self.y.iloc[:4].copy()
        y["period"] = ["2019-12-21","2019-12-28","2020-01-04","2020-12-26"]
        y["time_utc"] = pd.to_datetime(["2019-12-26","2020-01-02","2020-01-09","2020-12-31"],utc=True)
        p, _ = self.panel(y=y,rule=Rule("w","season"),weekly=True)
        self.assertEqual(p.season.tolist()[:4],[1,0,51,0])
        self.assertEqual(p.holiday.tolist()[:4],[True,True,False,True])

    def test_probability_and_ties(self):
        p, _ = self.panel()
        a = p[p.model.eq("model") & p.lean.ne(0)]
        for r in a.itertuples():
            prior_rows = a[a.time_utc.lt(r.time_utc) & a.lean.eq(r.lean) & a.actual.notna()]
            hits = (prior_rows.surprise*r.lean>0).sum()
            self.assertEqual(r.prior_calls,len(prior_rows))
            self.assertAlmostEqual(r.p,(hits+1)/(len(prior_rows)+2))
        g = a[a.actual.notna()]
        m = metrics(g)
        self.assertEqual(m["n"], m["hits"]+m["wrong"]+m["ties"])
        self.assertGreater(m["ties"],0)

    def test_fdr_and_determinism(self):
        np.testing.assert_allclose(benjamini_hochberg([.01,.2,.02,.8]),[.04, .8/3, .04, .8])
        with self.assertRaises(ValueError):
            benjamini_hochberg([np.nan,.1])
        spec = [{"release":"r","rules":[{"name":"direct","kind":"direct","inputs":["a"]}]}]
        p,l = run_spec(self.y,self.x,spec,self.cut)
        a = evaluate(p,draws=101)
        b = evaluate(p,draws=101)
        pd.testing.assert_frame_equal(a["placebo"], b["placebo"])
        self.assertTrue((a["placebo"].p_shuffle>=1/102).all())
        self.assertTrue((l.time_utc<l.time_utc_target).all())

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            self.panel(x=self.x.assign(time_utc=self.x.time_utc.dt.tz_localize(None)))
        with self.assertRaises(ValueError):
            self.panel(y=pd.concat([self.y,self.y.iloc[[1]]]))
        with self.assertRaises(ValueError):
            walk(self.y,self.x,[Rule(str(i),"season") for i in range(4)],as_of=self.cut)
        with self.assertRaises(ValueError):
            self.panel(rule=Rule("repeat","direct",("a",)))


if __name__ == "__main__":
    unittest.main()
