"""Offline FX clock and tape tests. Add --verify for local file digests."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlparse

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fx_bars as b
import fx_fetch as f
import fx_sources as s
from technicals.feeds import fx_closed


def candles(stamps):
    v = np.arange(len(stamps), dtype=float) + 1000
    return pd.DataFrame({'open': v, 'high': v + 1, 'low': v - 2, 'close': v + .5}, index=stamps)


def grid():
    return candles(pd.date_range('2024-03-10 21:00', periods=24, freq='h', tz='UTC'))


class TimeTests(unittest.TestCase):
    def test_sunday_and_dst(self):
        t = pd.DatetimeIndex(['2024-01-07 21:00', '2024-01-07 22:00',
                              '2024-03-10 20:00', '2024-03-10 21:00',
                              '2024-11-03 21:00', '2024-11-03 22:00'], tz='UTC')
        self.assertEqual(list(b.days(t).strftime('%F')),
                         ['2024-01-07', '2024-01-08', '2024-03-10', '2024-03-11',
                          '2024-11-03', '2024-11-04'])

    def test_monday_uses_no_previous_friday_or_next_hour(self):
        x = grid()
        x.loc[pd.Timestamp('2024-03-08 23:00', tz='UTC')] = [1, 2, 1, 2]
        x.loc[pd.Timestamp('2024-03-11 21:00', tz='UTC')] = [2, 3, 2, 3]
        m = b.ny_session('EURUSD', x, 'DukaH')
        self.assertEqual(len(m), 1)
        self.assertEqual(m.index[0], pd.Timestamp('2024-03-11'))
        row = m.iloc[0]
        self.assertEqual(row.clock, 'NY17')
        self.assertEqual((row.low, row.high, row.ll, row.hh), (998., 1024., 1000.5, 1023.5))

    def test_incomplete_grid_keeps_only_what_was_observed(self):
        h = grid()
        row = b.ny_session('EURUSD', h.iloc[:23], 'DukaH').iloc[0]
        self.assertEqual(row.clock, 'NY16_last')
        self.assertEqual(row.close, h.close.iloc[22])
        self.assertFalse(np.isnan(row.low))
        self.assertTrue(np.isnan(row.ll))
        x = b.ny_session('USDINR', h.iloc[-5:], 'YahooH').iloc[0]
        self.assertTrue(np.isnan(x.low) and np.isnan(x.high))
        self.assertEqual(x.close, h.close.iloc[-1])
        for symbol in f.METALS:
            metal = b.ny_session(symbol, h.iloc[1:], 'DukaH').iloc[0]
            self.assertEqual(metal.hh, h.close.iloc[-1])

    def test_duplicate_and_shifted_starts_fail(self):
        h = grid()
        for bad in [pd.concat([h, h.iloc[-1:]]), h.shift(5, freq='min')]:
            with self.assertRaises(ValueError):
                b.ny_session('EURUSD', bad, 'DukaH')

    def test_calendar_shift_preserves_missing_date(self):
        x = pd.Series(np.random.default_rng(12).normal(size=65))
        x.iloc[12] = np.nan
        r = s.corr_shift(x.shift(), x, np.ones(len(x), dtype=bool))
        self.assertAlmostEqual(r['r_prior'], 1.)
        self.assertEqual(r['n_prior'], 63)
        self.assertEqual(r['n_same'], 62)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.events = len(b.EVENTS)

    def tearDown(self):
        del b.EVENTS[self.events:]

    def test_proxy_includes_current_open_only(self):
        raw = candles(pd.bdate_range('2020-03-02', periods=6))
        now = raw.index[3]
        raw.at[now, 'open'] = raw.high.iloc[2] + 1.
        x = b.proxy_daily('USDTWD', raw)
        self.assertEqual(x.at[now, 'high'], raw.at[now, 'open'])
        self.assertEqual(x.at[now, 'low'], raw.low.iloc[2])
        self.assertEqual(x.at[now, 'close'], raw.at[now, 'open'])
        # Mutating any other current field or future record cannot move today's bar.
        raw.loc[now:, ['close', 'high', 'low']] *= 12.
        raw.loc[raw.index > now, 'open'] *= 2.
        y = b.proxy_daily('USDTWD', raw)
        pd.testing.assert_frame_equal(x.loc[:now], y.loc[:now])

    def test_proxy_does_not_bridge_rejected_dates(self):
        raw = candles(pd.DatetimeIndex(['2020-03-02', '2020-03-03', '2020-03-04',
                                        '2020-03-05', '2020-03-20']))
        rejected = pd.Series([False, True, False, False, False], index=raw.index)
        with patch.object(b, 'opening_check', return_value=rejected):
            x = b.proxy_daily('USDTWD', raw)
        self.assertNotIn(raw.index[1], x.index)
        self.assertTrue(x.high.isna().tolist() == [True, True, False, True])
        self.assertEqual(x.segment.tolist(), ['YahooD', 'YahooD1', 'YahooD1', 'YahooD2'])

    def test_ecb_reference_strictly_precedes_open(self):
        idx = pd.bdate_range('2020-03-06', periods=3)
        with patch.object(b, 'ecb', return_value=pd.Series([1., 2., 3.], index=idx)):
            actual = b.prior_reference('EURNOK', idx[1:])
        np.testing.assert_array_equal(actual.values, [1., 2.])

    def test_routes_cannot_validate_a_common_order_of_magnitude_error(self):
        idx = pd.bdate_range('2020-03-02', periods=3)
        opening = pd.Series([100., 105., 200.], index=idx)
        def feed(pair, hourly):
            return pd.DataFrame({'open': 1. if pair.endswith('USD') else opening}, index=idx)
        with patch.object(b, 'prior_reference', return_value=pd.Series(100., index=idx)), \
                patch.object(b, 'yahoo_raw', side_effect=feed):
            bad = b.opening_check('USDPHP', opening)
        self.assertEqual(bad.tolist(), [False, False, True])

    def test_isolated_wrong_scale_hour_cannot_survive_minute_support(self):
        h = grid().assign(flagged=False)
        bad = h.index[2]
        h.loc[bad, ['open', 'low', 'flagged']] = [1., 1., True]
        with patch.object(b, 'minute_check', side_effect=AssertionError('unneeded')):
            checked = b.scrutinise('EURJPY', h)
        self.assertNotIn(bad, checked.index)
        row = b.ny_session('EURJPY', checked, 'DukaH').iloc[0]
        self.assertTrue(np.isnan(row.high))
        self.assertTrue(np.isnan(row.hh))

    def test_confirmation_requires_distinct_minutes_inside_hour(self):
        h = grid().assign(flagged=False)
        ts = h.index[0]
        h.at[ts, 'low'] = 900.
        def candle(k):
            return [int(ts.timestamp() * 1000) + k * 60000, 1000., 1001., 925., 1000., 1.]
        for second, expected in [(0, False), (-1, False), (60, False), (59, True)]:
            with patch.object(f, 'chart', return_value=[candle(0), candle(second)]):
                ok, counts = b.minute_check('EURUSD', ts, h.iloc[0])
            self.assertEqual(ok, expected)
            self.assertEqual(counts[0][1], 2 if expected else 1)

    def test_archive_minute_needs_same_hour_support(self):
        m = candles(pd.date_range('2002-04-22 21:58', periods=3, freq='min', tz='UTC'))
        m.loc[m.index[[0, 2]], 'high'] = 1016.
        self.assertEqual(b.isolated_minutes(m).tolist(), [True, False, True])
        m.loc[m.index[1], 'high'] = 1010.
        self.assertEqual(b.isolated_minutes(m).tolist(), [False, False, True])


def verify():
    """Reopen every local file. No price rows or model outputs are emitted."""
    receipts = pd.read_csv(f.OUT / 'fx_receipts.csv')
    if receipts.url.duplicated().any():
        raise ValueError('Duplicate raw FX receipt')
    for row in receipts.itertuples():
        where = f.RAW / urlparse(row.url).hostname / sha256(row.url.encode()).hexdigest()
        if sha256(where.read_bytes()).hexdigest() != row.sha256:
            raise ValueError(f'FX raw receipt failed for {where.name}')
    sources = pd.read_csv(f.OUT / 'fx_sources.csv')
    if set(sources.symbol) != set(f.PAIRS):
        raise ValueError('FX inventory')
    for symbol, source in sources.groupby('symbol'):
        tables = []
        for directory, column in [('bars', 'symbol_file_sha256'), ('hours', 'symbol_grid_sha256')]:
            path = f.ROOT / directory / (symbol + '.csv')
            if set(source[column]) != {sha256(path.read_bytes()).hexdigest()}:
                raise ValueError(f'{symbol} {directory} digest')
            tables.append(pd.read_csv(path, index_col='date', parse_dates=['date']))
        x, h = tables
        h.index = pd.DatetimeIndex(h.index)
        if (x.index[-1] != b.END or x.index[0] < b.START or x.index.has_duplicates
                or not x.index.is_monotonic_increasing or (x.index.weekday > 4).any()
                or fx_closed(x.index).any() or not x.close.gt(0).all()
                or not np.isfinite(x.close).all() or x.high.notna().ne(x.low.notna()).any()
                or not b.terms(x.loc[x.high.notna(), b.OHLC]).all()
                or x.segment.str.startswith('YahooD').ne(x.clock.eq('LON00_proxy')).any()
                or (x.high / x.low > 2).any() or len(x) != source.n.sum()):
            raise ValueError(f'{symbol} daily integrity')
        paired = x.loc[h.index]
        if (h.index.has_duplicates or len(h) != source.n_hourly_grid.sum()
                or not paired.clock.eq('NY17').all() or not h.high.le(paired.high).all()
                or not h.low.ge(paired.low).all() or not paired.close.between(h.low, h.high).all()):
            raise ValueError(f'{symbol} hourly integrity')
        for name, day in [('USDCHF', '2015-01-15'), ('EURCHF', '2015-01-15'),
                          ('USDJPY', '2016-06-24'), ('GBPUSD', '2016-06-24'),
                          ('GBPUSD', '2016-10-07')]:
            if symbol == name and not np.isfinite(x.at[pd.Timestamp(day), 'low']):
                raise ValueError(f'{symbol} verified shock was lost')
    print(f'Verified {len(receipts)} raw downloads and {2 * len(f.PAIRS)} normalized files.')


if __name__ == '__main__':
    if '--verify' in sys.argv:
        sys.argv.remove('--verify')
        verify()
    unittest.main()
