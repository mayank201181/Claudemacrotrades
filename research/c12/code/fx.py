"""C12 market clocks, public FX sources and strictly backward-looking features.

Run from research/c12. For the network-free analysis use scan.py instead.
"""
from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple
import argparse
import json
import re
import subprocess

import numpy as np
import pandas as pd

NY = 'America/New_York'
AS_OF = '2026-12-17T11:42:03Z'
END = pd.Timestamp('2026-12-16')
D03 = 'fec9c1401242a424afb595fbbfead5579ceaf48c'
D03_LEDGER = '17a13bd176c88554d9defb1555cfd2f017d02a87247c54bb23970a3c169a2881'
CACHE = Path('work/cache')
BANKS = {'BoE': 'GBPUSD', 'ECB': 'EURUSD', 'Fed': 'DXY', 'BoJ': 'USDJPY',
         'RBA': 'AUDUSD', 'BoC': 'USDCAD', 'RBNZ': 'NZDUSD'}
WINDOWS = (0, 1, 5)
DAY = pd.Timedelta(days=1)
# Same revisions as D03, PR 671. Daily parquet timestamps are bar opens.
BAR_REFS = {
    'GBPUSD': '8d799c3d364597a6d1c4d706ca4b9953d18ade67',
    'USDJPY': '4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5',
    'AUDUSD': '50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba',
    'EURUSD': '9cf33603df4a6c66573fca4ffbeee03e5557c64c',
    'USDCAD': '5684f716c4bfcdd82b01cdc08105ba4d4a43ba64',
    'NZDUSD': 'd1072bdfb21b5e9109d2a6a8641987891d5b85ae',
}
YAHOO = {'GBPUSD': 'GBPUSD=X', 'EURUSD': 'EURUSD=X', 'AUDUSD': 'AUDUSD=X',
         'NZDUSD': 'NZDUSD=X', 'USDJPY': 'JPY=X', 'USDCAD': 'CAD=X', 'DXY': 'DX-Y.NYB'}
H10 = {'BoE': 'uk', 'ECB': 'eu', 'BoJ': 'ja', 'RBA': 'al', 'BoC': 'ca', 'RBNZ': 'nz'}


def sources():
    for symbol, commit in BAR_REFS.items():
        name = f'OANDA_{symbol}_{symbol}'
        for decade in [2000, 2010, 2020]:
            file = f'{name}_D_{decade}-01-01_to_{decade + 9}-12-31.parquet'
            yield file, f'https://raw.githubusercontent.com/bunqii/{name}/{commit}/D/{file}'
    for symbol, ticker in YAHOO.items():
        start, interval = (946684800, '1d') if symbol == 'DXY' else (1796169600, '1h')
        yield (f'{symbol}.json', f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}'
               f'?period1={start}&period2=1797465600&interval={interval}')
    yield ('DXYwarm.json', 'https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB'
           '?period1=883612800&period2=954547200&interval=1d')
    for cc in H10.values():
        yield f'h10_{cc}.htm', f'https://www.federalreserve.gov/releases/h10/hist/dat00_{cc}.htm'


def fetch(offline=False):
    import requests

    CACHE.mkdir(exist_ok=True, parents=True)
    receipts = []
    pins = pd.read_csv('code/fx_sources.csv').set_index('input')
    for key, url in sources():
        path = CACHE / key
        meta = path.with_suffix('.meta')
        assert pins.loc[key, 'url'] == url
        if not path.exists():
            if offline:
                raise FileNotFoundError(f'Missing offline input {key}')
            r = requests.get(url, timeout=90, allow_redirects=False,
                             headers={'User-Agent': 'C12-public-markets-research/1.0'})
            if r.status_code != 200:
                raise RuntimeError(f'{key} unavailable, HTTP {r.status_code}')
            path.write_bytes(r.content)
            meta.write_text(json.dumps(dict(url=url, fetched=datetime.now(UTC).isoformat(timespec='seconds'),
                                            sha256=sha256(r.content).hexdigest())))
        receipt = json.loads(meta.read_text())
        assert receipt['sha256'] == sha256(path.read_bytes()).hexdigest() and receipt['url'] == url
        if key.endswith('.parquet'):
            assert receipt['sha256'] == pins.loc[key, 'sha256'], key
        receipts.append(dict(input=key, **receipt))
    ledger = subprocess.check_output(['git', 'show', D03 + ':research/d03/code/t1_events.csv'])
    assert sha256(ledger).hexdigest() == D03_LEDGER
    Path('work/d03.csv').write_bytes(ledger)
    pd.DataFrame(receipts).to_csv('work/fx_sources.csv', index=False)


