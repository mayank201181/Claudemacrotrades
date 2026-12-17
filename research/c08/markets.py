"""Build the C08 non-FX library and the two online equity-event calendars.

Run from the repository root. Raw responses and market histories stay ignored.
No outcomes are computed by this builder.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
RAW = CACHE / "markets"
sys.path.insert(0, str(HERE.parents[1]))

from analogs import markets as cash, rates
from history.release_clock import _swiss_month
from hybrid import transport
from research.c08 import rates_extra, snapshots
from scripts.freshness import is_session

ANALOGS = json.loads(snapshots.REFS.read_text())["analogs-data"]
END = snapshots.END
CLOCK = END.tz_localize('UTC') + pd.Timedelta(hours=23, minutes=59)
NIKKEI_INDEX = "https://indexes.nikkei.co.jp/en/nkave/archives/data"
NIKKEI_MONTH = "https://indexes.nikkei.co.jp/en/nkave/statistics/dataload?"
ECB = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?startPeriod=2004&format=csvdata"

def digest(data):
    return hashlib.sha256(data).hexdigest()


class Captures:
    """Immutable URL-keyed cache, with integrity checks during every replay."""

    def __init__(self, fetch=False):
        self.fetch = fetch
        self.session = requests.Session()
        self.receipts = {}
        (RAW / 'raw').mkdir(exist_ok=True, parents=True)

    def get(self, key, url):
        target = RAW / 'raw' / digest(url.encode())
        receipt = target.with_suffix('.json')
        if not receipt.exists():
            if not self.fetch:
                raise FileNotFoundError(url)
            if '.finance.yahoo.com' in url:
                body = transport.get_bytes(url, timeout=30)
            else:
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                body = response.content
            if not body:
                raise ValueError(f"Empty response for {key}")
            meta = dict(url=url, sha256=digest(body), fetched=pd.Timestamp.now(tz='UTC').isoformat())
            target.write_bytes(body)
            receipt.write_text(json.dumps(meta, sort_keys=True))
        body = target.read_bytes()
        meta = json.loads(receipt.read_text())
        if meta['url'] != url or meta['sha256'] != digest(body):
            raise ValueError(f"Receipt mismatch for {key}")
        self.receipts[key] = meta
        return body, pd.Timestamp(meta['fetched'])

    def read(self, url):
        return BytesIO(self.get(digest(url.encode()), url)[0])


def nikkei(store):
    """C04 cash_nikkei.py, extending the weekly app's explicit start boundary."""
    listing, _ = store.get("nikkei_index", NIKKEI_INDEX)
    years = [int(y) for y in re.findall(rb'<option value="(\d{4})"', listing)]
    if not years:
        raise ValueError("No Nikkei archive years")
    boundary = pd.Timestamp(cash._FLOORS['NKY'])
    months = pd.period_range(str(min(years)), boundary, freq="M")
    rows = []
    for month in months:
        url = NIKKEI_MONTH + urlencode(dict(list="daily", year=month.year, month=month.month))
        for attempt in range(3):
            try:
                if store.fetch and not (RAW / 'raw' / digest(url.encode())).exists():
                    time.sleep(.6)
                body, _ = store.get("nikkei_" + month.strftime("%Y%m"), url)
                break
            except requests.RequestException as e:
                if attempt == 2 or (e.response is not None and e.response.status_code in (401, 403, 429)):
                    raise
                time.sleep(2**attempt)
        trs = re.findall(r"<tr>(.*?)</tr>", body.decode(), flags=re.S)
        cells = [re.findall(r"<td>(.*?)</td>", row, flags=re.S) for row in trs]
        valid = [r for r in cells if len(r) == 5]
        if not valid and rows:
            raise ValueError(f"No Nikkei data for {month}")
        if not all(pd.Timestamp(d.replace('/', ' ')).to_period('M') == month for d, *_ in valid):
            raise ValueError("Nikkei archive month mismatch")
        rows.extend(valid)
    frame = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    frame.index = pd.to_datetime(frame.pop("date"), format="%b/%d/%Y")
    frame = frame.replace(",", "", regex=True).apply(pd.to_numeric, errors="coerce").sort_index()
    if not frame.index.is_unique or frame.close.isna().any():
        raise ValueError("Invalid Nikkei tape")
    return frame


EQUITIES = {
    "SPX": "USA", "NDX": "USA", "SX5E": "EMU", "DAX": "DEU", "FTSE": "GBR",
    "NKY": "JPN", "TOPIX": "JPN", "KOSPI": "KOR", "TAIEX": "TWN", "HSI": "HKG",
    "HSCEI": "HKG", "CSI300": "CHN", "NIFTY": "IND", "ASX200": "AUS",
    "JKSE": "IDN", "SET": "THA", "TSX": "CAN", "SMI": "CHE", "NZX50": "NZL",
    "STI": "SGP", "KLSE": "MYS", "BOVESPA": "BRA", "MXX": "MEX", "JSE40": "ZAF",
    "OMX30": "SWE", "OSEBX": "NOR", "AEX": "NLD", "IBEX": "ESP",
    "CAC": "FRA", "FTSEMIB": "ITA", "SHCOMP": "CHN",
    "PSEI": "PHL", "IPSA": "CHL", "VNINDEX": "VNM",
}
OTHER = ('VIX', 'BRENT', 'GOLD', 'COPPER')
COLUMNS = ['high', 'low', 'close']


def chart(store, symbol):
    """Refresh the identical C04 instrument, retaining supported intraday ranges."""
    day = min(END, pd.Timestamp(cash.expected(symbol, CLOCK)))
    value, label = cash._one(store, symbol, day, CLOCK)
    frame, _, _ = cash._chart(store, symbol, CLOCK)
    frame = frame.reindex(index=value.index, columns=COLUMNS)
    frame['close'] = value
    return frame, label


