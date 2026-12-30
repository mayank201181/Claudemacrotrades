"""D13 T05 venue clocks and gaps, extended before 1995. External sources in sources.py."""
import os
import sys
from pathlib import Path
import json
import subprocess
import zipfile
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd

from sources import CACHE, ROOT, EQUITY, ETFS, URLS, fetch, mapping

CUT = pd.Timestamp('2026-12-25')
FX = {'TSX': 'CAD', 'Bovespa': 'BRL', 'FTSE 100': 'GBP', 'DAX': 'DEM',
      'CAC 40': 'FRF', 'Euro Stoxx 50': 'EUR', 'SMI': 'CHF', 'Nikkei 225': 'JPY',
      'Hang Seng': 'HKD', 'Shanghai': 'CNY', 'KOSPI': 'KRW', 'TAIEX': 'TWD',
      'Nifty': 'INR', 'ASX 200': 'AUD', 'Straits Times': 'SGD', 'Jakarta': 'IDR'}
FED = {'CAD': 'CA', 'BRL': 'BZ', 'GBP': 'UK', 'CHF': 'SZ', 'JPY': 'JA', 'HKD': 'HK',
       'CNY': 'CH', 'KRW': 'KO', 'TWD': 'TA', 'INR': 'IN', 'AUD': 'AL', 'SGD': 'SI'}


def export(df, name):
    df.to_csv(ROOT / (name + '.csv'), index=False, float_format='%.9g', date_format='%Y-%m-%d')


def calendars():
    """Same holidays as t05_inputs.non_sessions, extending only if supported."""
    f = CACHE / 'closures.json'
    if not f.exists():
        exe = '/workspace/.macro-venv/bin/python'
        py = os.environ.get('CALENDAR_PYTHON', exe if Path(exe).exists() else sys.executable)
        code = """
import exchange_calendars as xc, json, sys, pandas as pd
holidays = {}
for venue in json.loads(sys.argv[1]):
    for start in (1970, 1975, 1980, 1985, 1990, 1993, 1997, 2000, 2005, 2010):
        try:
            start = f'{start}-01-01'
            x = xc.get_calendar(venue, start=start, end='2026-12-25')
            days = pd.bdate_range(start, '2026-12-25').difference(x.sessions)
            holidays[venue] = list(days.strftime('%Y-%m-%d'))
            break
        except ValueError:
            pass
print(json.dumps(holidays))
"""
        venues = sorted({v for _, v in EQUITY.values()})
        f.write_bytes(subprocess.check_output([py, '-B', '-c', code, json.dumps(venues)]))
    return {k: pd.DatetimeIndex(v) for k, v in json.loads(f.read_text()).items()}


