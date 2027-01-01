"""Synthetic C23 source checks. No network, repository data or scratch files."""
import unittest
from unittest.mock import patch

import pandas as pd

import source_segments as segments
import sources
from source_checks import cross_parity


def hours(day, count=24):
    start = pd.Timestamp(day) - pd.Timedelta(hours=7)
    stamps = pd.date_range(start, periods=count, freq='h', tz=sources.NY).tz_convert('UTC')
    return pd.DataFrame(dict(open=100., low=99.8, high=100.2, close=100.), index=stamps)


def frame(values, start='2024-06-03', basis='DukaNY'):
    days = pd.bdate_range(start, periods=len(values))
    c = pd.Series(values, index=days, dtype=float)
    return pd.DataFrame(dict(close=c, high=c*1.001, low=c*.999, clock='FX', segment=basis))


class MoveBasisTests(unittest.TestCase):
    def test_metal_primary_keeps_overnight_move(self):
        x = pd.DataFrame(dict(close=[100., 95., 96.], value=[95., 95., 96.]))
        for market in ('GOLD_FUT', 'SILVER_FUT', 'COPPER'):
            corrected = sources.move_basis(market, x.copy())
            self.assertEqual(corrected.value.diff().iloc[1:].tolist(), [-5., 1.])
            self.assertTrue(corrected.value_adjusted.equals(x.value))
            self.assertTrue(corrected.close.equals(x.close))
        for market in ('BRENT', 'WTI', 'NATGAS', 'XAUUSD', 'GLD'):
            pd.testing.assert_frame_equal(sources.move_basis(market, x.copy()), x)


class ClockTests(unittest.TestCase):
    def test_new_york_week_and_dst(self):
        # Friday 16:00 is UTC 20:00. Following Monday 16:00 is UTC 21:00.
        friday = hours('2024-11-01')
        monday = hours('2024-11-04')
        self.assertEqual((friday.index[-1].hour, monday.index[-1].hour), (20, 21))
        monday.iloc[0, monday.columns.get_loc('low')] = 99.
        complete = sources.session_bars(pd.concat([monday, friday]), 'EURUSD')
        self.assertEqual(list(complete.index.strftime('%Y-%m-%d')), ['2024-11-01', '2024-11-04'])
        self.assertEqual(complete.low.tolist(), [99.8, 99.])

    def test_no_partial_currency_close_or_duplicate_hour(self):
        block = hours('2024-02-15')
        self.assertTrue(sources.session_bars(block.iloc[:-1], 'EURUSD').empty)
        partial = pd.concat([block.iloc[1:], block.tail(1)])
        day = sources.session_bars(partial, 'EURUSD')
        self.assertEqual(len(day), 1)
        self.assertTrue(day.high.isna().all() and day.low.isna().all())

    def test_christmas_and_cutoff(self):
        for day in ('2024-12-25', '2025-01-01', '2026-12-28'):
            self.assertTrue(sources.session_bars(hours(day), 'EURUSD').empty)

    def test_metal_early_close(self):
        day = sources.session_bars(hours('2024-12-24', 21), 'XAGUSD')
        self.assertEqual(day.clock.tolist(), ['US'])
        self.assertTrue(day.high.notna().all())
        self.assertTrue(sources.session_bars(hours('2024-12-24', 17), 'XAGUSD').empty)

    def test_quarantine_isolated_wick_only(self):
        for field, price in [('high', 103.), ('low', 97.)]:
            block = hours('2024-05-07')
            block.iloc[3, block.columns.get_loc(field)] = price
            day = sources.session_bars(block, 'USDJPY')
            self.assertTrue(day.high.isna().all() and day.low.isna().all())
            self.assertEqual(day.close.tolist(), [100.])