# All mirrors are pinned. Only their input fields are read.
GIT = 'https://raw.githubusercontent.com/'
SOURCES = {k: GIT + path for k, path in {
    'TOPIX': ('kohta-MGU/2026_DataVisualization/7215388021cf5863ff69bac551d10f34df8877f1/'
              'Lecture06/topix.csv'),
    'TAIEX': 'Mia1688/TW_VIX_CBAS/b49f2093060ba70a0338a92d38fa39ef8fa4192e/data/taiex.csv',
    'NIFTY': ('nishanthreddyr24-netizen/nifty50-volatility-var/8153d4ad65878f669891597afb76aedcd596b7d0/'
              'data/processed/nifty50_nse_1990_2026.csv'),
    'KOSPI': ('Tristan-Burr/garch-modeling-financial-crises/'
              '98cf1799bd22ff7395d66c2d20c569ad5901d0c8/Data/KOSPI.csv'),
    'CSI300': ('dongzhaohe321418-lab/csi300-spmo-index/c85b24f1f6ed69e8b615ebbe42f7e66b29b4c830/'
               'output/performance/csi300_ohlc.csv'),
    'CSIext': ('okankoken/Copper_Prediction_with_Machine_Learning/6c85e7313e274e3940759e5c66e7f188ed0aba4f/'
               'data/raw/equities/China_CSI300_Historical_Data.csv'),
    'SET': ('taminggg1-cmyk/Research/46abdebbf72c74841428eb76903c22dd5530544e/'
            'data/raw_fetched/YAHOO_set_index.csv'),
    'PSEI': ('jerickgarcia271/Machine-Learning-Based-Forecasting-of-the-PSEi/'
             '4aa9f13927a4f00b31edeec319dd03f125f7233d/psei_data%20%281%29.csv'),
    'IPSA': ('okankoken/Copper_Prediction_with_Machine_Learning/6c85e7313e274e3940759e5c66e7f188ed0aba4f/'
             'data/raw/equities/Chile_IPSA_Historical_Data.csv'),
    'VNINDEX': ('FTU-kudo/VN_Index_and_MA_ratio_analysis/9bcd41752ae452d884a298fab33fb0035955660c/'
                'data/index_ohlcv.csv'),
    'gov': 'danielprudhomme/fx-yields-2y/155254a99b88206e47d5b2c93a57f1d7f0762478/yields2y.json',
    'IN2Y': ('adityashukla2615/sovereigndesk/e59bf2eb2ac3cebb039a739494d97cd1191ca023/'
             'data/seed/fbil/gsec/par/2Y.csv'),
}.items()}


def reference(symbol):
    """Invert the C04 public close and calendar codecs, without a numba dependency."""
    full = json.loads(snapshots.blob("analogs-data", "index.json"))
    info = next(r for r in full['universe'] if r['symbol'] == symbol)
    body = snapshots.blob("analogs-data", f"assets/{symbol}.json")
    if not info.get('packed') or digest(body) != info['rev']:
        raise ValueError("Unexpected C04 asset")
    record = json.loads(body)['data']
    spec, hist = record['dates'], record['history']
    raw = np.frombuffer(base64.b64decode(spec['gaps'], validate=True), "u1")
    delta = np.column_stack((raw >> 4, raw & 15)).ravel().astype(int)[:spec['count']-1]
    delta[delta == 15] = spec['breaks']
    idx = pd.DatetimeIndex(np.datetime64(spec['start'], 'D') + np.r_[0, delta.cumsum()])
    encoded = np.frombuffer(base64.b64decode(hist['data'], validate=True), '<i4')
    if (len(idx) != info['n'] or len(idx) != len(encoded) or encoded[-1] != 0
            or min(delta) <= 0 or str(idx[-1].date()) != info['last']
            or record['legs'] != [symbol] or hist['codec'] not in ('log', 'bp')):
        raise ValueError("Invalid packed tape")
    x = pd.Series(encoded * hist['step'], index=idx)
    return np.exp(x) if hist['codec'] == 'log' else x / 100


def check_overlap(x, y, *, bp=False, tolerance=1.e-5, fraction=.97, minimum=100):
    """Compare after removing a single constant scale or yield origin."""
    d = (x - y if bp else x / y).dropna()
    shift = d.median()
    err = (d - shift if bp else d / shift - 1).abs()
    good = int((err <= tolerance).sum())
    if len(err) < minimum or good < fraction * len(err):
        raise ValueError(f"Failed overlap {x.name}: {good} of {len(err)} agree")
    return good, len(err), shift


def us3m(store):
    # Same Federal Reserve and Treasury captures as the C04 2Y and 10Y.
    old = pd.read_csv(store.read(rates.FED), skiprows=5, na_values=['ND'])
    fed = rates._dated(old, 'Time Period', '%Y-%m-%d', {'RIFLGFCM03_N.B': '3m'})['3m']
    parts = []
    for block in ("1990-2023", *range(2024, END.year + 1)):
        df = pd.read_csv(store.read(rates.TREASURY + f'par-yield-curve-rates-{block}.csv'))
        df.columns = df.columns.str.lower()
        parts.append(rates._dated(df, 'date', '%m/%d/%Y', {'3 mo': '3m'})['3m'])
    par = pd.concat(parts, verify_integrity=True).sort_index()
    if (fed - par).abs().dropna().median() > 1e-10:
        raise ValueError('US3M scale mismatch')
    return pd.concat([fed[fed.index < par.index[0]], par])


