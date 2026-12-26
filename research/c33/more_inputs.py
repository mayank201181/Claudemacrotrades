"""Public auxiliary OHLC and same-clock intraday quotes outside the git tree."""
from __future__ import annotations

import argparse
import json
import os
from io import BytesIO
import sys
from urllib.parse import quote, urlencode
import warnings

import numpy as np
import pandas as pd

from acquire import DATA, WORK, git_file, stage
from intraday_inputs import ARCHIVE, MINS

C28 = "094c4b9e114c2d076da24462e370964c656d7b98"
LAST = pd.Timestamp('2026-12-24T22:00:00Z')
NY = 'America/New_York'
MINUTE = pd.Timedelta(minutes=1)


def auxiliary_cash():
    """Keep different instruments separate. Archive bars are not a replacement for official close."""
    src = WORK / 'aux/research/c28/code'
    src.mkdir(exist_ok=True, parents=True)
    os.environ['C28_WORK'] = str(WORK / 'auxiliary')
    for f in ['other_yields', 'other_fetch', 'other_roll']:
        (src / (f + '.py')).write_bytes(git_file(C28, 'research/c28/code/' + f + '.py'))
    sys.path.insert(0, str(src))
    import other_yields as reader
    import other_fetch
    rows = []
    for key in ('US2Y', 'DE10Y', 'GB10Y', 'JP10Y', 'AU10Y'):
        daily = pd.read_csv(WORK / f'bars/{key}.csv', index_col='date', parse_dates=True)
        base = daily.close
        if key == 'US2Y':
            q = reader.quotes(reader.US2, base.index)
            bars = q.loc[q.index[q.high.gt(q.low)][0]:].iloc[:-1]
        else:
            code = 'UK10Y' if key == 'GB10Y' else key
            url = reader.BONDS + quote(reader.COUNTRIES[code] + " 10-Year Bond Yield Historical Data.csv")
            bars = reader.quotes(url, base.index)
            country = 'UK' if code == 'UK10Y' else reader.COUNTRIES[code]
            path = ('https://raw.githubusercontent.com/pspedro19/SP500_INDEX_Analisis/'
                    '7db57733114e724f730bfa8e2f97eb86493be5d0/data/0_raw/bond/'
                    + country + '_10Y_Bond.csv')
            history = reader.quotes(path, base.index)
            reader.extend(history, bars)  # validate common OHLC before joining
            if key == 'DE10Y':
                earlier = reader.quotes(reader.DE_2013, base.index)
                later = reader.extend(bars, reader.quotes(reader.DE_2025, base.index))
                bars = pd.concat([earlier.loc[earlier.index < history.index[0]],
                                  history.loc[history.index < later.index[0]], later])
            else:
                bars = reader.extend(history, bars)
        clean = (bars.high.gt(bars.low) & bars.open.between(bars.low, bars.high)
                 & bars.close.between(bars.low, bars.high)
                 & (bars.high - bars[['open', 'close']].max(axis=1)).le(50)
                 & (bars[['open', 'close']].min(axis=1) - bars.low).le(50))
        bars = bars.loc[clean]
        assert bars.index.is_unique and bars.index.is_monotonic_increasing and len(bars)
        bars.to_parquet(WORK / f'auxiliary/{key}.parquet')
        rows.append(dict(market=key, first=bars.index[0].date(), last=bars.index[-1].date(),
                         n_ohlc=len(bars), median_gap_bp=(bars.close-base).abs().median(),
                         use='separate OHLC, uncertain vendor cut, excluded from timed response'))
    # Additional cut-unverified sovereign OHLC. Avoid merging different
    # archives or replacing the domestic fixing with a later vendor quote.
    for key, symbol in [('DE2Y','ger2year'), ('DE10Y','ger10year'), ('US2Y','us2year'),
                        ('GB10Y','uk10year'), ('JP10Y','jap10year')]:
        url = ('https://raw.githubusercontent.com/rrawatt/10-2-year-bonds-as-recession-predictors/'
               '45f4ea3795770de21e3213540e8d58aed636ad25/data%20historical/' + symbol + '.csv')
        raw = other_fetch.get(url)
        q = pd.read_csv(BytesIO(raw), skipinitialspace=True, index_col=0)
        q.index = pd.to_datetime(q.index, format='%m/%d/%y')
        q.columns = q.columns.str.lower().str.strip()
        q = q[['open','high','low','close']].astype(float).sort_index().mul(100)
        base = pd.read_csv(WORK / f'bars/{key}.csv', index_col='date', parse_dates=True).close
        clean = (q.index.isin(base.index) & q.high.gt(q.low) & q.close.between(q.low,q.high)
                 & q.open.between(q.low,q.high) & q.high.sub(q.low).le(100))
        q = q.loc[clean]
        assert q.index.is_unique and len(q) > 100 and (base-q.close).abs().median() < 50
        q.to_parquet(WORK / f'auxiliary/{key}_rrawatt.parquet')
        rows.append(dict(market=key, first=q.index[0].date(), last=q.index[-1].date(),
                         n_ohlc=len(q), median_gap_bp=(q.close-base).abs().median(),
                         use='rrawatt separate OHLC, uncertain vendor cut, excluded from timed response'))
    pd.DataFrame(rows).to_csv(DATA / 'yield_ranges.csv', index=False, float_format='%.4f')
    pd.DataFrame(other_fetch.RECEIPTS.values()).to_csv(DATA / 'range_sources.csv', index=False)


