"""Verify turn lows and date every minute at/below 1%, 2% and 3% downside.

Called by run.py. Standalone replay uses the same D08B_I3_WORK.
"""
import numpy as np
import pandas as pd

from inputs import HERE, CACHE, SCAN_CODE, fetch, prepare, prices

MINUTE = pd.Timedelta(minutes=1)
CLOSE = pd.Timedelta(hours=17)


def read_minutes(row, stem, receipts, hashes):
    blocks = []
    for marker in (row.entry, row.exit10):
        if marker.year < 2005:
            f = CACHE / f'USDJPY_PS_M1_{marker.year}.csv.gz'
            m = pd.read_csv(f, usecols=['ts', 'low', 'close'])
            m.index = pd.to_datetime(m.ts, unit='s') - pd.Timedelta(hours=7)
        else:
            month = marker.strftime('%Y-%m')
            name = month + '.parquet'
            url = f'{stem}{month}-01_to_{month}-31.parquet'
            receipt = fetch((name, url, hashes.get(name)))
            assert receipt['status'] == 200, name
            receipts.append(receipt)
            m = pd.read_parquet(CACHE / name)
            m.index = pd.to_datetime(m.time, unit='s', utc=True).dt.tz_convert(
                'America/New_York').dt.tz_localize(None)
        blocks.append(m[['close', 'low']])
    bars = pd.concat(blocks).sort_index()
    bars = bars[(bars.index >= row.entry + CLOSE) & (bars.index < row.exit10 + CLOSE)]
    bars['session'] = (bars.index + pd.Timedelta(hours=7)).normalize()
    bars = bars[bars.session.dt.weekday < 5]
    assert bars.index.is_unique and bars.index.equals(bars.index.floor('min'))
    assert np.isfinite(bars.low).all() and bars.low.gt(0).all()
    return bars


def audit(close):
    import t10_inputs
    t10_inputs.ROOT = CACHE
    existing = HERE / 'minute_sources.csv'
    hashes = pd.read_csv(existing).set_index('file').sha256.to_dict() if existing.is_file() else {}
    daily = t10_inputs.intraday().low
    pins = pd.read_csv(SCAN_CODE / 't10_sources.csv').set_index('file')
    stem = pins.loc['2019-01.parquet'].url.split('2019-01-01')[0]
    paths = pd.read_csv(HERE / 'paths.csv', parse_dates=['entry', 'exit5', 'exit10'])
    receipts, summary, log = [], [], []
    for row in paths.itertuples():
        bars = read_minutes(row, stem, receipts, hashes)
        minimum = bars.groupby('session').low.min()
        days = daily[(daily.index > row.entry) & (daily.index <= row.exit10)]
        assert days.index.equals(minimum.index)
        np.testing.assert_allclose(minimum, days, rtol=0, atol=1e-9)
        checks = [row.exit5, row.exit10]
        np.testing.assert_allclose(bars.groupby('session').close.last().loc[checks], close.loc[checks],
                                   rtol=0, atol=1e-9)
        observed = dict(year=row.year, sessions=len(days), minutes_observed=len(bars),
                        worst_minute_ny=bars.low.idxmin())
        for k in (1, 2, 3):
            touched = bars[bars.low <= close.at[row.entry] * (1 - k / 100)]
            assert touched.session.nunique() == getattr(row, f'sessions{k}')
            assert bool(len(touched)) == getattr(row, f'hit{k}_J10')
            observed[f'first{k}_ny'] = touched.index.min()
            observed[f'touched_minutes{k}'] = len(touched)
            # Losslessly encode the minute timestamps, never joining across a
            # gap in the feed, a missing print, or a new NY closing session.
            reset = touched.index.to_series().diff().ne(MINUTE) | touched.session.diff().ne(pd.Timedelta(0))
            for _, block in touched.groupby(reset.cumsum()):
                assert block.session.nunique() == 1 and block.index[-1] - block.index[0] == (len(block)-1) * MINUTE
                log.append(dict(year=row.year, barrier_pct=-k,
                                session=block.session.iat[0].date().isoformat(),
                                first_ny=block.index[0], last_ny=block.index[-1], minutes=len(block),
                                lowest_pct=100 * (block.low.min() / close.at[row.entry] - 1)))
        summary.append(observed)
    for name, records in [('minute_sources', receipts), ('minute_check', summary), ('minute_breaches', log)]:
        out = pd.DataFrame(records)
        out.to_csv(HERE / f'{name}.csv', index=False, float_format='%.12g', date_format='%Y-%m-%d %H:%M')
    print(f'Checked {len(summary)} paths across {sum(r["sessions"] for r in summary)} sessions.')


if __name__ == '__main__':
    prepare()
    audit(prices()['USDJPY'])