def yield_series(store):
    """Official series in percent. Every observation has its own availability date."""
    us = rates._us(store.read, END.date())
    src = rates.TREASURY + 'par-yield-curve-rates-1990-2023.csv'
    for name, x in [('US3M', us3m(store)), ('US2Y', us[2]), ('US10Y', us[10])]:
        yield name, x, src, 'Federal Reserve H.15 followed by Treasury par', 'USA'
    for cc, load, src in [('JP', rates._jp, rates.MOF + 'historical/jgbcme_all.csv'),
                          ('AU', rates._au, rates.RBA + 'f2-data.csv')]:
        x = load(store.read, END.date())[2].loc[:pd.Timestamp(rates._published(cc, CLOCK))]
        yield cc + '2Y', x, src, rates.SOURCES[cc], {'JP': 'JPN', 'AU': 'AUS'}[cc]
    ecb = pd.read_csv(store.read(ECB), usecols=['TIME_PERIOD', 'OBS_VALUE', 'DATA_TYPE_FM'])
    if set(ecb.DATA_TYPE_FM) != {'SR_2Y'}:
        raise ValueError('Unexpected ECB tenor')
    x = ecb.set_index(pd.DatetimeIndex(ecb.TIME_PERIOD)).OBS_VALUE.dropna()
    yield 'EU2Y', x, ECB, 'ECB AAA euro area fitted spot', 'EMU'
    # The JSON holds observations. The CSV in the same archive carries values
    # across empty days and is expressly excluded.
    obs = json.load(store.read(SOURCES['gov']))
    for currency, name, country, provider in (
        ('EUR', 'DE2Y', 'DEU', 'Bundesbank Svensson spot'),
        ('GBP', 'UK2Y', 'GBR', 'Bank of England nominal spot'),
        ('NZD', 'NZ2Y', 'NZL', 'RBNZ B2 government'),
        ('CAD', 'CA2Y', 'CAN', 'Bank of Canada benchmark'),
        ('CHF', 'CH2Y', 'CHE', 'SNB spot, monthly publication'),
    ):
        t, y = zip(*obs[currency])
        x = pd.Series(y, index=pd.DatetimeIndex(t), dtype=float)
        yield name, x, SOURCES['gov'], provider + ' via pinned FX Yields observations', country
    body = store.read(SOURCES['IN2Y']).getvalue()
    manifest = json.load(store.read(SOURCES['IN2Y'].split('fbil/')[0]+'manifest.json'))
    info = next(row for row in manifest['series'] if row['series_id'] == 'fbil/gsec/par/2Y')
    if digest(body) != info['sha256'] or info['frequency'] != 'D' or info['units'] != '%':
        raise ValueError('FBIL source changed')
    x = pd.read_csv(BytesIO(body), index_col='date', parse_dates=True).value
    # Earlier dates are scattered meeting windows. Retain only the daily block.
    x = x.loc[x.index[x.index.to_series().diff().dt.days.gt(14)][-1]:]
    yield 'IN2Y', x, SOURCES['IN2Y'], 'FBIL G-sec par via SovereignDesk seed', 'IND'
    yield from rates_extra.asian_nodes(store, snapshots.SEED)


def known_dates(symbol, index):
    """End-of-day, conservative publication dates for confirmation comparisons."""
    d = index.to_series()
    if symbol in {'US2Y', 'US3M', 'US10Y'}:
        # 18:00 NY (after the FX roll). Before Treasury coverage use C04's
        # conservative H.15 convention. Later add a day for use by other assets.
        return d + pd.to_timedelta(np.where(d.dt.year < 1990, 14, 1), unit='D')
    if symbol == 'AU2Y':
        # C04 curves_source._au_publication with the desk's NSW holidays.
        holidays = {x for y in range(index.min().year, index.max().year+2)
                    for x in rates._closed('AU', y)}
        calendar = np.busdaycalendar(holidays=np.array(sorted(holidays), dtype='datetime64[D]'))
        start = index.to_numpy(dtype='datetime64[D]') + np.timedelta64(1, 'D')
        earliest = pd.DatetimeIndex(np.busday_offset(start, 1, 'forward', busdaycal=calendar))
        friday = earliest + pd.to_timedelta((4-earliest.weekday) % 7, unit='D')
        publish = np.busday_offset(friday.to_numpy(dtype='datetime64[D]'), 0, 'forward', busdaycal=calendar)
        return pd.Series(pd.to_datetime(publish), index=index)
    if symbol in {'JP2Y', 'UK2Y'}:
        cc = symbol[:2]
        def business_after(day):
            day = day.date() + rates.DAY
            while day.weekday() >= 5 or day in rates._closed(cc, day.year):
                day += rates.DAY
            return pd.Timestamp(day)
        out = d.map(business_after)
        if cc == 'JP':
            # C04 rates_source.py, based on MOF's p220226 and p220623 notices.
            out = out.clip(lower=pd.Timestamp('2010-03-02'))
            out.loc[d < '2002-08-01'] = pd.Timestamp('2010-06-23')
        else:
            out.loc[(out.dt.date > rates.BOE_LAST) & (out.dt.date < rates.BOE_RETURN)] = pd.Timestamp(rates.BOE_RETURN)
        return out
    if symbol == 'CH2Y':
        first = d + pd.offsets.MonthBegin()
        releases = {v: pd.Timestamp(_swiss_month(v.date())[0]) for v in pd.Index(first).unique()}
        return first.map(releases)
    schedules = {'EU2Y': ('XECB', 1), 'DE2Y': ('DE', 1), 'CA2Y': ('CAD', 1), 'NZ2Y': ('NZD', 3),
                 'SG2Y': ('SGD', 1), 'CN2Y': ('CNY', 1), 'ID2Y': ('IDR', 1), 'KR2Y': ('KRW', 1)}
    if symbol in schedules:
        cal, days = schedules[symbol]

        def after(t):
            day = t.date()
            for _ in range(days):
                day += rates.DAY
                # The Eastmoney archive imposes at least one weekday's delay
                # even for Chinese interbank make-up sessions at weekends.
                while not is_session(cal, day) or (symbol == 'CN2Y' and day.weekday() >= 5):
                    day += rates.DAY
            return pd.Timestamp(day)

        return d.map(after)
    if symbol == 'IN2Y':
        return d + pd.Timedelta(days=14)
    if symbol not in EQUITIES and symbol not in OTHER:
        raise ValueError('No publication clock for ' + symbol)
    return d


