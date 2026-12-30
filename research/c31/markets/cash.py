"""Additional local cash indices and the compact release of US and Japanese rates."""
from __future__ import annotations

from io import BytesIO
import json
from urllib.parse import quote

import numpy as np
import pandas as pd

from .instruments import OHLC
from .benchmarks import prefix_equity

GIT = 'https://raw.githubusercontent.com/'
PSE_OLD = GIT + 'carlo01092/pse/2a6d50754005242ec0f985d49e8a482651570612/json/PSEI.json'
PSE_NEW = GIT + 'alhtb/Stock-Market-Wizard/bc61ecd94cff3fa62d160edf8258bf1c9ef8f96c/data/PSEi.csv'
VN_ARCHIVE = GIT + 'Nguyentandat29112005/VNINDEX/51f36b63153805b144ade73af89e503cd2dc27fe/'
VN_INDEX = VN_ARCHIVE + 'DuLieuLichSu%20VN%20Index%20-%20Ngay.csv'
VND_FX = VN_ARCHIVE + 'Du%CC%9B%CC%83%20lie%CC%A3%CC%82u%20Li%CC%A3ch%20su%CC%9B%CC%89%20USD_VND.csv'
VENUES = {
    'PSEI': ('PSEI.PS', 'Asia/Manila', 'Asia/Manila', 30),
    'VNINDEX': ('^VNINDEX.VN', 'Asia/Bangkok', 'Asia/Ho_Chi_Minh', 0),
}


def csv_archive(fetch, url, date_format):
    x = pd.read_csv(BytesIO(fetch(url)), index_col='Date', parse_dates=['Date'],
                    date_format=date_format, thousands=',')
    x.columns = x.columns.str.lower()
    x = x.rename(columns={'price': 'close'})[OHLC].astype(float).sort_index()
    if not x.index.is_unique or x.index.hasnans:
        raise ValueError('Duplicate or missing archive dates')
    return x


def index_hours(frame, minute):
    """Take the last trading slot. A lunch placeholder cannot supply a close."""
    frame = frame.loc[(frame.index.minute == minute) & frame.index.hour.isin(range(9, 15))]
    if not frame.index.is_unique:
        raise ValueError('Duplicate cash slots')
    frame = frame.dropna(subset=OHLC).sort_index()
    group = frame.groupby(frame.index.normalize())
    daily = group.agg(dict(open='first', high='max', low='min', close='last'))
    valid = frame.index[frame.index.hour == 14].normalize()
    # VN has no continuous trading at noon. Manila's 12:30 interval includes
    # its afternoon restart. Preserve a close even if an earlier slot is absent.
    required = [9, 10, 11, 13, 14] if minute == 0 else [9, 10, 11, 12, 13, 14]
    size = frame.loc[frame.index.hour.isin(required)].groupby(level=0).size()
    complete = size.groupby(size.index.normalize()).sum().reindex(daily.index).eq(len(required))
    daily.loc[~complete, ['high', 'low']] = np.nan
    daily.loc[~daily.index.isin(frame.index[frame.index.hour == 9].normalize()), 'open'] = np.nan
    return daily.loc[daily.index.isin(valid)]


def local_index(symbol, readers, checks, diagnostics):
    fetch, s = readers.other_fetch, readers.other_sources
    if symbol == 'KOSDAQ':
        x, meta, _ = fetch.chart('^KQ11')
        if meta['instrumentType'] != 'INDEX' or meta['exchangeTimezoneName'] != 'Asia/Seoul':
            raise ValueError('Unexpected KOSDAQ feed')
        x['segment'] = 'Yahoo_KOSDAQ'
        clock = ('Asia/Seoul', 15, 30)
    else:
        ticker, source_zone, timezone, minute = VENUES[symbol]
        fetch_url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + quote(ticker, safe='')
        doc = json.loads(fetch.get(fetch_url + '?interval=1h&range=729d'))['chart']['result'][0]
        meta = doc['meta']
        if (meta['symbol'] != ticker or meta['exchangeTimezoneName'] != source_zone
                or meta['instrumentType'] != 'INDEX' or meta['dataGranularity'] not in {'1h', '60m'}):
            raise ValueError(f'Wrong index or timezone for {ticker}')
        idx = pd.to_datetime(doc['timestamp'], unit='s', utc=True).tz_convert(timezone).tz_localize(None)
        raw = pd.DataFrame(doc['indicators']['quote'][0], index=idx, dtype=float)
        recent = index_hours(raw, minute).loc[:fetch.DAY].assign(segment='Yahoo_H1_cash')
        if symbol == 'PSEI':
            old = json.loads(fetch.get(PSE_OLD))
            index = pd.to_datetime(old['t'], unit='s', utc=True).tz_convert(timezone).tz_localize(None)
            early = pd.DataFrame({k: old[k[0]] for k in OHLC}, index=index.normalize())
            archive = csv_archive(fetch.get, PSE_NEW, '%m/%d/%Y')
            if diagnostics:
                s.compare(checks, symbol, 'carlo01092 vs alhtb', early.close, archive.close)
            archive = pd.concat([early.loc[early.index < archive.index[0]].assign(segment='PSE_early'),
                                 archive.assign(segment='PSE_cash')], verify_integrity=True)
        else:
            archive = csv_archive(fetch.get, VN_INDEX, '%Y-%m-%d').assign(segment='VN_cash')
        if diagnostics:
            s.compare(checks, symbol, 'Yahoo last slot vs historical cash', recent.close, archive.close)
        if recent.index.min() > archive.index.max() or recent.index.max() < fetch.DAY - pd.Timedelta(days=5):
            raise ValueError(f'Cash feed lost overlap or end coverage for {ticker}')
        x = pd.concat([archive, recent.loc[recent.index > archive.index[-1]]], verify_integrity=True)
        clock = (timezone, 15, minute)
    x, _ = s.clean(symbol, x)
    wick = np.maximum(x.high - x[['open', 'close']].max(axis=1),
                      x[['open', 'close']].min(axis=1) - x.low)
    x.loc[wick.gt(.25 * x.close), ['high', 'low']] = np.nan
    x['clock'] = s.stamp(*clock)['clock']
    return x


