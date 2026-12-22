"""Deterministic clock, inference, price sensitivity and output checks. No network."""
from itertools import combinations
from pathlib import Path
import os
import unittest

import numpy as np
import pandas as pd

from events import classify, complete, cost_sensitivity, spaced, stats, tape
from nulls import DRAWS, match_calendar, uniform_windows, upper_tail

HERE = Path(__file__).resolve().parent


class CrossChecks(unittest.TestCase):
    def test_boundaries_and_lag(self):
        # Prior at 4.99%, with the last 49 marks at 5.1%, and earlier marks at 4.6%.
        index = pd.bdate_range('2001-01-01', periods=225)
        y = pd.Series(np.r_[np.full(150, 4.6), np.full(49, 5.1), 4.99, 5., np.full(24, 5.)], index)
        y.iloc[[201, 212, 220]] = [5.04, 5.07, 4.94]
        x = tape(y, 0)
        r = x.iloc[200]
        self.assertTrue(r.eligible)
        self.assertEqual((r.level_bp, r.long12, r.long20), (500, -3, 10))
        self.assertEqual(x.iloc[201].level_bp, 0)
        self.assertEqual(r.entry, index[201])
        self.assertEqual(r.end20, index[220])
        self.assertAlmostEqual(y.iloc[150:200].mean() * 100, r.prior_ma50_bp)
        y.iloc[199] = 5.
        self.assertEqual(tape(y, 0).iloc[200].level_bp, 0)
        y.iloc[150:200] = 4.99
        self.assertFalse(tape(y, 0).iloc[200].eligible)

    def test_exit_day_and_open_exclusion(self):
        d = pd.DataFrame({'ix': [0, 19, 20, 21, 39, 40]})
        self.assertEqual(spaced(d, 20).ix.tolist(), [0, 20, 40])
        e = pd.read_csv(HERE / 'events.csv')
        now = e[e.grid == '10y round'].set_index('signal')
        self.assertEqual(now.loc['2026-12-21', 'blocked_by'], '2026-12-01')
        self.assertEqual(now.loc['2026-12-01', 'sample'], 'open')
        self.assertEqual(now.loc['2026-12-01', 'mark_n'], 14)
        self.assertTrue(np.isnan(now.loc['2026-12-01', 'long20']))
        self.assertEqual(len(complete(now)), 9)

    def test_overlap_and_ties(self):
        obs = pd.DataFrame({'entry': [1, 2, 4, 8], 'end20': [2, 4, 7, 10], 'long20': [2, -1, 0, 7]})
        stats1 = stats(obs, 20)
        self.assertEqual(stats1['clusters'], 2)
        self.assertAlmostEqual(stats1['t'], 0.8)
        self.assertAlmostEqual(stats1['hit'], .5)
        obs.entry = [1, 3, 5, 8]
        self.assertAlmostEqual(stats(obs, 20)['t'], obs.long20.mean()/obs.long20.sem())
        self.assertAlmostEqual(upper_tail(np.array([1., 2., 3.]), 2.), .75)

    def test_uniform_disjoint_null(self):
        # Confirm support exactly against brute force, with fixed-seed frequency bounds.
        ix = np.array([1, 3, 6, 21, 42])
        sampled = uniform_windows(ix, 2, np.random.default_rng(991).random((DRAWS, 4)))
        pairs, sizes = np.unique(np.sort(sampled, axis=1), axis=0, return_counts=True)
        choices = [(i, j) for i, j in combinations(range(5), 2) if ix[j]-ix[i] >= 20]
        np.testing.assert_array_equal(pairs, choices)
        self.assertLess(np.max(abs(sizes-DRAWS/len(choices))), 45)

    def test_disjoint_match_failure(self):
        target = pd.DataFrame({'mixed': True}, index=pd.to_datetime(['2020-01-06', '2021-01-05']))
        pool = pd.DataFrame({'mixed': True, 'ix': [1, 2]}, index=pd.to_datetime(['2019-01-07', '2019-01-08']))
        self.assertEqual(match_calendar(target, pool).shape, (2, 2, 1))
        pool.ix = [1, 21]
        self.assertEqual(match_calendar(target, pool).shape, (1, 2, 2))

    def test_dv01_and_spread(self):
        row = pd.DataFrame([dict(sample='fit', entry=pd.Timestamp('2020-03-01'),
                                 end12=pd.Timestamp('2020-03-14'), end20=pd.Timestamp('2020-03-29'),
                                 entry_bp=500., long12=0., long20=0.)])
        ff = pd.Series(4., index=pd.bdate_range('2020-02-28', '2020-04-01'))
        result = cost_sensitivity(row, ff).iloc[1]
        def pv(y):
            return sum(2.5/(1+y/2)**i for i in range(1,21)) + 100/(1+y/2)**20
        self.assertAlmostEqual(result.par_dv01_usd, (pv(.0499)-pv(.0501))/2, places=6)
        self.assertAlmostEqual(result.spread_bp * result.par_dv01_usd, 4.5/256)
        self.assertAlmostEqual(result.funding_bp * result.par_dv01_usd, 28*4/360)

    @unittest.skipUnless(os.getenv('I4_CACHE'), 'Set I4_CACHE to audit the actual data offline')
    def test_exact_tail_vs_shuffles(self):
        # Independent integer histogram DP. Count every possible nine-window sum
        # by ending date and compare its exact upper tail with the 1,000 draws.
        from inputs import acquire, h15_and_treasury
        cache = Path(os.environ['I4_CACHE'])
        y, _ = h15_and_treasury(cache, acquire(cache, True))
        e, b = classify(tape(y[10], 0))
        q = complete(e)
        v = b.long20.astype(int).to_numpy()
        half = len(q) * np.max(np.abs(v))
        counts = np.zeros((len(v)+1, len(q)+1, 2*half+1), dtype=np.int64)
        counts[:, 0, half] = 1
        last_allowed = np.searchsorted(b.ix, b.ix-20, side='right')
        for i, shift in enumerate(v):
            counts[i+1, 1:] = counts[i, 1:] + np.roll(counts[last_allowed[i], :-1], shift, axis=-1)
        hist = counts[-1, -1]
        self.assertEqual(hist.sum(), 9_503_759_337_737)
        exact = hist[half+int(q.long20.sum()):].sum()/hist.sum()
        self.assertAlmostEqual(exact, .1272, places=4)
        table = pd.read_csv(HERE / 'variants.csv')
        self.assertLess(abs(table.loc[table.role.eq('primary'), 'p_shuffled'].item()-exact), .01)

    def test_registered_families(self):
        v = pd.read_csv(HERE / 'variants.csv')
        self.assertTrue(v.variant.is_unique)
        self.assertEqual(v.p_shuffled.count(), 17)
        self.assertEqual(v.p_selected.count(), 16)
        self.assertEqual(v.role.eq('primary').sum(), 1)
        row = v[v.role == 'primary'].iloc[0]
        self.assertEqual(row.match_n, 8)
        self.assertTrue(np.isnan(row.p_matched))
        menu = v.dropna(subset=['p_selected'])
        self.assertTrue((menu.p_selected >= menu.p_shuffled).all())
        tail = v.loc[v.variant.eq('10y round / holdout / +20')].iloc[0]
        self.assertEqual((tail.n, tail.mean_bp, tail.match_n), (3, 24, 3))
        self.assertTrue(np.isnan(tail.p_selected))
        held = pd.read_csv(HERE / 'events.csv')
        held = held.loc[held.grid.eq('10y round') & held['sample'].eq('holdout')]
        self.assertEqual(held.long20.tolist(), [38, 26, 8])


if __name__ == '__main__':
    unittest.main()