def mirror(store, key):
    """Restrict secondary archives to observed local index OHLC."""
    raw = store.read(SOURCES[key])
    fmt = {'TOPIX': '%Y/%m/%d', 'KOSPI': '%d/%m/%Y', 'IPSA': '%m/%d/%Y',
           'PSEI': '%m/%d/%Y', 'CSIext': '%m/%d/%Y'}.get(key, '%Y-%m-%d')
    frame = pd.read_csv(raw, thousands=',')
    frame.columns = frame.columns.str.lower()
    if key == 'VNINDEX':
        frame = frame[frame.code.eq(key)].rename(columns={'time': 'date'})
    if key == 'TAIEX' and set(frame.source) != {'TWSE'}:
        raise ValueError('Unexpected TAIEX quotes')
    if key == 'NIFTY' and set(frame['index name']) != {'NIFTY 50'}:
        raise ValueError('Unexpected index')
    frame.index = pd.DatetimeIndex(pd.to_datetime(frame.pop('date'), format=fmt))
    frame = frame.rename(columns={'price': 'close', 'set_index': 'close'})
    frame = frame.reindex(columns=COLUMNS).dropna(subset=['close']).sort_index().loc[:END].astype(float)
    if key == 'NIFTY':
        # NSE launch cited in the same commit's src/exp/config.py. Ignore reconstructed dates.
        frame = frame.loc['1996-04-22':]
    if key == 'IPSA':
        frame = frame[frame.index.weekday < 5]
    if not frame.index.is_unique or frame.index.hasnans or not frame.close.gt(0).all():
        raise ValueError('Bad mirror ' + key)
    return frame


def audit_ranges(frame):
    frame = frame.copy()
    valid = (frame.high.gt(frame.low) & frame.low.gt(0) &
             frame.close.between(frame.low, frame.high))
    frame.loc[~valid, ['high', 'low']] = np.nan
    return frame


def prior_close(store, symbol):
    """Recover only the prior closing field when both interval responses verify it."""
    values = []
    for interval in ('1m', '5m'):
        intraday, meta, captured = cash._chart(store, symbol, CLOCK, interval)
        zone = meta['exchangeTimezoneName']
        stamp = pd.Timestamp(meta['regularMarketTime'], unit='s', tz='UTC').tz_convert(zone)
        prior = float(meta['previousClose'])
        checks = intraday[intraday.index.normalize() == END]
        if (stamp.tz_localize(None).normalize() != END + pd.Timedelta(days=1) or stamp > captured
                or len(checks) < 30 or not checks.low.min() <= prior <= checks.high.max()
                or not np.isclose(meta['fulldayPrice']-meta['fulldayChange'], prior, rtol=1e-6)):
            return None
        values.append(prior)
    if np.isclose(*values, rtol=1e-6):
        return values[0]


def market_prices(store):
    for symbol in (*OTHER, *EQUITIES):
        match = ''
        if symbol in cash.MARKETS:
            frame, label = chart(store, symbol)
            is_asia = cash.MARKETS[symbol][1] in {'KR', 'SG', 'CN', 'HK', 'AU'}
            if frame.index[-1] < END and is_asia and symbol not in ('TAIEX',):
                # Intraday metadata can be missing or stale. In either case,
                # retain the existing endpoint, never a quote from a later session.
                try:
                    last = prior_close(store, symbol)
                except (OSError, KeyError, ValueError, TypeError):
                    last = None
                if last is not None:
                    frame.loc[END, 'close'] = last
                    label += ' + prior close on 1m and 5m'
            good, total, _ = check_overlap(frame.close, reference(symbol), tolerance=1e-5)
            match = f'{good}/{total}'
            url = store.receipts[symbol]['url']
            link = pd.Series(url, index=frame.index)
            if '1m' in label and frame.index[-1] == END:
                link.iloc[-1] = store.receipts['5m/' + symbol]['url']
        else:
            frame = mirror(store, symbol)
            link = pd.Series(SOURCES[symbol], index=frame.index)
            label = {
                'CSI300': 'CSI published index, rebased OHLC archive + manual close extension',
                'TOPIX': 'C04 TOPIX cash reference archive',
                'SET': 'Archived Yahoo ^SET.BK closing index',
                'PSEI': 'Archived PSEi Composite, Investing manual input',
                'IPSA': 'Archived Chile IPSA, Investing manual input',
                'VNINDEX': 'HOSE VNINDEX via Yuanta archive',
            }[symbol]
        if symbol == 'NKY':
            old = nikkei(store).reindex(columns=COLUMNS)
            check_overlap(old.close, frame.close, minimum=10, fraction=.8, tolerance=.0001)
            old = old[old.index < frame.index[0]]
            old_links = pd.Series([NIKKEI_MONTH + urlencode(dict(list='daily', year=t.year, month=t.month))
                                   for t in old.index], index=old.index)
            frame, link = pd.concat([old, frame]), pd.concat([old_links, link])
            label = 'Nikkei monthly archive + C04 ^N225 and Nikkei close'
            if 'publisher_NKY' in store.receipts:
                link.loc[END] = store.receipts['publisher_NKY']['url']
        if symbol in ('KOSPI', 'TAIEX', 'NIFTY'):
            archive = mirror(store, symbol)
            good, total, ratio = check_overlap(frame.close, archive.close, fraction=.99)
            if abs(ratio-1) > .0001:
                raise ValueError('Different units at cash extension')
            if symbol == 'TAIEX':
                # Prefer the exchange archive, including real Saturday sessions,
                # and attach ranges only to verified same-price observations.
                use = archive.index.intersection(frame.index)
                same = use[np.isclose(frame.close.loc[use], archive.close.loc[use], rtol=1e-5)]
                archive.loc[same, ['high', 'low']] = frame.loc[same, ['high', 'low']]
                frame = archive
                link = pd.Series(SOURCES[symbol], index=frame.index)
                label = 'TWSE published closes via pinned archive and matching C04 ranges'
            else:
                prefix = archive[archive.index < frame.index[0]]
                # Keep original Korean Saturday sessions during the early
                # six-day trading week. Preserve subsequent C04 weekdays.
                if symbol == 'KOSPI':
                    saturday = archive[(archive.index.weekday == 5) & (archive.index >= frame.index[0])]
                    prefix = pd.concat([prefix, saturday])
                else:
                    # The archive contains actually observed NSE weekend sessions
                    # (e.g. festival trading), gaps persist outside its coverage.
                    weekend = archive[(archive.index.weekday >= 5) & (archive.index >= frame.index[0])]
                    prefix = pd.concat([prefix, weekend])
                link = pd.concat([pd.Series(SOURCES[symbol], index=prefix.index), link]).sort_index()
                frame = pd.concat([prefix, frame]).sort_index()
                label += ' + archived ' + ('NSE' if symbol == 'NIFTY' else 'KOSPI') + ' prefix and weekends'
            label += f' ({good}/{total} common closes within 0.1 bp)'
        if symbol == 'CSI300':
            quotes = mirror(store, 'CSIext')
            good, total, ratio = check_overlap(quotes.close, frame.close, fraction=.99, tolerance=1e-5)
            # Remove the archival rebasing in one constant multiple. No
            # reconstructed days. Use the more recent source after the splice.
            frame = frame * ratio
            future = quotes[quotes.index > frame.index[-1]]
            frame = pd.concat([frame, future])
            link = pd.concat([link, pd.Series(SOURCES['CSIext'], index=future.index)])
            label += f' ({good}/{total} scaled common closes within 0.1 bp)'
        frame = audit_ranges(frame)
        if not frame.index.equals(link.index) or not frame.index.is_unique or frame.close.isna().any():
            raise ValueError('Inconsistent market ' + symbol)
        yield symbol, frame, link, label, match


