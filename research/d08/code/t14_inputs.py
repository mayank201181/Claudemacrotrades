"""Inputs for holiday variance and the first regular January session.

The public data receipts are in t14_sources.csv, market_sources.csv and
t05_sources.csv. Run from research/d08 after markets.py. Only dated event
rows and summary diagnostics are retained in the checkout.
"""
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import pyreadr
import requests

from common import price
from markets import ohlc
from sources import CACHE, CODE, END, WORK
from t05_inputs import panel as brent_panel

ROOT = WORK / 't14'
ASSETS = ['EURUSD', 'USDJPY', 'AUDUSD', 'Gold', 'Brent', 'ES']
IV = dict(zip(ASSETS, ['1m ATM', '1m ATM', 'AUD IV*', 'GVZ*', 'OVX*', 'VIX*']))
RBA = ('https://www.rba.gov.au/publications/smp/2019/feb/'
       'box-b-the-recent-japanese-yen-flash-event.html')
COLS = ['open', 'high', 'low', 'close']


def acquire():
    ROOT.mkdir(parents=True, exist_ok=True)
    for r in pd.read_csv(CODE / 't14_sources.csv').itertuples():
        u = urlsplit(r.url)
        assert Path(r.file).name == r.file and u.scheme == 'https'
        assert u.hostname in {'raw.githubusercontent.com', 'query1.finance.yahoo.com', 'www.rba.gov.au'}
        if u.hostname == 'www.rba.gov.au':
            assert r.url == RBA
        f = ROOT / r.file
        if not f.exists():
            res = requests.get(r.url, timeout=150, allow_redirects=False,
                               headers={'User-Agent': 'D08-public-research/1.0'})
            if res.status_code != 200:
                raise RuntimeError(f'{r.file} HTTP {res.status_code}')
            f.write_bytes(res.content)
            if u.hostname == 'query1.finance.yahoo.com':
                time.sleep(2)
        if sha256(f.read_bytes()).hexdigest() != r.sha256:
            # Live metadata may change. Verify the normalized series or cited line below.
            assert u.hostname != 'raw.githubusercontent.com', r.file
            print(f'{r.file} payload changed. Checking the cited observations.')
    assert 'market liquidity was seasonably low' in (ROOT / 'rba_201902.html').read_text()
    assert 'Currency Implied volatility' in (ROOT / 'currencies.txt').read_text()


def yahoo(f, ticker):
    data, = json.loads(f.read_text())['chart']['result']
    m = data['meta']
    assert m['symbol'] == ticker and m['dataGranularity'] == '1d'
    ts = pd.to_datetime(data['timestamp'], utc=True, unit='s').tz_convert(m['exchangeTimezoneName'])
    data = pd.DataFrame(data['indicators']['quote'][0], index=ts.tz_localize(None).normalize())
    return data.dropna(subset=['close']).loc[:END]


def marks():
    """Explicit 1M columns wherever available. Never append the unlabelled history to them."""
    ray = pd.read_csv(ROOT / 'ray_vol.csv', index_col='DATE', parse_dates=['DATE'])
    eur = pd.read_csv(ROOT / 'fx_eur.csv', usecols=['Date', 'ATM_1M'], index_col='Date',
                      parse_dates=['Date'], date_format='%m/%d/%Y').ATM_1M
    raw = pyreadr.read_r(str(ROOT / 'currencies.rds'))[None]
    raw['date'] = pd.to_datetime(raw.date)
    currencies = raw.pivot(index='date', columns='Name', values='Price')
    match = (eur - ray.EURUSD1MATM).dropna()
    assert len(match) == 1423 and match.eq(0).all()
    audit = []
    for a, col in [('EURUSD', 'EU_IV'), ('USDJPY', 'Japan_IV')]:
        x = ray[[a + tenor + 'ATM' for tenor in ('1W', '1M', '3M')]]
        v = x.join(currencies[col], how='inner').dropna()
        assert len(v) == 2988
        for tenor in x:
            corr = v[tenor].corr(v[col])
            gap = (v[tenor] - v[col]).abs().median()
            audit.append([a, tenor, len(v), f'{corr:.4f}', f'{gap:.4f}'])
    implied = {
        'EURUSD': eur.combine_first(ray.EURUSD1MATM),
        'USDJPY': ray.USDJPY1MATM,
        'AUDUSD': currencies.Australia_IV.dropna(),
        'ES': price('VIX').round(2),
    }
    short = {'EURUSD': ray.EURUSD1WATM, 'USDJPY': ray.USDJPY1WATM}
    for a, t in [('Gold', 'GVZ'), ('Brent', 'OVX'), ('ES', 'VIX9D')]:
        x = yahoo(ROOT / ('iv_yahoo_' + t + '.json'), '^' + t).close.round(2)
        assert x.index[-1] == END
        (short if t == 'VIX9D' else implied)[a] = x
    for x in [*implied.values(), *short.values()]:
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.index[-1] <= END
        assert x.gt(0).all()
    normalized = pd.concat({**implied, **{k + '_short': v for k, v in short.items()}}, axis=1)
    digest = sha256(normalized.to_csv(date_format='%Y-%m-%d', float_format='%.7g').encode()).hexdigest()
    assert digest == '3a21874ff654c53d1767d45c879589bbbf45aa4409eb24595c2b40f3bc750383', digest
    return implied, short, audit