def yahoo(sym, file=None):
    obj, = json.loads((CACHE / (file or f'{sym}.json')).read_text())['chart']['result']
    assert obj['meta']['symbol'] == YAHOO[sym]
    t = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert(NY)
    x = pd.Series(obj['indicators']['quote'][0]['close'], index=t).dropna()
    if sym != 'DXY':
        x = x[(x.index.hour == 16) & (x.index.minute == 0)]
    x.index = x.index.tz_localize(None).normalize()
    return x[x.index.weekday < 5].loc[:END]


def check_prices(x):
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert np.isfinite(x).all() and x.gt(0).all() and x.index[-1] <= END


def prices():
    dxy, warm = yahoo('DXY'), yahoo('DXY', 'DXYwarm.json')
    overlap = warm.index.intersection(dxy.index)
    assert len(overlap) >= 60 and np.allclose(warm[overlap], dxy[overlap], atol=.0001)
    out, checks = {'Fed': pd.concat([warm[warm.index < dxy.index.min()], dxy])}, []
    for bank, symbol in BANKS.items():
        if symbol == 'DXY':
            continue
        parts = [pd.read_parquet(CACHE / key, columns=['time', 'close'])
                 for key, _ in sources() if key.startswith('OANDA_' + symbol + '_')]
        raw = pd.concat(parts, ignore_index=True).sort_values('time')
        t = pd.to_datetime(raw.time, unit='s', utc=True).dt.tz_convert(NY)
        assert (t.dt.hour == 17).all() and (t.dt.minute == 0).all()
        # Add one civil day *after* removing timezone. DST weekends need not last 48 hours.
        dates = t.dt.tz_localize(None).dt.normalize() + DAY
        x = pd.Series(raw.close.to_numpy(), index=dates).dropna()
        x = x[x.index.weekday < 5].loc[:END]
        y = yahoo(symbol)
        check_prices(x)
        check_prices(y)
        overlap = x.index.intersection(y.index)
        gap = abs(x[overlap] / y[overlap] - 1).max()
        assert len(overlap) >= 4 and gap < .005
        assert y.index.equals(pd.bdate_range('2026-12-02', END))
        checks.append(dict(bank=bank, first=x.index[0], broker_end=x.index[-1],
                           hourly_start=y.index[0], hourly_end=y.index[-1], overlap=len(overlap),
                           max_gap_bp=gap * 10000))
        # Use one feed across the December decision windows from 2 Dec, as in D03.
        combined = pd.concat([x.loc[x.index < y.index[0]], y])
        out[bank] = 1 / combined if symbol.startswith('USD') else combined
    for x in out.values():
        check_prices(x)
        assert x.index[-1] == END
    pd.DataFrame(checks).to_csv('work/fx_overlap.csv', index=False, float_format='%.6f')
    return out


def noon_history(bank):
    """Separate early indication, never fills a missing 17:00 response."""
    doc = (CACHE / f'h10_{H10[bank]}.htm').read_text()
    rows = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)', doc)
    days, marks = zip(*rows)
    x = pd.Series(np.asarray(marks, float), index=pd.to_datetime(days, format='%d-%b-%y'))
    x = x.loc[(x.index >= '1999-01-01') & (x.index <= '2003-01-31')].sort_index()
    check_prices(x)
    return 1 / x if bank in ('BoJ', 'BoC') else x