def drawdowns(symbol, series, sources, threshold):
    """One-pass episodes. An event row never changes after its recognition date."""
    idx, x = series.index, series.to_numpy(dtype=float)
    if threshold not in (10, 15) or not series.index.equals(sources.index):
        raise ValueError('Invalid equity threshold or sources')
    prior20 = series.rolling(20).max().shift().to_numpy()
    family, episode = f'equity{threshold}', 0
    high, low, segment = 0, None, 0
    restart = np.r_[False, np.diff(idx.to_numpy(dtype='datetime64[D]')).astype(int) > 30]

    def row(event, when, known, duration=''):
        return dict(economy=EQUITIES[symbol], family=family, instrument=symbol, event=event,
                    date=idx[when].date(), known=idx[known].date(), source=sources.iat[when],
                    episode=f'{symbol}_{threshold}_{episode:03d}', threshold=threshold,
                    peak_to_trough_sessions=duration)

    for i, value in enumerate(x):
        if restart[i]:
            # A continuous 20-close high cannot cross a long coverage break.
            high, low, segment = i, None, i
        if low is None:
            if value >= x[high]:
                high = i
            elif value <= x[high] * (1 - threshold / 100):
                episode += 1
                low = i
                yield row('peak', high, i)
        elif value <= x[low]:
            low = i
        elif i - segment >= 20 and value > prior20[i]:
            duration = low - high
            yield row('trough', low, i, duration)
            yield row('stabilisation', i, i, duration)
            high, low = i, None


def verify_episodes(symbol, series, sources, threshold, rows, rng):
    """Independently find the first crossing and the first breakout in each spell."""
    idx = series.index
    values = series.to_numpy()
    dates = np.array(idx.date)
    marks = []

    def record(event, at, ready, duration=''):
        marks.append((event, dates[at], dates[ready], sources.iat[at], duration))

    # Date gaps break a tape. The high window is local to its tape but can
    # include observations before the start of a new drawdown episode.
    starts = np.flatnonzero(idx.to_series().diff().dt.days.gt(30))
    for a, b in zip(np.r_[0, starts], np.r_[starts, len(idx)], strict=True):
        breakouts = np.empty(0, dtype=int)
        if b - a > 20:
            windows = np.lib.stride_tricks.sliding_window_view(values[a:b], 21)
            breakouts = a + 20 + np.flatnonzero(windows[:, -1] > windows[:, :-1].max(axis=1))
        cursor = a
        while cursor < b:
            z = values[cursor:b]
            draw = np.flatnonzero(z <= np.maximum.accumulate(z) * (1 - threshold / 100))
            if not len(draw):
                break
            crossed = cursor + draw[0]
            top = crossed - 1 - np.argmax(values[cursor:crossed][::-1])
            record('peak', top, crossed)
            eligible = breakouts[breakouts > crossed]
            if not len(eligible):
                break
            resume = eligible[0]
            bottom = resume - 1 - np.argmin(values[crossed:resume][::-1])
            record('trough', bottom, resume, bottom - top)
            record('stabilisation', resume, resume, bottom - top)
            cursor = resume
    fields = ('event', 'date', 'known', 'source', 'peak_to_trough_sessions')
    if [tuple(r[k] for k in fields) for r in rows] != marks:
        raise ValueError(f'Independent calendar audit failed for {symbol}/{threshold}')
    # Prefix test on both sides of a seeded recognition date.
    if rows:
        chosen = rows[rng.integers(len(rows))]['known']
        loc = idx.get_loc(pd.Timestamp(chosen))
        for n in (loc, loc + 1):
            before = list(drawdowns(symbol, series.iloc[:n], sources.iloc[:n], threshold))
            if before != [r for r in rows if r['known'] <= dates[n - 1]]:
                raise ValueError(f'Calendar prefix changed for {symbol}/{threshold}')