def read_bars(path, fmt):
    x = pd.read_csv(path, index_col=0, parse_dates=[0], date_format=fmt,
                    thousands=',').sort_index()
    x = x[x['Vol.'].notna() & (x.High > x.Low)]
    assert x.index.is_unique
    return x[['Open', 'High', 'Low', 'Price']].set_axis(COLS, axis=1)


def gold():
    # As in D05 5c360926 holiday_checks.py, require a fresh regular settlement.
    # A secondary electronic range does exist on 2 Jan 2007. Its close is unchanged.
    gc = yahoo(CACHE / 'Gold.json', 'GC=F')
    d = pd.Timestamp('2007-01-02')
    assert gc.loc[d].equals(gc.loc['2006-12-29'])
    assert 'return USNationalDaysofMourning' in (ROOT / 'exchange_calendar_cmes.txt').read_text()
    assert 'Timestamp("2007-01-02")' in (ROOT / 'us_holidays.txt').read_text()
    feb = pd.read_csv(ROOT / 'pst_gold.csv', index_col=0, parse_dates=[0])
    feb = feb[(feb.index.hour == 23) & (feb.index.minute == 0) & (feb.index.second == 0)]
    assert d not in feb.index.normalize()
    x = read_bars(ROOT / 'gold_open.csv', '%m/%d/%Y')
    assert x.at[d, 'close'] == x.at[pd.Timestamp('2006-12-29'), 'close']
    # Use paired OHLC and own base, avoiding unreliable low-volume GC=F opens.
    y = gc[COLS].loc['2025-05-01':'2026-01'].round(2)
    return price('Gold').drop(d), pd.concat([x.drop(d), y])


def market(asset):
    """Primary close, daily log change in percent, OHLC pair source and optional raw check."""
    x = price(asset)
    if asset == 'Brent':
        co, _, _ = brent_panel()
        # Each daily price change compares the current delivery with that same
        # delivery at the prior close. Controls still refer to the quoted CO1.
        prev = co.CO1.mask(co.switch, co.CO2).shift()
        r = 100 * np.log(co.CO1 / prev)
        first = read_bars(CACHE / 'Brent05.csv', '%m/%d/%Y')
        last = read_bars(CACHE / 'Brent16.csv', '%d/%m/%Y')
        bars = first.combine_first(last).sort_index()
        return co.CO1, r, bars, co.switch
    if asset == 'Gold':
        x, bars = gold()
    elif asset == 'ES':
        bars = yahoo(CACHE / 'ES.json', 'ES=F').loc[:'2026-01']
    else:
        bars = ohlc(asset).loc['2005':, COLS]
    return x, 100 * np.log(x / x.shift()), bars, pd.Series(False, index=x.index)


def january_bar(asset, x, bars, pre, event):
    """Open from the same instrument as its own December base. Keep missing opens missing."""
    if pre not in bars.index or event not in bars.index:
        assert (asset in ASSETS[:3] and event.year <= 2005) or (asset == 'Brent' and event.year <= 2005)
        # OANDA's Jan 2005 open is valid. Use the last timed December close.
        if asset in ASSETS[:3] and event.year == 2005:
            base = x.at[pre]
        else:
            return {}
    else:
        base = bars.at[pre, 'close']
    b = bars.loc[event]
    assert b.high > b.low and b.low <= b.open <= b.high, (asset, event, b)
    if asset != 'Gold':
        assert np.isclose(base, x.at[pre]) and np.isclose(b.close, x.at[event]), (asset, event)
    hi, lo, op, end = (100 * (v / base - 1) for v in (b.high, b.low, b.open, b.close))
    return dict(bar_base=base, bar_open=b.open, bar_high=b.high, bar_low=b.low,
                bar_close=b.close, bar_cc_pct=end, high_pct=hi, low_pct=lo, open_pct=op,
                excursion_pct=max(abs(hi), abs(lo)))
