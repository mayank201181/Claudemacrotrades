"""D12b 1. Public data readers, adapted from D12 t5_inputs, t6_inputs and common."""
import base64
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import time
from urllib.parse import urlparse
import warnings

import exchange_calendars as xc
import pandas as pd
import requests

from shared import CACHE, TABLES, d12

RAW = CACHE / 'i1'
RAW.mkdir(exist_ok=True)
MANIFEST = pd.read_csv(TABLES / 'i1_sources.csv').set_index('file')
END = pd.Timestamp('2026-12-25')
PEERS = {'KOSPI': ('^KS11', 'XKRX', 'kospi'), 'TAIEX': ('^TWII', 'XTAI', 'twse'),
         'Nikkei 225': ('^N225', 'XTKS', 'nkx'), 'SET': (None, 'XBKK', 'set'),
         'TOPIX': (None, 'XTKS', None)}


@lru_cache(None)
def raw(name):
    rec = MANIFEST.loc[name]
    file = RAW / name
    url = urlparse(rec.url)
    assert url.scheme == 'https' and file.parent == RAW
    assert url.hostname in {'query1.finance.yahoo.com', 'raw.githubusercontent.com',
                            'api.github.com', 'www.twse.com.tw'}
    if not file.exists():
        if url.hostname == 'www.twse.com.tw':
            time.sleep(1.5)
        headers = {'User-Agent': 'Mozilla/5.0'}
        if name.startswith('bloomberg_raw'):
            headers['Accept'] = 'application/vnd.github.raw+json'
        response = requests.get(rec.url, headers=headers, allow_redirects=False, timeout=40)
        response.raise_for_status()
        assert response.status_code == 200
        body = response.content
        if url.hostname == 'api.github.com' and body.lstrip().startswith(b'{') and not name.startswith('bloomberg_raw'):
            assert response.json()['encoding'] == 'base64'
            body = base64.b64decode(response.json()['content'])
        file.write_bytes(body)
    body = file.read_bytes()
    if hashlib.sha256(body).hexdigest() != rec.sha256:
        if url.hostname in {'query1.finance.yahoo.com', 'www.twse.com.tw'}:
            warnings.warn(f'{name}: public payload changed. Check the new ledger against the saved one.')
        else:
            raise ValueError('Pinned input changed: ' + name)
    return body


@lru_cache(None)
def yahoo(symbol):
    key, = [k for k in MANIFEST.index if k.split('_')[0].removesuffix('.json') == symbol]
    data, = json.loads(raw(key))['chart']['result']
    assert data['meta']['symbol'] == symbol
    local = pd.to_datetime(data['timestamp'], unit='s', utc=True)
    days = local.tz_convert(data['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
    assert days.is_unique and days.is_monotonic_increasing
    return pd.Series(data['indicators']['quote'][0]['close'], index=days).round(2).loc[:END]


def read(name, fmt='%Y-%m-%d'):
    p = pd.read_csv(BytesIO(raw(name)), index_col=0)
    p.index = pd.to_datetime(p.index, format=fmt)
    p = p.loc[p.index.notna()].sort_index()
    assert p.index.is_unique
    return p


def nifty():
    """Replicate D12's actual NSE sessions, including weekend observations."""
    old = pd.read_csv(BytesIO(raw('t5_nse_official.csv')), index_col='Date', parse_dates=['Date'])
    assert old['Index Name'].eq('NIFTY 50').all()
    old = old[['High', 'Low', 'Close']].loc['1999':]
    last = pd.read_csv(BytesIO(raw('t5_latest.csv')), index_col='date', parse_dates=['date'])
    last = last.loc[last.key == 'Nifty 50', 'close']
    overlap = old.index.intersection(last.index)
    assert len(overlap) >= 185 and last.loc[overlap].equals(old.Close.loc[overlap])
    nse = pd.concat([old, last.loc['2026-11':].rename('Close').to_frame()])
    assert nse.index.is_monotonic_increasing and nse.index.is_unique
    assert nse.index[-1] == pd.Timestamp('2026-12-24') and nse.Close.notna().all()
    return nse


def oil():
    """Use one source at both endpoints. No return across a data-provider seam."""
    archive = read('t6_Brent(CO).csv', '%d/%m/%Y')
    return {'early': read('early.csv', '%m/%d/%Y').Price, 'CO1': archive.CO1,
            'CO2': archive.CO2, 'BZ': yahoo('BZ=F')}


def full_curve():
    """Public export labelled as unadjusted generic Brent PX_LAST for both ranks."""
    fields = ['brent_1', 'brent_2']
    mapping = pd.read_csv(BytesIO(raw('bloomberg_raw_metadata.csv')), index_col='friendly_name')
    assert mapping.loc[fields, 'bloomberg_ticker'].tolist() == ['CO1 Comdty', 'CO2 Comdty']
    assert mapping.loc[fields, 'field'].eq('PX_LAST').all()
    px = pd.read_csv(BytesIO(raw('bloomberg_raw.csv')), usecols=['date', *fields],
                     index_col='date', parse_dates=['date'])
    assert px.index.is_unique and px.index.is_monotonic_increasing
    return px


def peer_data(name):
    """Primary and independent same-index checks. No ETF or futures substitutions."""
    symbol, calendar, key = PEERS[name]
    if name == 'TOPIX':
        old = read('topix_old.csv', '%Y/%m/%d').iloc[:, -1]
        middle = read('topix_mid.csv', '%Y/%m/%d').Close
        recent = read('topix_latest.csv')['index']
        for a, b in [(old, middle), (middle, recent)]:
            common = a.index.intersection(b.index)
            assert len(common) > 200 and (a[common] - b[common]).abs().median() < .02
        px = pd.concat([old.loc[:'2004'], middle.loc['2005':'2024'], recent.loc['2025':]])
        check = old.loc['2005':].combine_first(recent.loc[:'2024'])
    else:
        px = yahoo(symbol) if symbol else read('set.csv').price.round(2)
        check = read(key + '_check.csv').Zamkniecie.round(2)
        if name == 'KOSPI':
            check = check.combine_first(read('ks2.csv')['종가'])
        if name == 'SET':
            check = check.combine_first(read('set_recent.csv', '%d/%m/%Y')['Set Index'])
            dated = pd.read_csv(BytesIO(raw('setA.csv')), index_col='时间', parse_dates=['时间'])
            for d in ['2023-01-03', '2024-01-02']:
                assert check.loc[d] == dated.loc[d, '收盘']
    sessions = xc.get_calendar(calendar, start='2001-11-01', end='2026-02-01').sessions
    return px, check, sessions


def scan():
    return pd.read_csv(BytesIO(d12('tables/t5_windows.csv')), index_col='january').loc[:2026]


if __name__ == '__main__':
    for source in MANIFEST.index:
        raw(source)
