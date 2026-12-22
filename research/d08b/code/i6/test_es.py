"""Offline unit and evidence checks. No publication or HTTP requests."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from confirm import CASES, DRAWS, controls, describe, draw_population, eligibility, tail
from load_es import HERE, bound_bp, break_even_bp, state


class Estimation(unittest.TestCase):
    def test_symmetric_debit_and_bounds(self):
        # Directly combine the four legs independently of the clip implementation.
        expiry = np.linspace(89.5, 110.5, 301)
        debit = (np.maximum(expiry - 100, 0) + np.maximum(100 - expiry, 0)
                 - np.maximum(expiry - 102, 0) - np.maximum(98 - expiry, 0))
        np.testing.assert_allclose(break_even_bp(100, expiry), 100 * debit)
        entries = np.linspace(96, 104, 1601)
        for mark in (90, 95, 97, 101.5, 105, 110):
            observed = break_even_bp(entries, mark)
            np.testing.assert_allclose(bound_bp(96, 104, mark), (observed.min(), observed.max()))

    def test_volatility_lag_and_strict_threshold(self):
        x = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(8).normal(0, .01, 273))))
        z = state(x)
        self.assertTrue(z.ratio.iloc[:-1].isna().all())
        self.assertAlmostEqual(z.ratio.iat[-1], z.rv20.iat[-1] / z.rv20.iloc[:-1].median())
        x.iloc[-1] *= 1.01
        self.assertEqual(state(x).prior_median.iat[-1], z.prior_median.iat[-1])
        self.assertFalse(eligibility(1.0, 'high'))
        self.assertTrue(eligibility(1.0, 'low'))

    def test_window_controls(self):
        grid = pd.bdate_range('2016-01-01', '2025-12-31')
        returns = np.random.default_rng(2).normal(0, .01, len(grid))
        x = pd.DataFrame({'close': np.exp(np.cumsum(returns))}, index=grid)
        g = controls('ES high', x, grid, 5)
        self.assertTrue(g.ratio.gt(1).all())
        self.assertTrue((g.entry.dt.year == g.expiry.dt.year).all())
        self.assertFalse(((g.expiry.dt.month == 12) & (g.expiry.dt.day >= 24)).any())
        self.assertTrue((grid.get_indexer(g.expiry) - grid.get_indexer(g.entry) == 4).all())
        self.assertTrue((g.signal < g.entry).all())
        test = g.loc[g.entry.dt.month == 12].groupby(g.index[g.index.month == 12].year).head(1)
        events = test.assign(variant='ES high', year=test.entry.dt.year, sessions=5)
        a, b, cells = draw_population(events, {5: g}, 'full')
        self.assertEqual((len(a), len(b)), (DRAWS, DRAWS))
        for s, e in zip(cells, events.itertuples()):
            expected = g[(g.index.month == 12) & (g.index.weekday == e.entry.weekday()) &
                         g.above50.eq(e.above50)]
            self.assertEqual(len(expected), s['matched_candidates'])

    def test_inclusive_p_and_disjoint_t(self):
        null = np.ones(DRAWS)
        self.assertEqual(tail(null, 1), (1.0, 0.0))
        self.assertEqual(tail(null, 2), (1 / 1001, 100.0))
        x = pd.DataFrame(dict(year=[1, 2, 3], entry=[0, 3, 7], expiry=[1, 5, 9], be_bp=[1, 2, 3]))
        self.assertAlmostEqual(describe(x, 'A', 'all')['t_cost'], 2 * 3**.5)
        x.loc[1, 'entry'] = 1
        with self.assertRaises(AssertionError):
            describe(x, 'A', 'all')


class Evidence(unittest.TestCase):
    def test_proxy_payoff_and_clock(self):
        ledger = pd.read_csv(HERE / 'events.csv')
        x = ledger[ledger.variant.eq('ES high') & ledger.status.eq('eligible')]
        digest = json.loads((HERE / 'summary.json').read_text())
        self.assertEqual((len(x), digest['n'], digest['grade']), (9, 9, 'C'))
        self.assertEqual(x[x['sample'].eq('holdout')].year.tolist(), [2018, 2021, 2024])
        self.assertTrue((x.expiry.shift().dropna().to_numpy() < x.entry.iloc[1:].to_numpy()).all())
        np.testing.assert_allclose(x.be_bp, np.minimum(abs(x.terminal_bp), 200))
        self.assertTrue(x.be_bp.between(x.range_min_bp, x.range_max_bp).all())
        timing = pd.read_csv(HERE / 'timing.csv').set_index('year')
        held = timing.loc[[2018, 2021, 2024]]
        self.assertEqual(held.bar_min_bp.eq(200).sum(), 2)
        self.assertEqual(held.bar_max_bp.lt(200).sum(), 1)
        np.testing.assert_allclose([held.bar_min_bp.mean(), held.bar_max_bp.mean()],
                                   [140.1758, 146.6934], atol=.0001)
        self.assertTrue((pd.read_csv(HERE / 'march_coverage.csv').marks_available < 273).all())
        current = pd.read_csv(HERE / 'current.csv').set_index('asset')
        self.assertTrue((current.rv_floor > current.median_ceiling).all())
        self.assertNotEqual(current.at['ESH27', 'rv20'], current.at['ES', 'rv20'])
        scale = current.at['ESH27', 'close'] / 10000
        low, high = held.bar_min_bp.mean() * scale, held.bar_max_bp.mean() * scale
        self.assertEqual((round(low), round(high)), (104, 109))
        self.assertLess(high, scale * 200)

    def test_registered_family(self):
        reg = pd.read_csv(HERE / 'variants.csv')
        tests = reg[reg.role.isin(['primary', 'test'])]
        self.assertEqual(set(tests[tests.era.eq('full')].variant), set(CASES))
        self.assertEqual(tests.groupby('era').size().to_dict(), {'full': 7, 'holdout': 7, 'pre': 4})
        self.assertTrue(tests.variant.is_unique)
        self.assertEqual(reg[reg.role.eq('primary')].variant.to_list(), ['ES high'])
        self.assertTrue(reg[reg.role.eq('unavailable')].n.eq(0).all())
        actual = pd.read_csv(HERE / 'nulls.csv')
        for name in ['p_shuffled', 'p_matched', 'p_selected']:
            np.testing.assert_allclose(actual[name], tests[name], atol=1e-9)
            self.assertTrue(actual[name].between(1 / (DRAWS + 1), 1).all())
            counts = actual[name] * (DRAWS + 1)
            np.testing.assert_allclose(counts, counts.round(), atol=1e-6)
        self.assertTrue((actual.p_selected >= actual.p_shuffled).all())
        support = pd.read_csv(HERE / 'support.csv')
        self.assertTrue(support.matched_candidates.ge(1).all())
        self.assertTrue(support.shuffled_candidates.ge(1).all())


if __name__ == '__main__':
    unittest.main()
