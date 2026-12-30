"""Synthetic regression checks. No public observations or fitted result fixtures."""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

from math import sqrt
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.special import ndtr

from book import Book
from events import first_exit, first_rows, neighbours, taken
from grid import match_weights, states
from inference import (DRAWS, LAGS, best_years, bh, compile_engine,
                       grade, mapping, rotate_grid, rotate_levels,
                       score_test, timing, weighted_rotations)
from inputs import (BASE, FX, N, SLOTS, WORK, build_features, costs, disjoint,
                    drift_fit, forward, prospective, study_window)
from law import HORIZONS, STRIKES, corridor, estimation_null, grid, sampled_touch, touch
from publication import ranking


def prices(n=450, day="2011-01-03", rates=False, seed=908):
    rng = np.random.default_rng(seed)
    close = 100+np.cumsum(rng.normal(0, .35, size=n))
    return pd.DataFrame(dict(close=close, open=close, high=close+.22, low=close-.13,
                             segment="test", clock="local" if rates else "NY17"),
                        index=pd.bdate_range(day, periods=n))


class Reference(unittest.TestCase):
    def test_continuous(self):
        for k in STRIKES:
            self.assertAlmostEqual(touch(k), 2*ndtr(-k), 13)
            self.assertLess(touch(k, -.4), touch(k))
            self.assertGreater(touch(k, .4), touch(k))
            self.assertGreater(estimation_null(k,21), estimation_null(k,60))
            self.assertGreater(estimation_null(k,60), touch(k))
            # Reflection series for two walls, independent of sine expansion.
            images = 1 - 4*sum((-1)**i * ndtr(-(2*i+1)*k) for i in range(30))
            self.assertAlmostEqual(corridor(k), images, 12)
            self.assertGreater(corridor(k), 1-2*touch(k)-1.e-12)

    def test_correction(self):
        for k in STRIKES:
            self.assertAlmostEqual(grid(k, 1), ndtr(-k), 10)
            self.assertAlmostEqual(grid(k, 1, True), 1-2*ndtr(-k), 10)
            for h in HORIZONS:
                self.assertTrue(ndtr(-k) < grid(k,h) < touch(k))
                self.assertGreater(grid(k,h,True), corridor(k))
                self.assertAlmostEqual(grid(k,h), grid(k,h,False,1.5), 9)
            self.assertAlmostEqual(sampled_touch(k,1,.2), ndtr(.2-k), 10)
        self.assertLess(grid(1.,21), grid(1.,504))
        self.assertLess(grid(1.,504), touch(1.))
        self.assertAlmostEqual(grid(1.,504), grid(1.,504,False,1.5), 9)

    def test_narrow_band_not_independent_sides(self):
        self.assertNotAlmostEqual(corridor(1.), (1-touch(1.))**2)