class SourceTests(unittest.TestCase):
    def test_monotone_handoff_and_no_backfill(self):
        a = frame([100, 100, 100, 100], basis='FedNoon')
        b = frame([106, 100.2, 100.1], start='2024-06-04')
        with patch.dict(segments.OVERLAP, clear=True):
            result = sources.prefix(a, b, 'EXAMPLE')
            self.assertEqual(result.segment.tolist(), ['FedNoon']*2 + ['DukaNY']*2)
            self.assertEqual(segments.OVERLAP['EXAMPLE', 'FedNoon', 'DukaNY']['overlap_n'], 3)
            with self.assertRaisesRegex(ValueError, 'No common day'):
                sources.prefix(a, b.assign(close=150), 'EXAMPLE')
            with self.assertRaisesRegex(ValueError, 'No overlap'):
                sources.prefix(a, frame([102], '2024-06-17'), 'EXAMPLE')

    def test_repeated_segment_rejected(self):
        x = frame([1, 1, 1]).assign(segment=['ECB', 'DukaNY', 'ECB'])
        with self.assertRaisesRegex(ValueError, 'Repeated'):
            segments.report('X', x, 'test')

    def test_corroboration_needs_three_distinct_routes(self):
        data = {'USDJPY': frame([100, 90, 100]), 'EURUSD': frame([2]*3),
                'AUDUSD': frame([.5]*3), 'GBPUSD': frame([1]*3),
                'EURJPY': frame([200]*3), 'AUDJPY': frame([50]*3)}
        self.assertFalse(sources.corroborate_dollars(data))
        data['GBPJPY'] = frame([100]*3)
        self.assertEqual(set(sources.corroborate_dollars(data)), {'USDJPY'})
        self.assertEqual(data['USDJPY'].close.tolist(), [100]*3)
        self.assertTrue(data['USDJPY'].high.isna().iloc[1])

    def test_synchronized_currency_division(self):
        prices = {'EURUSD': frame([2]*3), 'USDJPY': frame([50]*3), 'EURJPY': frame([100]*3)}
        prices['USDJPY'] = prices['USDJPY'].iloc[:2]
        cross, ids = sources.ny_legs('EURJPY', prices)
        self.assertEqual(ids, ['EURUSD', 'USDJPY'])
        self.assertEqual(cross.tolist(), [100, 100])
        prices['USDJPY'] = prices['USDJPY'].assign(segment=['ECB', 'DukaNY'])
        self.assertEqual(cross_parity('EURJPY', prices).tolist(), [0.])

    def test_flat_reference_and_outage_trim(self):
        x = frame([2]*60 + [2.01, 2.03])
        y, notes = sources.stable_history(x, 'USDMYR', {'MYR': x.close})
        self.assertEqual(len(y), 2)
        self.assertTrue(notes)
        z = pd.concat([x, frame([3, 4], start='2025-06-03')])
        self.assertEqual(sources.stable_history(z, 'USDXYZ', {})[0].close.tolist(), [3., 4.])

    def test_futures_exchange_time_and_flat_marks(self):
        stamps = pd.to_datetime(['2026-10-28 22:00Z', '2026-10-29 22:00Z', '2026-10-30 22:00Z'])
        quote = dict(open=[3, 3, 3], low=[2, 3, 3], high=[4, 3, 4], close=[3]*3, volume=[1, 0, 1])
        doc = dict(timestamp=[int(d.timestamp()) for d in stamps], indicators=dict(quote=[quote]),
                   meta=dict(exchangeTimezoneName=sources.NY, instrumentType='FUTURE', dataGranularity='1d'))
        with patch.object(sources, 'yahoo', return_value=doc), patch.object(
                sources, 'universe', return_value={'SILVER_FUT': {'instrumentType': 'future'}}):
            result, n = sources.exchange_frame('SILVER_FUT')
            self.assertEqual(n, 1)
            self.assertEqual(result.index.day.tolist(), [28, 30])
            doc['meta']['exchangeTimezoneName'] = 'UTC'
            with self.assertRaisesRegex(ValueError, 'time zone'):
                sources.exchange_frame('SILVER_FUT')


if __name__ == '__main__':
    unittest.main()