def state(x):
    """At t, the most recent price used by any feature is x[t]."""
    data = {'fx_pre': x}
    for n in (5, 21, 63):
        r = (x / x.shift(n) - 1) * 100
        prior = r.shift().rolling(252)
        data[f'fx_{n}d_pct'] = r
        data[f'z_{n}d'] = (r - prior.mean()) / prior.std().replace(0, np.nan)
        data[f'fx_{n}d_start'] = pd.Series(x.index, index=x.index).shift(n).dt.strftime('%Y-%m-%d')
    for span in (50, 200):
        mean = x.rolling(span).mean()
        data[f'ma_{span}'] = mean
        data[f'above_{span}'] = (x > mean).astype(float).where(mean.notna())
    data['mom_20_sign'] = np.sign(x - x.shift(20))
    data['from_high_pct'] = 100 * (x / x.rolling(252).max() - 1)
    data['from_low_pct'] = 100 * (x / x.rolling(252).min() - 1)
    rv = np.log(x).diff().rolling(20).std() * np.sqrt(252) * 100
    med = rv.shift().rolling(252).median()
    data.update(rv_20_pct=rv, rv_median_pct=med, rv_ratio=rv / med.replace(0, np.nan))
    return pd.DataFrame(data, index=x.index)


class Window(NamedTuple):
    pre: pd.Timestamp
    day0: pd.Timestamp
    tie: bool


def roll(utc, hour=17):
    """Last possible weekday mark strictly before, first strictly after the release."""
    dt = pd.Timestamp(utc).tz_convert(NY).tz_localize(None)
    day = dt.normalize()
    fix = day + pd.Timedelta(hours=hour)
    before = day if dt > fix and day.weekday() < 5 else day - pd.offsets.BDay()
    after = day if dt < fix and day.weekday() < 5 else day + pd.offsets.BDay()
    return Window(before, after, dt == fix and day.weekday() < 5)


def previous(x, pre):
    i = x.index.searchsorted(pre, side='right') - 1
    if i < 0 or pre - x.index[i] > 7 * DAY:
        return None
    return x.index[i]


def response(x, clock):
    """Simple cumulative home return, fixed anchor, missing day 0 invalidates the window."""
    start = previous(x, clock.pre)
    if start is None or clock.day0 - start > 8 * DAY or clock.day0 not in x.index:
        return {}
    out = {'fx_pre_date': start.date().isoformat()}
    j = x.index.get_loc(clock.day0)
    for h in WINDOWS:
        if j + h < len(x) and x.index[j+h] <= clock.day0 + 13 * DAY:
            out[f'fx_{h}_date'] = x.index[j+h].date().isoformat()
            out[f'fx_{h}_pct'] = 100 * (x.iloc[j+h] / x[start] - 1)
    return out


def verify_marks():
    """Pin dated values separately from rolling source metadata."""
    series = prices()
    for bank in H10:
        series['H10_' + bank] = noon_history(bank)
        assert len(series['H10_' + bank]) > 750
    rows = []
    for name, x in series.items():
        data = x.to_csv(header=False, date_format='%Y-%m-%d', float_format='%.12g',
                        lineterminator='\n').encode()
        rows.append(dict(series=name, start=x.index[0].date(), end=x.index[-1].date(),
                         n=len(x), sha256=sha256(data).hexdigest()))
    pd.DataFrame(rows).to_csv('work/fx_series.csv', index=False)
    for name in ('fx_overlap.csv', 'fx_series.csv'):
        assert (Path('work') / name).read_bytes() == (Path('code') / name).read_bytes(), name
    print('Reconciled dated FX inputs, December overlap and D03 ledger.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    fetch(parser.parse_args().offline)
    verify_marks()