def core_rates(readers, compare, checks):
    """Same segments as C28 without the unrelated Treasury and European downloads."""
    s = readers.other_sources
    q, meta, _ = s.chart(s.TICKERS['US10Y'])
    if meta['instrumentType'] != 'INDEX' or meta['exchangeTimezoneName'] != 'America/Chicago':
        raise ValueError('Cboe Treasury index metadata')
    q[OHLC] = (q[OHLC] * 100).round(4)
    yield 'US10Y', (q.assign(segment='Cboe_TNX'), [], '')
    curve, urls = s.official(s.rates._jp)
    base = (curve[10] * 100).round(7)
    x, extra = s.with_cash('JP10Y', base, 'MoF', checks, compare)
    yield 'JP10Y', (x, urls + extra, '')

# Later upload from the same TOPIX archivist as C28. A separate check includes
# the final 2026-12-25 cash session. Use no tracker ETF or forward-filled tail.
TOPIX = (GIT + 'keroppa88/chart0/883df5e174d638223028e6eee5a4ff139b6558e8/' +
         quote('collector/data/pricedata/TOPIX (東証株価指数).csv'))
TOPIX_REF = (GIT + 'raylia529/market-indicators-dashboard/'
             '63f6b4c22d712d1af98315a0429ba73b6bccfee9/data/topix.csv')
NIFTY_OLD = (GIT + 'fidamuneer/Exploratory-Data-Analysis-of-Nifty-50-Market-Trends-Returns-'
             'and-Volatility-2000-2026-/28b4b251cb3663c023542754ea90dfbea95513ee/'
             'Nifty_50_index_data_1.xlsx')


def extend_index(symbol, readers, checks, diagnostics):
    f, s = readers.other_fetch, readers.other_sources
    if symbol == 'TOPIX':
        x = csv_archive(f.get, TOPIX, '%Y-%m-%d').assign(segment='TOPIX_chart0')
        if diagnostics:
            ref = pd.read_csv(BytesIO(f.get(TOPIX_REF)), index_col='date', parse_dates=True)
            s.compare(checks, symbol, 'chart0 vs raylia529', x.close, ref.value)
        x = prefix_equity(symbol, x, readers, checks, diagnostics)
    elif symbol == 'SX5E':
        current, _, _ = s.exchange(symbol, checks)
        x = prefix_equity(symbol, current, readers, checks, diagnostics)
    elif symbol == 'NIFTY':
        # Use only the index vendor fields. Ignore all workbook calculations.
        old = pd.read_excel(BytesIO(f.get(NIFTY_OLD)), usecols=['DATE', 'OPEN', 'HIGH', 'LOW', 'CLOSE'])
        old.columns = old.columns.str.lower()
        old = old.set_index('date').sort_index()
        if not old.index.is_unique or old.index.hasnans:
            raise ValueError('Ambiguous NIFTY archive date')
        current, _, _ = s.exchange(symbol, checks)
        if diagnostics:
            s.compare(checks, symbol, 'fidamuneer vs ^NSEI', old.close, current.close)
        prefix = old.loc[old.index < current.index.min()].assign(segment='NIFTY_early')
        x = pd.concat([prefix, current], verify_integrity=True)
    else:
        raise ValueError(symbol)
    x, _ = s.clean(symbol, x)
    x['clock'] = s.stamp(*s.CLOCK_MAP[symbol])['clock']
    return x