class CalendarTests(unittest.TestCase):
    def test_no_current_day_leak(self):
        a = prices()
        x = build_features("EURUSD", a, auxiliary=False)
        j = 309
        moves = np.diff(np.log(a.close.to_numpy()))
        self.assertAlmostEqual(x.z.iloc[j], moves[j-1] / (1.2533*np.abs(moves[j-22:j-1]).mean()))
        self.assertAlmostEqual(x.rv21.iloc[j], np.std(moves[j-21:j],ddof=1))
        self.assertAlmostEqual(x.rv_mid.iloc[j], x.rv21.iloc[j-252:j].median())
        b = a.copy()
        b.iloc[j+1:, :4] *= 7
        y = build_features("EURUSD", b, auxiliary=False)
        pd.testing.assert_frame_equal(x.iloc[:j+1], y.iloc[:j+1])

    def test_reset_and_floor(self):
        a = prices()
        a.iloc[:35, :4] = 101.
        a.loc[a.index[300]:, "segment"] = "new"
        x = build_features("USDCNH", a, auxiliary=False)
        self.assertEqual(x.rv21.iloc[25], .0005)
        self.assertEqual(x.day.iloc[25], .0005)
        self.assertTrue(x.rv21.iloc[300:321].isna().all())
        self.assertFalse(forward(x,5).valid.iloc[296])
        self.assertTrue(forward(x,5).valid.iloc[294])
        self.assertTrue(np.isnan(x.z.iloc[300]))

    def test_paths_and_clock(self):
        a = prices(400)
        a.iloc[252, a.columns.get_loc("high")] = 150.
        a.iloc[250, a.columns.get_loc("high")] = 180.
        a.iloc[253, a.columns.get_loc("clock")] = "NY12_last"
        x = build_features("EURUSD", a, auxiliary=False)
        f = forward(x,5)
        self.assertAlmostEqual(f.up.iloc[250], np.log(150/a.close.iloc[250]))
        self.assertAlmostEqual(f.terminal.iloc[250], np.log(a.close.iloc[255]/a.close.iloc[250]))
        self.assertFalse(study_window("EURUSD", f).valid.iloc[250])
        self.assertTrue(study_window("USDINR", f).valid.iloc[250])
        self.assertFalse(f.valid.iloc[-5:].any())
        self.assertTrue((np.diff(np.flatnonzero(disjoint(x,21))) == 21).all())

    def test_dates_split_and_missing(self):
        a = prices(170, "2018-10-01")
        a.iloc[21, a.columns.get_loc("high")] = np.nan
        x = build_features("USDJPY", a, auxiliary=False)
        self.assertFalse(forward(x,21).valid.iloc[0])
        self.assertTrue(forward(x,21,"close").valid.iloc[0])
        self.assertFalse(forward(x,5).valid.loc["2018-12-28"])
        self.assertTrue(forward(x,5).valid.loc["2019-01-02"])

    def test_bp(self):
        a = prices(200, rates=True)
        a.iloc[:, :4] -= 100
        x = build_features("DE10Y", a, auxiliary=False)
        self.assertAlmostEqual(forward(x,5).terminal.iloc[70], a.close.iloc[75]-a.close.iloc[70])
        self.assertAlmostEqual(x.rv60.iloc[75], np.std(np.diff(a.close.iloc[15:76]), ddof=1))
        self.assertEqual(BASE["US2Y"], "rv60")

    def test_announced_meeting_and_missing_calendar(self):
        d = pd.DatetimeIndex(["2018-12-21", "2019-01-02"])
        def known(cc):
            from inputs import DAYS
            v = np.full(len(DAYS), np.datetime64("2019-02-20"), dtype="datetime64[ns]")
            v[DAYS < pd.Timestamp("2019-01-01")] = np.datetime64("2018-12-28")
            return np.ones(len(v),bool), v
        with patch("inputs.known_policy", known):
            a,b = prospective("EURUSD", d, 10, np.ones(len(d),bool))
            np.testing.assert_array_equal(a, [1.,0.])
            np.testing.assert_array_equal(b, [1.,0.])
        _, policy = prospective("USDJPY", pd.DatetimeIndex(["2026-12-24"]), 21, np.array([True]))
        self.assertTrue(np.isnan(policy[0]))

    def test_drift_fit_not_reestimated_in_holdout(self):
        x = build_features("EURUSD", prices(1500,"2015-01-01"), auxiliary=False)
        x["carry"] = .02
        coeff = drift_fit(x, "rv21")
        z = x.copy()
        z.loc["2019-01-01":, "move"] = 100.
        np.testing.assert_allclose(drift_fit(z,"rv21"), coeff, equal_nan=True)
        self.assertAlmostEqual(coeff[-1,0], coeff[-2,0])
        self.assertTrue(np.isfinite(coeff[-1]).all())


class InferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compile_engine()

    def test_shifts_are_paired(self):
        self.assertTrue(np.array_equal(mapping()[0], np.arange(N)))
        self.assertEqual(mapping().shape, (DRAWS+1, N))
        for j in [1, 37, DRAWS]:
            self.assertTrue((mapping()[j]//SLOTS == np.arange(N)//SLOTS).all())
            self.assertTrue(np.array_equal(np.sort(mapping()[j]), np.arange(N)))
        g = np.random.default_rng(3)
        a, b = g.normal(size=(N,3)), g.normal(size=(N,2))
        cc = weighted_rotations(np.arange(N), a, b)
        for j in [0,1,311,DRAWS]:
            np.testing.assert_allclose(cc[:,:,j], a.T@b[mapping()[j]], atol=1.e-9)

    def test_raw_rotation(self):
        g = np.random.default_rng(5)
        p = g.normal(size=(N,3))
        width = g.uniform(.2, 1., N)
        valid = g.random(N) > .13
        phase = g.random(N) < .2
        carry = g.normal(scale=.05, size=N)
        z = rotate_grid(np.arange(N), p, valid, width, phase, phase, carry)
        for r in [0, 82, DRAWS]:
            for c in [0,1,3]:
                j = mapping()[r]
                mask = valid & valid[j]
                q = [np.ones(N,bool),phase,phase,np.abs(carry)>=.03][c]
                i = np.flatnonzero(mask & q)
                k = width[i]*1.5
                u, d, f = p[j[i]].T
                if c == 3:
                    u,d = np.where(carry[i]<0,d,u), np.where(carry[i]<0,u,d)
                    f = np.sign(carry[i])*f
                brute = [len(i),(u>=k).sum(),(d>=k).sum(),(f>k).sum(),
                         (-f>k).sum(),((u<k)&(d<k)).sum()]
                np.testing.assert_equal(z[r,c,2], brute)

    def test_level_rotate(self):
        g = np.random.default_rng(173)
        paths = g.normal(size=(N,15))
        d = np.arange(1,21)/40
        a,b = np.arange(20), np.arange(41,61)
        sim = rotate_levels(np.arange(N), paths,a,b,d)
        for r in [0,753]:
            for q, i in enumerate((a,b)):
                result = taken(paths, mapping()[r,i],d)
                self.assertEqual(sim[r,q,0], len(a))
                for col,key in enumerate(("break5","hold1","hold5","run5"),1):
                    self.assertEqual(sim[r,q,col], result[key].sum())

    def test_synthetic_integrated_cells(self):
        from grid import primary, peer_path, regime
        from events import levels, calm
        from current import snapshot
        x = build_features("USDINR", prices(975, "2017-01-02"), auxiliary=False)
        f = forward(x,21)
        bank = np.zeros((5, 4, N, 6), dtype=np.int16)
        r = regime(x)
        ok = r < 4
        for j,k in enumerate(STRIKES):
            bank[j,r[ok],x.slot.to_numpy()[ok]] = 2*peer_path("USDINR",x,f,21,k)[ok]
        b = Book("USDINR",x)
        primary(b,x,f,21,"rv21",bank)
        levels(b,x,forward(x,10),[],[])
        calm(b,x,f,[],[])
        rates=pd.DataFrame(b.rows)
        self.assertTrue(rates.id.is_unique)
        self.assertEqual(len(rates[rates.family=="touch"]),20)
        self.assertEqual(len(rates[rates.family=="finish"]),20)
        self.assertEqual(rates[rates.feature=="month"].state.nunique(),12)
        self.assertTrue(rates.p_joint.between(0,1).all())
        self.assertEqual(len(snapshot("USDINR",x)["windows"]["10"]["touch"]),4)

    def test_empty_secondary_scale_remains_in_family(self):
        from grid import primary
        x = build_features("TAIEX", prices(140, "2017-01-02"), auxiliary=False)
        f = forward(x, 21)
        bank = np.zeros((5, 4, N, 6), dtype=np.int16)
        b = Book("TAIEX", x)
        primary(b, x, f, 21, "blend", bank)
        rows = pd.DataFrame(b.rows)
        self.assertEqual(len(rows), 40)
        self.assertTrue(rows.n.eq(0).all())
        self.assertTrue(rows.p_joint.eq(1.).all())
        self.assertTrue(rows.p_shift.eq(1.).all())

    def test_step_up_cut_and_grade(self):
        np.testing.assert_allclose(bh([.03,.01,.2,.08]), [.06,.04,.2,.08*4/3])
        self.assertEqual(grade(.01,.2,.1,40,30,.1,.2,65,70)[0], "A")
        self.assertEqual(grade(.11,.2,.1,40,30,.1,.2,65,70)[0], "B")
        self.assertEqual(grade(.8,.2,.1,40,30,.1,-.2,65,70)[0], "C")
        self.assertEqual(grade(.01,.2,-.1,40,30,.1,.2,65,70)[0], "D")
        self.assertEqual(grade(.01,.2,.1,4,4,.1,.2,5,8)[0], "C")

    def test_misses_and_blocks(self):
        self.assertEqual(timing(np.ones(DRAWS+1))[0], 1.)
        p, _, n = score_test(np.zeros(900, int), np.ones(900))
        self.assertEqual((p, n), (1., 1))
        yr = np.arange(2000,2006)
        s = np.array([-5.,2.,3.,1.,-8.,1.])
        b, r = best_years(yr, s, np.ones(6), -1.)
        self.assertEqual(b, "2004/2000")
        self.assertEqual(r, 1.75)

    def test_matched_states(self):
        key = np.array([1,1,1,2,2,8])
        f = np.array([1,1,0,0,1,0],bool)
        a,b = match_weights(key,f,~f)
        np.testing.assert_equal(b, [0,0,2,1,0,0])
        self.assertEqual(a.sum(), b.sum())

    def test_ranking_blinded(self):
        trials = pd.DataFrame([dict(market="EURUSD",asset_class="FX",vol="rv21",h=h,k=k,
            side=side, family="touch", sample="overlap",id=str((h,k,side)), early_n=800,
            early_effect=h*.0001+k*.01,late_effect=np.nan,late_n=400)
            for h in (10,21) for k in (1,2) for side in ("up","down")])
        a, _ = ranking(trials, ["EURUSD"])
        trials["late_effect"] = -trials.early_effect**2
        trials["late_n"] = 0
        b, _ = ranking(trials, ["EURUSD"])
        self.assertListEqual(a.id.tolist(), b.id.tolist())


class Episodes(unittest.TestCase):
    def test_clock_restarts_on_strict_break(self):
        paths = np.zeros((2,15))
        paths[0,:4] = [.5,.4,.51,1.]
        paths[0,7], paths[0,12] = .9,.4
        paths[1,0] = .5
        v = taken(paths, np.array([0,1]), np.array([.5,.5]))
        self.assertEqual(v["day"][0],3)
        self.assertTrue(v["hold1"][0])
        self.assertTrue(v["back5"][0])
        self.assertFalse(v["break5"][1])

    def test_prior_controls(self):
        x = build_features("USDTWD", prices(1700,"2014-01-01"), auxiliary=False)
        i,j,k = neighbours(x, np.ones(len(x), bool), np.arange(350,1650,11), 10)
        self.assertTrue(((i-j) >= 10).all() and ((i-j)<=504).all())
        self.assertFalse(pd.Index(j).has_duplicates)
        self.assertTrue(((x.yr.iloc[i].values < 2019) == (x.yr.iloc[j].values < 2019)).all())
        self.assertTrue((np.abs(k[k>=0]-j[k>=0])>10).all())

    def test_ambiguous_exit(self):
        x = build_features("USDINR", prices(), auxiliary=False)
        x.loc[x.index[351], ["hi", "lo"]] = [8.,2.]
        _,y,side,signals = first_exit(x,21)
        self.assertTrue(y[350])
        self.assertEqual(side[350],0)
        self.assertTrue(np.isnan(signals["move_em"][350]))
        self.assertEqual(signals["tau"][350],1)


if __name__ == "__main__":
    unittest.main()