def save_market_tables(store):
    history, known, history_links, rows = {}, {}, {}, []

    def add(symbol, country, kind, frame, link, label, overlap):
        idx = frame.index
        if not (idx.is_unique and idx.is_monotonic_increasing and idx.max() <= END
                and np.isfinite(frame.close).all() and idx.equals(link.index)):
            raise ValueError('Invalid rows for ' + symbol)
        history[symbol] = frame
        history_links[symbol] = link
        known[symbol] = known_dates(symbol, idx)
        if (known[symbol].to_numpy() < idx.to_numpy()).any() or known[symbol].isna().any():
            raise ValueError('Early publication ' + symbol)
        first = link.iloc[0] if symbol != 'NKY' else NIKKEI_INDEX
        last = link.iloc[-1]
        fingerprint = frame.assign(available=known[symbol]).rename_axis('date').to_csv(date_format='%Y-%m-%d')
        rows.append(dict(instrument=symbol, economy=country, kind=kind,
                         first=idx[0].date(), last=idx[-1].date(), n=len(frame),
                         age_days=int((END - idx[-1]).days),
                         available_through=idx[known[symbol].le(END)][-1].date(),
                         high_low_n=int(frame.high.count()), longest_gap_days=int(idx.to_series().diff().dt.days.max()),
                         c04_agree_common=overlap, feed=label, first_source=first,
                         last_source=last if first != last else '', sha256=digest(fingerprint.encode())))
    for symbol, x, src, label, country in yield_series(store):
        x = x.loc[:END]
        overlap = ''
        if symbol in {'US2Y', 'US10Y', 'JP2Y', 'AU2Y'}:
            good, total, _ = check_overlap(x, reference(symbol), bp=True)
            overlap = f'{good}/{total}'
        frame = x.rename('close').to_frame().reindex(columns=COLUMNS)
        link = pd.Series(src, index=x.index)
        if symbol == 'KR2Y' and not all(is_session('KRW', t.date()) for t in x.index):
            raise ValueError('Korean yield on a closed day')
        if symbol.startswith('US'):
            link.loc[link.index.year < 1990] = rates.FED
            for year in range(2024, END.year + 1):
                link.loc[link.index.year == year] = rates.TREASURY + f'par-yield-curve-rates-{year}.csv'
        elif symbol == 'AU2Y':
            link.iloc[0] = rates.AU_ARCHIVE
        elif symbol == 'JP2Y':
            link.iloc[-1] = rates.MOF + 'jgbcme.csv'
        add(symbol, country, 'yield_pct', frame, link, label, overlap)
    for symbol, frame, link, label, overlap in market_prices(store):
        kind = 'equity' if symbol in EQUITIES else ('volatility' if symbol == 'VIX' else 'future')
        add(symbol, EQUITIES.get(symbol, 'USA'), kind, frame, link, label, overlap)
    files = {}
    for field in COLUMNS + ['available']:
        data = known if field == 'available' else {k: v[field] for k, v in history.items()}
        name = 'markets' if field == 'close' else f'markets_{field}'
        table = pd.DataFrame(data).sort_index().rename_axis('date')
        files[CACHE / f'{name}.csv'] = table.to_csv(date_format='%Y-%m-%d').encode()
    events, rng = [], np.random.default_rng(snapshots.SEED)
    for symbol in EQUITIES:
        for threshold in (15, 10):
            args = (symbol, history[symbol].close, history_links[symbol], threshold)
            subset = list(drawdowns(*args))
            verify_episodes(*args, subset, rng)
            events.extend(subset)
    calendar = pd.DataFrame(events)
    coverage = pd.DataFrame(rows)
    for threshold in (15, 10):
        for tag in ('peak', 'stabilisation'):
            subset = calendar.query('event == @tag and threshold == @threshold')
            n = coverage.instrument.map(subset.groupby('instrument').size())
            coverage[tag + str(threshold)] = n.where(~coverage.instrument.isin(EQUITIES), n.fillna(0)).astype('Int64')
    if ((calendar.date > calendar.known).any() or calendar.duplicated(['episode', 'event']).any()
            or not calendar.source.str.startswith('https://').all()):
        raise ValueError('Invalid calendar')
    (HERE / 'events').mkdir(exist_ok=True)
    files[HERE / 'events/equity.csv'] = calendar.to_csv(index=False).encode()
    files[HERE / 'markets_coverage.csv'] = coverage.to_csv(index=False).encode()
    changes = [p for p in files if not p.exists() or p.read_bytes() != files[p]]
    if (HERE / 'manifest.json').exists() and any(p.exists() for p in changes):
        raise ValueError('Regenerated inputs differ from the frozen market study')
    for target in changes:
        temporary = RAW / (target.name + '.tmp')
        temporary.write_bytes(files[target])
        temporary.replace(target)
    (RAW / 'used.json').write_text(json.dumps(store.receipts, indent=2, sort_keys=True) + '\n')
    print(f'{len(coverage)} market series, {len(calendar)} calendar rows')
    return calendar, coverage


DEFINITIONS = """### Equity calendar and market dates

- [Coverage](markets_coverage.csv) maps indices to economies. Use observed local index closes, including documented weekend sessions. JKSE is the Jakarta Composite (JCI). DAX is the performance index. Treat the published histories as descriptive and keep the early SPX predecessor history. No price interpolation. Gaps longer than 30 calendar days reset the state and the high window.
- Run each index separately at 15% (main) and 10% (sensitivity). Track the highest close from the start or the preceding stabilisation, taking the last tie. The first close at least that far below the high fixes the peak. Its `date` is the high date, its `known` is that first threshold close.
- After the breach keep the lowest close since the breach, taking the last tie. The first subsequent close strictly above the maximum of the preceding 20 observed closes fixes the trough and is the stabilisation. Require all 20 prices. The window can extend before the peak. Give the trough its low date and the stabilisation its own date. Both become known on the stabilisation close. Only those two rows carry peak-to-trough length in observed session intervals.
- Restart the high at the stabilisation close even below the old peak. This allows separate declines within a longer bear market. Retain every confirmed episode. A later new low cannot erase an earlier stabilisation. An incomplete episode contributes its confirmed peak only.
- Keep market-date comparisons distinct from publication dates. The ignored availability panel indexes the original observations, with the earliest use dates per `markets.py` and [market notes](markets_notes.md). Rates are in percentage points. A market-date difference uses actual observations. Brent, gold and copper are front futures with vendor roll gaps. Ranges must be positive and contain the close, otherwise leave both ends missing.
- SG2Y is the MAS SGS benchmark. CN2Y uses the dated ChinaBond two-year node, then an Eastmoney secondary proxy matching all overlapping dates at the same maturity. ID2Y is the published PHEI government curve point. KR2Y is a thin ECOS Treasury archive, excluded from desk proxy selection. All four use an assumed one-local-business-day delay, no earlier than the next weekday for China. Preserve Chinese interbank weekend observations. No rate is interpolated.
"""