def tape(sym, venue, hol, adj=False):
    obj = json.loads((CACHE / sym).read_bytes())['chart']['result'][0]
    idx = pd.to_datetime(obj['timestamp'], unit='s', utc=True)
    idx = idx.tz_convert(obj['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
    raw = pd.DataFrame(obj['indicators']['quote'][0], index=idx)[['close', 'high', 'low']].astype(float)
    if adj:
        adjusted = pd.Series(obj['indicators']['adjclose'][0]['adjclose'], index=idx)
        raw = raw.mul(adjusted / raw.close, axis=0)
    raw = raw.sort_index().loc[:CUT]
    dups = raw.loc[raw.index.duplicated(False)]
    assert not (dups.close.groupby(level=0).nunique() > 1).any(), sym
    raw = raw.loc[~raw.index.duplicated()]
    if sym == '^NSEI':
        hist = pd.read_csv(CACHE / 'nifty_full.csv', index_col='Date', parse_dates=['Date'])
        hist = hist[['Close', 'High', 'Low']].rename(columns=str.lower)
        raw = pd.concat([hist, raw.loc[raw.index > hist.index[-1]]])
    if sym == '^TWII':
        for month in mapping('TWSE_MONTHS'):
            doc = json.loads((CACHE / ('twse_' + month + '.json')).read_bytes())
            verify = {pd.Timestamp(r[0]): float(r[4].replace(',', '')) for r in doc['data']}
            x = raw.loc[raw.index.strftime('%Y%m') == month].reindex(verify)
            x['close'] = pd.Series(verify)
            raw = pd.concat([raw.loc[raw.index.strftime('%Y%m') != month], x]).sort_index()
    closed = raw.index.isin(hol.get(venue, []))
    if sym in ('DX-Y.NYB', '^990100-USD-STRD'):
        closed |= raw.index.dayofweek > 4
    raw = raw.loc[~(raw.close.isna() & closed)]
    assert raw.index.is_unique and raw.index.is_monotonic_increasing
    # Preserve all close rows. Never treat a blank/constant H-L as an observed range.
    bad = ~((raw.high > raw.low) & (raw.low > 0) & (raw.close <= raw.high + .02)
            & (raw.close >= raw.low - .02))
    raw.loc[bad, ['high', 'low']] = np.nan
    return raw


def rates():
    """Official daily USD per index currency. No forward-looking fix date."""
    selected = {}
    with zipfile.ZipFile(CACHE / 'H10.zip') as z, z.open('H10_data.xml') as stream:
        for _, series in ET.iterparse(stream):
            if not series.tag.endswith('}Series'):
                continue
            name = series.get('SERIES_NAME')
            if '.B.' in name or name.endswith('JRXWTFB_N.B'):
                data = {r.get('TIME_PERIOD'): float(r.get('OBS_VALUE')) for r in series
                        if r.tag.endswith('}Obs') and r.get('OBS_STATUS') == 'A'}
                x = pd.Series(data, dtype=float)
                x.index = pd.to_datetime(x.index)
                selected[name] = x.sort_index()
            series.clear()
    ecb = pd.read_csv(CACHE / 'ecb.csv', parse_dates=['TIME_PERIOD'])
    ecb = ecb.pivot(index='TIME_PERIOD', columns='CURRENCY', values='OBS_VALUE').sort_index()
    out = {'EUR': ecb.USD}
    for cc in set(FX.values()) - {'EUR', 'DEM', 'FRF'}:
        ref = (ecb.USD / ecb[cc]).dropna() if cc in ecb else pd.Series(dtype=float)
        if cc in FED:
            direct = cc in ('GBP', 'AUD')
            name = ('RXI$US' if direct else 'RXI') + '_N.B.' + FED[cc]
            hist = selected[name]
            if not direct:
                hist = 1 / hist
            ref = pd.concat([hist.loc[hist.index < ref.index.min()], ref]) if len(ref) else hist
        out[cc] = ref
    # Pre-1999 DEM & FRF are already converted to euro units by the BIS.
    # Fill only history predating the comparable official series (no price stitching).
    countries = {'DEM': 'DE', 'FRF': 'FR', 'IDR': 'ID', 'BRL': 'BR'}
    pieces = []
    for df in pd.read_csv(CACHE / 'bis.zip', usecols=[3,4,5,7,8], chunksize=150000):
        df.columns = ['freq','country','currency','date','quote']
        keep = df.freq.str.startswith('D:') & df.country.str[:2].isin(countries.values())
        pieces.append(df.loc[keep & (df.date >= '1993') & (df.date < '2000')])
    bis = pd.concat(pieces)
    for cc, country in countries.items():
        df = bis.loc[bis.country.str[:2] == country].copy()
        unit = 'EUR' if cc in ('DEM', 'FRF') else cc
        df = df.loc[df.currency.str[:3] == unit]
        idx = pd.to_datetime(df.date)
        hist = pd.Series(1. / df.quote.to_numpy(), index=idx).sort_index().dropna()
        ref = out.get(cc, ecb.USD.dropna())
        out[cc] = pd.concat([hist.loc[hist.index < ref.index.min()], ref], verify_integrity=True)
    return out, selected['V0.JRXWTFB_N.B'], selected['JRXWTFB_N.B']


def dollarize(prices, fx):
    converted = {}
    for name, data in prices.items():
        if name not in FX:
            converted[name] = data
            continue
        # USD returns are marked on local session dates with latest available
        # reference dated no later than that day. No constructed USD high or low.
        rate = fx[FX[name]].dropna().reindex(data.index, method='ffill', tolerance=pd.Timedelta(days=5))
        usd = data.copy()
        usd['close'] *= rate
        usd[['high', 'low']] = np.nan
        converted[name] = usd
    return converted


def load():
    files = fetch()
    hol = calendars()
    local = {name: tape(sym, cal, hol) for name, (sym, cal) in EQUITY.items()}
    etfs = {sym: tape(sym, 'XNYS', hol, adj=True) for sym in ETFS if files[sym]}
    dxy = tape('DX-Y.NYB', 'XNYS', hol).close
    vix = tape('^VIX', 'XNYS', hol).close
    world = tape('^990100-USD-STRD', '', hol).close
    fx, old, broad = rates()
    receipt = []
    used = set(ETFS) | {s for s, _ in EQUITY.values()} | {
        'DX-Y.NYB', '^VIX', '^990100-USD-STRD', 'H10.zip', 'ecb.csv', 'bis.zip', 'tax.html', 'season.html', 'prices.html', 'time.html', 'dollar.html',
        'nifty_full.csv', 'vam.xlsx', 'tsmom.xlsx', 'vam_portfolio.xlsx'}
    used.update([s for s in URLS if s.startswith('twse_')])
    for key in sorted(used):
        if files.get(key):
            rec = json.loads((CACHE / (key + '.metadata')).read_text())
            if key in ETFS or key in {s for s, _ in EQUITY.values()} | {'DX-Y.NYB', '^VIX', '^990100-USD-STRD'}:
                sym = json.loads(files[key].read_bytes())['chart']['result'][0]
                dates = pd.to_datetime(sym['timestamp'], unit='s', utc=True)
                dates = dates.tz_convert(sym['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
                x = pd.Series(sym['indicators']['quote'][0]['close'], index=dates).loc[:CUT]
                rec.update(first=x.first_valid_index(), last=x.last_valid_index(), label=sym['meta'].get('shortName', key).strip())
            receipt.append(rec)
        else:
            receipt.append(dict(key=key, source=URLS[key], label='unavailable'))
    export(pd.DataFrame(receipt), 'sources')
    return local, etfs, dxy, vix, world, dollarize(local, fx), old, broad


if __name__ == '__main__':
    calendars()