def quote_table(times, values, step):
    """Record only complete bars. Drop disagreements at the same timestamp."""
    idx = pd.DatetimeIndex(times)
    if idx.tz is None:
        raise ValueError('Missing time zone')
    data = pd.DataFrame({'close': np.asarray(values, float)}, index=idx.tz_convert('UTC'))
    data = data.loc[(data.index <= LAST) & (data.index >= '2005-01-01')].dropna()
    data = data.loc[(data.index.second == 0) & (data.index.minute % step == 0)]
    bad = data.loc[data.index.duplicated(False)].groupby(level=0).close.nunique()
    data = data.loc[~data.index.duplicated() & ~data.index.isin(bad[bad > 1].index)].sort_index()
    data['minute'] = data.index.as_unit('ns').asi8 // 60_000_000_000
    return data[['minute', 'close']].reset_index(drop=True)


def close_within(day, t, values):
    dates = t.tz_convert(NY).tz_localize(None).normalize()
    d = day.reindex(dates)
    return values.between(d.low.values - .05, d.high.values + .05).to_numpy()


def us_tapes():
    # C21 time conventions and independent daily range validation.
    cash = pd.read_csv(WORK / 'bars/SPX.csv', index_col='date', parse_dates=True)
    x = pd.read_csv(ARCHIVE / 'SPX_1min.csv', index_col='DateTime', parse_dates=True)
    x = x.between_time('09:31', '16:00')
    t = x.index.tz_localize(NY)
    ok = close_within(cash, t, x.Close)
    yield 'SPX', 'cash', 1, quote_table(t[ok], x.Close[ok], 1)
    block = []
    for p in sorted(ARCHIVE.glob('t8*.csv')):
        x = pd.read_csv(p)
        if p.name == 't8_intraday.csv':
            t = pd.DatetimeIndex(pd.to_datetime(x.date + ' ' + x.time)).tz_localize(NY)
        else:
            t = pd.DatetimeIndex(pd.to_datetime(x.date, utc=True))
        ok = close_within(cash, t, x.close)
        block.append(quote_table(t[ok] + 5*MINUTE, x.close[ok], 5))
    block = pd.concat(block).sort_values('minute')
    yield 'SPX', 'cash', 5, block[~block.minute.duplicated(False)]
    for symbol in ['TU', 'TY']:
        x = pd.read_csv(ARCHIVE / f'{symbol}-5minHLV.csv')
        t = pd.DatetimeIndex(pd.to_datetime(x.Date+' '+x.Time, format='%m/%d/%Y %H:%M'))
        t = t.tz_localize('America/Chicago', ambiguous='NaT', nonexistent='NaT')
        ok = (x.Volume.gt(0) | x.High.gt(x.Low)) & x.Close.between(x.Low, x.High)
        yield symbol, 'future', 5, quote_table(t[ok], x.Close[ok], 5)
    x = pd.read_csv(ARCHIVE / 'ES.csv', index_col='datetime', parse_dates=True).between_time('06:00', '16:59')
    ok = x.volume.gt(0) & x.close.between(x.low, x.high)
    yield 'ES', 'future', 5, quote_table(x.index[ok].tz_localize(NY) + 5*MINUTE, x.close[ok], 5)