def write_notes(events, coverage):
    """Report source coverage and recognition checks only."""
    (CACHE / 'markets_def.md').write_text(DEFINITIONS)
    revisions = json.loads(snapshots.REFS.read_text())
    repo = 'https://github.com/mayank201181/Claudemacrotrades/blob/'
    base = repo + revisions['astra/c04-analogs'] + '/research/c04/'
    covered = coverage.loc[coverage.c04_agree_common.ne('')]
    good, checked = covered.c04_agree_common.str.split('/', expand=True).astype(int).sum().tolist()
    counts = (events.groupby(['threshold', 'event']).size().unstack('event', fill_value=0))
    selected = coverage.set_index('instrument')
    ages = coverage[coverage.age_days.gt(0)].sort_values(['age_days', 'instrument'], ascending=[False, True])
    gaps = coverage[coverage.longest_gap_days.gt(30)]
    out = [
        '# Non-FX histories and equity turns', '',
        f'**DESCRIPTIVE · {END.date()} cut.** {len(EQUITIES)} cash indices in {len(set(EQUITIES.values()))} '
        f'economies, {coverage.kind.eq("yield_pct").sum()} yields, VIX and '
        f'{coverage.kind.eq("future").sum()} futures. [Coverage](markets_coverage.csv) gives the observed '
        'sample, valid ranges, source links, latest observation eligible for confirmation, counts and SHA-256 '
        'of each dated high, low, close and availability table.', '',
        '| Decline | Confirmed peaks | Troughs | Stabilisations | Open episodes |',
        '|---|---:|---:|---:|---:|',
    ]
    for threshold in (15, 10):
        c = counts.loc[threshold]
        out.append(f'| ≥{threshold}% | {c.peak:,} | {c.trough:,} | {c.stabilisation:,} | {c.peak - c.trough:,} |')
    out.extend([
        '',
        f'An independent scan of cumulative highs and sliding windows recovered all {len(events):,} '
        f'[calendar entries](events/equity.csv), including the first recognition dates. Prefix replays '
        f'immediately before and on a seeded recognition day in each of {events.groupby(["instrument", "family"]).ngroups} '
        'index and threshold combinations produced identical known rows. The threshold samples overlap. '
        'An economy can have multiple indices and an index can have several declines before it regains a former high.',
        '', '## Cash indices and futures', '',
        f'- Reuse [C04 cash histories]({base}cash_notes.md) and its same-instrument Yahoo Finance reader. '
        'Require a completed exchange session. Drop invalid closes and repeats from the third identical '
        'close in that source. For an absent daily endpoint use only a verified closing field checked on '
        'one- and five-minute captures. For Asian prior-close fields both intervals must agree with the '
        'provider’s reported change and span that price on the prior session. The high and low remain '
        'empty where the range cannot be verified. The Cboe download was unreachable, so the VIX index '
        'comes from the same Yahoo feed. All histories reflect the latest vendor version. Early index '
        'backcasts and recalculations can differ from what was seen at the time.',
        f'- Compare common dates to the [pinned C04 packed histories]({repo}{ANALOGS}/index.json) '
        f'before adding longer archives. Check the asset digest first. Across {len(covered)} instruments, '
        f'{good:,} of {checked:,} common observations match after removing a constant scale or yield origin '
        'within 0.1 bp relative or 0.001 bp of yield. The field `c04_agree_common` gives the individual '
        'numerators and denominators. One available close per date enters the screen.',
        f'- Restore the early [Nikkei monthly archive]({NIKKEI_INDEX}) as in C04. Keep the published Korean, '
        'Taiwanese, Japanese and Indian weekend sessions in equity dating. Use the [NSE Nifty archive]'
        f'({SOURCES["NIFTY"]}) from launch. The KOSPI extension comes from Tristan Burr (2026), '
        '[Multi-Crisis Quantitative Volatility Framework](https://github.com/Tristan-Burr/garch-modeling-financial-crises) '
        '(MIT). Require at least 99% of common closes within 0.1 bp after checking units. The longer Euro '
        'Stoxx file missed that agreement threshold and contained weekend records. Keep the C04 Euro Stoxx '
        'sample. DAX includes reinvested dividends. SPX includes predecessor data.',
        f'- The TWSE endpoint could not be reached. Use [TWSE FMTQIK via Mia1688]({SOURCES["TAIEX"]}) '
        'and attach C04 ranges only where closes agree. Yahoo Japan and the exchange archive did not yield '
        f'a full TOPIX tape. Use C04’s [cash reference file]({SOURCES["TOPIX"]}). The CSI website was '
        'unreachable and the daily quote returned a snapshot. Use the [published CSI 300 cash OHLC]'
        f'({SOURCES["CSI300"]}) in a constant rebasing, then append later dates from '
        f'[an independent archive]({SOURCES["CSIext"]}) only after at least 99% overlap agreement to 0.1 bp '
        'on a single scale. The archive’s model portfolio is excluded.',
        '- SET and PSEi lacked usable long public daily chart responses. The exchange and Investing endpoints '
        'were unreachable. Use the archived Yahoo SET close, archived PSEi and IPSA histories and Yuanta '
        'VNINDEX observations linked in the coverage file. Exclude a restricted SET high and low archive. '
        'The public mirrors show observations, with no guarantee of completeness or original publication time. '
        'Only derived calendar and summary data are distributed. Publisher terms still apply.',
        '- Use Brent BZ=F, gold GC=F and copper HG=F. A change can reflect a contract roll. '
        'No attempt to splice spot markets into those histories. US denotes the futures venue.',
        '', '## Rate clocks and gaps', '',
        f'- Follow [C04 sovereign curves]({base}curves_notes.md) and [release schedules]'
        '(../../history/release_times.md). The [Federal Reserve H.15]'
        f'({rates.FED}) prefix uses a conservative 14 calendar days. From 1990 apply one calendar day '
        'to Treasury par yields because scheduled publication can follow the 17:00 New York roll. '
        'The same sources supply the three-month node. Yields in the cache are percentage points.',
        f'- The [Ministry of Finance]({rates.MOF}qa.htm) reports Japanese constant maturities. '
        f'The [historical release notices]({base}rates_notes.md) bound early backfills. '
        'Use the next Japanese banking day, no earlier than 2010-03-02. For observations before 2002-08-01 '
        'use 2010-06-23. Earlier Japanese history can enter market-date comparisons. Stale backfills '
        'cannot generate desk turns. RBA F2 is weekly. Require two intervening NSW business days through the Friday '
        'release, postponing a holiday Friday to the next business day.',
        f'- The [ECB AAA two-year spot curve]({ECB}) uses the next TARGET day. The BoE historical '
        'workbook returned HTTP 403. The Bundesbank, Bank of Canada, SNB and RBNZ endpoints were '
        'unreachable. Use the [pinned official-source mirror]('
        + SOURCES['gov'].replace('yields2y.json', 'README.md') + ') with observed rows from JSON only. '
        'Exclude its forward-filled CSV. The UK nominal spot curve and Canadian benchmark use the next '
        'local business day. The Swiss curve is released in monthly batches on the first banking day of '
        'the new month. For German Svensson and New Zealand government observations assume one and three '
        'local business days respectively. The latter archive updates by hand. Actual historical posting '
        'times for the mirror are unknown.',
        f'- [FBIL via SovereignDesk]({SOURCES["IN2Y"]}) supplies the Indian par curve. Verify its seed '
        'digest and use the contiguous daily block after the last break exceeding 14 calendar days. '
        'Allow 14 calendar days for use. These schedule buffers are assumptions where exact historical '
        'times are unavailable. Revisions could still affect comparisons.',
        '- MAS and ChinaBond were unreachable directly. Use the archived [MAS SGS daily benchmark]'
        f'({rates_extra.SG_ARCHIVE}) and check it against [another MAS export]({rates_extra.SG_CHECK}). '
        'The SGS methodology changes around 2000 from modal closing bid prices to average closing bid rates. '
        f'{selected.loc["SG2Y", "feed"]}.',
        '- Read the two-year node in the [archived ChinaBond annual sheets]'
        f'({selected.loc["CN2Y", "first_source"]}) before appending later dates from the [secondary archive]'
        f'({rates_extra.CN_SECONDARY}). {selected.loc["CN2Y", "feed"]}. '
        'The direct Eastmoney data service was unreachable. Retain observed interbank weekend dates. '
        'Assume one local business day for both SG2Y and CN2Y, never before the following weekday in China. '
        'These are publication proxies. The historical posting times and revisions are unknown.',
        '- Use the Indonesia Government Securities Yield Curve in [Leonardo Valentino Kosasih’s archive]'
        f'(https://github.com/{rates_extra.PHEI_REPO}/tree/{rates_extra.PHEI_REV}). '
        'Read the two-year IBPA yield, converted to percentage points. Discard the archive’s calculated '
        'spot rates. Verify every file against its Git object and check the tenor and units against '
        'a seeded sample of dated PHEI table captures using Poppler. '
        f'{selected.loc["ID2Y", "feed"]}. Assume one Indonesian business day before use.',
        '- The Korean Treasury site was unreachable and a longer mirror restricted reuse. Use only observed '
        f'dates in the [ECOS archive]({rates_extra.KR_BASE}store.json), verify the two-year series code '
        f'and [recent reports]({rates_extra.KR_BASE}latest.json) and exclude holiday carries. '
        f'{selected.loc["KR2Y", "feed"]}. The {selected.loc["KR2Y", "n"]} observations from '
        f'{selected.loc["KR2Y", "first"]} are too few for desk proxy selection. '
        'Allow one Korean business day before use.',
        '- AsianBondsOnline, TPEx, ThaiBMA and the Bank of Thailand rate portal were unreachable. The '
        f'[TPEx mirror]({rates_extra.TW_SHORT}) stops in 2024 with long unchanged runs and negligible '
        'overlap with the New York USDTWD history. No usable comparable two-year archives for Taiwan or '
        'Thailand. No replacement with a different tenor or a synthetic curve point.',
    ])
    for r in gaps.itertuples():
        out.append(f'- {r.instrument} has a gap of {r.longest_gap_days:,} calendar days between observed dates.')
    out.extend([
        '', '## Endpoints preceding the cut', '',
        'Age measures calendar days since the final observation. Weekends, local holidays, publication '
        'schedules and archive limits all contribute. For confirmation, the latest eligible observation can be earlier.',
        '', '| Instrument | Final observation | Age in days |', '|---|---|---:|',
    ])
    out.extend(f'| {r.instrument} | {r.last} | {r.age_days} |' for r in ages.itertuples())
    out.extend([
        '', '## Replay', '',
        'At the repository root run `python research/c08/markets.py --fetch` with the '
        '[pinned revisions](revisions.json) available locally. For an offline audit run '
        '`python research/c08/markets.py --replay` with the same private cache. Receipts verify response '
        'bytes. Fresh downloads can differ because vendors revise history and intraday endpoints roll. '
        'The builder checks regenerated files against the frozen study before replacing any existing inputs.',
        '',
    ])
    (HERE / 'markets_notes.md').write_text('\n'.join(out))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fetch', action='store_true', help='Fetch missing responses, keeping any existing receipts')
    mode.add_argument('--replay', action='store_true', help='Require all raw responses locally')
    args = parser.parse_args()
    write_notes(*save_market_tables(Captures(fetch=args.fetch)))
