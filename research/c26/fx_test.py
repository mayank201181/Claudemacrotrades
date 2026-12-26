"""Pure synthetic clock and data-integrity tests. No vendor access."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import fx
import fx_spread


def candles(start, n, freq='h'):
    index = pd.date_range(start, freq=freq, periods=n, tz='UTC')
    x = np.arange(n, dtype=float) + 10
    return pd.DataFrame({'open': x, 'close': x + .1, 'low': x - 1, 'high': x + 1}, index=index)


class FXClocks(unittest.TestCase):
    def test_validation_cross_keeps_native_quote(self):
        data = candles('2024-06-03 21:00', 24)
        with patch.object(fx, 'save') as write:
            fx.store_cross('EURJPY', data)
        args = write.call_args.args
        self.assertEqual((args[0], args[3], args[5]), ('EURJPY', '17 New York', 'crosscheck'))
        self.assertIn('JPY units per EUR', args[4])
        row = args[1].loc['2024-06-04']
        self.assertEqual(row.open, data.open.iloc[0])
        self.assertEqual(row.close, data.close.iloc[-1])
        self.assertEqual(row.high, data.high.max())
        self.assertEqual(row.low, data.low.min())

    def test_roll_dst_and_sunday(self):
        # Before 2007 the US spring transition came later.
        for day, start in [('2006-03-13', 22), ('2007-03-12', 21),
                           ('2024-03-11', 21), ('2024-11-04', 22)]:
            sessions = pd.DatetimeIndex([day])
            sunday = sessions[0] - pd.Timedelta(days=1) + pd.Timedelta(hours=start)
            data = candles(sunday, 25)
            result = fx.daily(data, sessions).iloc[0]
            self.assertEqual(result.open, data.open.iloc[0])
            self.assertEqual(result.active, 24)
            self.assertEqual(result.close, data.close.iloc[23])
            self.assertEqual(result.high, data.high.iloc[:24].max())
            self.assertEqual(result.low, data.low.iloc[:24].min())

    def test_missing_ny_hour(self):
        days = pd.DatetimeIndex(['2024-06-04'])
        data = candles('2024-06-03 21:00', 24)
        self.assertTrue(np.isnan(fx.daily(data.iloc[:-1], days).close.iloc[0]))
        missing = fx.daily(data.drop(data.index[6]), days).iloc[0]
        self.assertEqual(missing.close, data.close.iloc[-1])
        self.assertTrue(np.isnan(missing.high) and np.isnan(missing.low))
        self.assertTrue(np.isnan(fx.daily(data.iloc[1:], days).open.iloc[0]))

    def test_no_stale_or_surrogate_open(self):
        days = pd.date_range('2024-07-01', periods=2)
        frame = candles(days[0], 10)
        result = fx.window(frame, days, 0, 540)
        self.assertEqual(result.open.iloc[0], frame.open.iloc[0])
        self.assertEqual(result.close.iloc[0], frame.close.iloc[8])
        self.assertTrue(result.iloc[1].isna().all())
        missing = fx.window(frame.iloc[1:], days, 0, 540)
        self.assertTrue(np.isnan(missing.open.iloc[0]))
        self.assertEqual(missing.close.iloc[0], result.close.iloc[0])

    def test_india_needs_half_hour(self):
        days = pd.DatetimeIndex(['2024-04-02'])
        frame = candles(days[0], 24, '30min')
        result = fx.window(frame, days, 210, 540, 30)
        self.assertEqual(result.open.iloc[0], frame.open.iloc[7])
        self.assertEqual(result.close.iloc[0], frame.close.iloc[17])
        with self.assertRaises(ValueError):
            fx.window(frame, days, 210, 540)

    def test_west_clocks_distinct_dst(self):
        for d, london, new_york in [('2024-03-13', 8, 14), ('2024-07-03', 7, 14),
                                   ('2024-11-06', 8, 15)]:
            data = candles(d, 24)
            r = fx.west(data, pd.DatetimeIndex([d])).iloc[0]
            self.assertEqual(r.open, data.open.iloc[london])
            self.assertEqual(r.late, data.open.iloc[london + 2])
            self.assertEqual(r.later, data.open.iloc[london + 3])
            self.assertGreater(london + 3, 9)  # strictly after the 17:00 Singapore cut
            self.assertEqual(r.ny, data.open.iloc[new_york])
            self.assertEqual(r.nine, data.open.iloc[new_york - 1])
            self.assertEqual(r.close, data.close.iloc[new_york + 6])
            self.assertEqual(r.sgt, data.close.iloc[8])

    def test_holidays(self):
        days = fx.fx_days('2024-12-24', '2025-01-02')
        self.assertEqual(list(days.strftime('%m%d')), ['1224', '1226', '1227', '1230', '1231', '0102'])

    def test_inverse_and_basket(self):
        x = candles('2024-11-01', 5)
        inv = fx.orient(x, 'AUD')
        self.assertTrue(np.allclose(inv.high, 1/x.low))
        self.assertTrue(np.allclose(inv.low, 1/x.high))
        legs = {k: x.copy() for k in fx.WEIGHTS}
        ds = fx.basket(legs)
        self.assertTrue(np.allclose(ds.open, fx.SCALE * x.open))
        self.assertTrue(ds[['high', 'low']].isna().all().all())
        legs['SEK'].loc[x.index[2], 'open'] = np.nan
        ds = fx.basket(legs)
        self.assertTrue(np.isnan(ds.open.iloc[2]))
        self.assertTrue(np.isfinite(ds.close.iloc[2]))
        del legs['SEK']
        with self.assertRaises(ValueError):
            fx.basket(legs)

    def test_triangles_separate_fields(self):
        x = candles('2024-05-01', 5)
        routes = {k: x[['open', 'close']].copy() for k in ('EUR', 'GBP', 'AUD')}
        routes['AUD'].iloc[2, 0] *= 1.01
        direct = x.drop(index=x.index[[0, 2]])
        direct.loc[x.index[1], 'close'] *= 2
        direct.loc[x.index[3], 'open'] *= 1.002
        z, counts = fx.triangulate(direct, routes)
        self.assertEqual(counts, {'open': 1, 'close': 3})
        self.assertEqual(z.open.iloc[0], x.open.iloc[0])
        self.assertEqual(z.close.iloc[1], x.close.iloc[1])
        self.assertTrue(np.isnan(z.open.iloc[2]))
        self.assertEqual(z.close.iloc[2], x.close.iloc[2])
        self.assertTrue(z[['high', 'low']].iloc[:3].isna().all().all())
        self.assertEqual(z.open.iloc[3], direct.loc[x.index[3], 'open'])

    def test_spread_pairing_and_quote_inversion(self):
        days = pd.date_range('2018-01-15', periods=5)
        bids = candles(days[0], 24 * len(days))
        asks = bids * np.exp(.0003)
        asks.loc[asks.index[24], 'open'] = bids.open.iloc[24] * .9
        asks.loc[asks.index[2 * 24 + 8], 'close'] = bids.close.iloc[2 * 24 + 8] * 1.03
        asks = asks.drop(asks.index[3 * 24])
        frame, excluded = fx_spread.paired_spreads(bids, asks, days)
        self.assertEqual(excluded, dict(open_rejected=1, close_rejected=1,
                                        open_missing=1, close_missing=0))
        self.assertEqual(len(frame), 2)
        self.assertAlmostEqual(fx_spread.summarize('JPY', frame, excluded)['rt_median_bp'], 3.)
        inv, _ = fx_spread.paired_spreads(fx.orient(asks, 'AUD'), fx.orient(bids, 'AUD'), days)
        self.assertTrue(np.allclose(frame, inv))

    def test_vendor_identity_and_reference_only(self):
        data = candles('2010-07-01', 4, 'D')
        response = dict(meta=dict(instrumentType='CURRENCY', dataGranularity='1d',
                                  shortName='USD/KRW', currency='KRW', exchangeTimezoneName='Europe/London'),
                        timestamp=(data.index.asi8 // 10**9).tolist(),
                        indicators={'quote': [data.to_dict(orient='list')]})
        with patch.object(fx, 'yahoo', return_value=response), patch.object(fx, 'save') as save:
            fx.vendor_reference('KRW')
            self.assertEqual(save.call_args.args[-1], 'reference')
            self.assertEqual(len(save.call_args.args[1]), 2)
        with self.assertRaises(ValueError):
            fx.checked_yahoo('TWD', response, '1d')
        with self.assertRaises(ValueError):
            fx.checked_yahoo('KRW', response, '1h')

    def test_vendor_day_shift_sign(self):
        days = pd.bdate_range('2012-01-03', periods=25)
        x = pd.Series(np.exp(np.random.default_rng(26).normal(size=25)), index=days)
        r = fx.label_test(x.shift(1), x, days[0], days[-1])
        self.assertAlmostEqual(r['corr_previous'], 1.)
        self.assertEqual(r['median_abs_bp_previous'], 0.)
        self.assertLess(r['corr_same'], 1.)
        self.assertEqual(r['n'], len(days)-3)
        sparse = fx.label_test(x.iloc[-1:], x, days[0], days[-1])
        self.assertEqual(sparse['n'], 0)
        self.assertTrue(np.isnan(sparse['corr_previous']))

    def test_audit_keeps_regional_and_benchmark_rows_separate(self):
        days = pd.bdate_range('2018-12-17', '2019-01-11')
        values = np.arange(len(days), dtype=float) + 40.
        closes = pd.Series(values, index=days)

        def quote(name):
            index = name == 'DX-Y.NYB'
            meta = dict(instrumentType='INDEX' if index else 'CURRENCY', dataGranularity='1d',
                        shortName='USD/PHP', currency='PHP', exchangeTimezoneName='UTC')
            return dict(meta=meta, timestamp=(days.asi8 // 10**9).tolist(),
                        indicators={'quote': [{field: values for field in fx.OHLC}]})

        with (patch.object(fx, 'CODES', ['PHP']), patch.object(fx, 'yahoo', side_effect=quote),
              patch.object(fx, 'fixes', return_value={'PHP': closes}),
              patch.object(fx, 'read', return_value=closes.to_frame('close')) as read,
              patch.object(pd.DataFrame, 'to_csv', autospec=True) as write):
            fx.audit()
        read.assert_any_call('PHP', 'regional')
        rows = write.call_args.args[0]
        self.assertEqual(rows.groupby('market').size().to_dict(), {'DXY': 2, 'PHP': 4})
        self.assertEqual(set(rows.loc[rows.market == 'PHP', 'benchmark']),
                         {'ECB EXR cross', 'CBC 16 Taipei (regional)'})
        self.assertTrue(rows.loc[rows.period == '2000-2018', 'last'].lt('2019-01-01').all())
        self.assertTrue(rows.loc[rows.period == '2019-2026', 'first'].ge('2019-01-01').all())


if __name__ == '__main__':
    unittest.main()


def test_unavailable_spread_when_side_is_ignored():
    days = pd.bdate_range('2003-02-03',periods=3)
    row = fx_spread.summarize('JPY',pd.DataFrame(dict(open=0.,close=0.),index=days),{})
    assert row['pairs_checked'] == 3 and row['n'] == 0 and np.isnan(row['rt_p90_bp'])