def yahoo_tapes(io):
    """Use exact aligned H1 or twelve M5 bars. Do not round news to the nearest hour."""
    from markets_cash import INDICES
    from markets_futures import TICKERS
    from markets_fx import FX
    instruments = {m: v[0] for m, v in INDICES.items() if v[0] and m != 'SOX'}
    instruments.update({m: v[0] for m, v in TICKERS.items()})
    instruments.update({m: m + '=X' for m in FX})
    instruments.update(US5Y='^FVX', US10Y='^TNX', US30Y='^TYX')
    for m, ticker in instruments.items():
        for step in (5, 60):
            if step == 60:
                obj = io.fetch.yahoo(ticker, True)
            else:
                options = dict(interval='5m', period1=int(pd.Timestamp('2026-10-30T00:00Z').timestamp()),
                               period2=int(pd.Timestamp('2026-12-25T00:00Z').timestamp()))
                url = ('https://query1.finance.yahoo.com/v8/finance/chart/'
                       + quote(ticker, safe='') + '?' + urlencode(options))
                obj = json.loads(io.fetch.get(url))['chart']['result'][0]
            meta = obj['meta']
            if meta['symbol'] != ticker and not (m.startswith('USD') and meta['symbol'] == m[3:]+'=X'
                    and any(str(meta.get(k, '')).replace('/', '') == m for k in ('longName','shortName'))):
                raise ValueError('Ticker ' + m)
            unit = meta['dataGranularity']
            if unit not in (('1h', '60m') if step == 60 else ('5m',)):
                raise ValueError('Granularity ' + m)
            t = pd.to_datetime(obj['timestamp'], utc=True, unit='s')
            x = pd.DataFrame(obj['indicators']['quote'][0], index=t)
            ok = x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
            if m not in ('US5Y', 'US10Y', 'US30Y'):
                ok &= x.low.gt(0)
            else:
                x.close *= 100
            # A final, shortened cash bar has no full-hour endpoint.
            if m in INDICES or m.startswith('US') and m.endswith('Y'):
                d = pd.read_csv(WORK / f'bars/{m}.csv', index_col='date', parse_dates=True)
                tz = d.zone.iloc[-1]
                cut = pd.DatetimeIndex(d.index + pd.to_timedelta(d.cut + ':00')).tz_localize(tz)
                limits = pd.Series(cut, index=d.index).reindex(t.tz_convert(tz).tz_localize(None).normalize())
                ok &= (t+step*MINUTE <= pd.DatetimeIndex(limits))
            if step == 60:
                # Cash instruments may start on a half- or quarter-hour.
                valid = quote_table(t[ok]+60*MINUTE, x.close[ok], 1)
            else:
                valid = quote_table(t[ok]+5*MINUTE, x.close[ok], 5)
            yield m, 'yahoo', step, valid


def more(offline=False):
    io, _ = stage()
    if offline:
        from unittest.mock import patch
        patch("requests.sessions.Session.request", side_effect=RuntimeError('Missing cached body')).start()
    auxiliary_cash()
    rows = []

    def register(m, feed, step, frame):
        if frame.empty:
            raise ValueError(m + ' no intraday quotes')
        assert frame.minute.is_monotonic_increasing and frame.minute.is_unique
        name = m + '_' + feed + '_' + str(step) + '.parquet'
        if feed == 'OANDA':
            name = m + '.parquet'
        else:
            frame.to_parquet(MINS / name, index=False)
        u = pd.to_datetime(frame.minute.iloc[[0, -1]], unit='m', utc=True)
        rows.append(dict(market=m, series=feed, minutes=step, first=u.iloc[0], last=u.iloc[1],
                         n=len(frame), file=name))
        print(m, feed, step, len(frame), flush=True)
    from intraday_inputs import pin_map
    for m in sorted(pin_map()):
        register(m, 'OANDA', 1, pd.read_parquet(MINS / (m+'.parquet'), columns=['minute']))
    for step in (us_tapes(), yahoo_tapes(io)):
        for record in step:
            register(*record)
    pd.DataFrame(rows).to_csv(DATA / 'intraday_coverage.csv', index=False)
    receipts = [json.loads(p.read_text()) for p in sorted(ARCHIVE.glob('*.json')) if p.name != 'policy.zip.json']
    receipts += [dict(retrieved_utc=r['utc'], sha256=r['sha256'], url=r['url'])
                 for r in io.fetch.RECEIPTS.values()]
    pd.DataFrame(receipts).to_csv(DATA / 'intraday_sources.csv', index=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--offline', action='store_true')
    more(p.parse_args().offline)
