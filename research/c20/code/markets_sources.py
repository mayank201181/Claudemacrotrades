"""C20. Public price inputs. Keep raw files only in .cache/market.

Script mode downloads using release timestamps only. 'prepare' optionally warms
the Dukascopy cache directly from the two calendar sources, before any scoring.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import csv
import json
from pathlib import Path
import sys
import time
from urllib.parse import quote, urlencode

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'market'
CACHE.mkdir(exist_ok=True, parents=True)
TABLES = ROOT / 'tables'
TABLES.mkdir(exist_ok=True)
EVENTS = ROOT / '.cache' / 'market_events.csv'
LAST = pd.Timestamp('2026-12-25', tz='UTC')  # exclusive
NY = 'America/New_York'
D = pd.Timedelta(days=1)
H = pd.Timedelta(hours=1)
DUKA = 'https://freeserv.dukascopy.com/2.0/index.php?'
NAMES = {'JPY': 'USD/JPY', 'AUD': 'AUD/USD', 'CNH': 'USD/CNH', 'Copper CFD': 'COPPER.CMD/USD'}
START = {'JPY': '2007-01-01', 'AUD': '2007-01-01', 'CNH': '2012-06-26', 'Copper CFD': '2011-01-01'}
GIT = 'https://api.github.com/repos/'
FUT = 'nl2992/MATH5360_Final_Project/contents/data/'
WILDER = 'DexWilder/algo-lab/contents/data/processed/'
CARVER = 'robcarver17/pysystemtrade/contents/data/futures/'
FIVE = 'xinlut/fx_dataset/contents/'
AUSSIE = 'AUDUSD/AUDUSD%20(2007-2023)%20Timeframe%20(5M-H-D-W-M).zip'
PIN = {
    AUSSIE: ('EPSOFT/Database-Currency-Pair/contents/', 'd34d6497b2fcf9e2f1b6ea13fd2ed22f4ad708ea', '5e03351a53cb74c42d23d53b1617cbd485e3925d0893a62eb4f09b3ee949e7bc'),
    'data/USD_CNH/USD_CNH_S5_2013.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', 'c11086b2b15a455f67ccf94da9d5ad9ed8d9e3bbbf6ac2f1b9fc99bae3b6853c'),
    'data/USD_CNH/USD_CNH_S5_2014.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', '681fafaf88bb7abccebd75612f324988067743aee465443ef743b01e0840cf8f'),
    'data/USD_CNH/USD_CNH_S5_2015.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', 'a334e8e7569e46c603d9136e62541dd675be38eb74dc280f96c9b7091761a9b2'),
    'data/USD_JPY/USD_JPY_S5_2007.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', '081dc96e7b07bdc34d6dba9c3a427f81c8b226eaa20eb26328e893ced392dbf7'),
    'data/USD_JPY/USD_JPY_S5_2008.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', '8398e9bd42b48663681a0b4e34e6032635bc5b048954417c9ba99387c42527b0'),
    'data/USD_JPY/USD_JPY_S5_2009.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', 'bb951f61d6dddba78d56248a5a3576cbe979f70c2aedbcd5c37e65a92c657923'),
    'data/USD_JPY/USD_JPY_S5_2010.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', 'c0a285fd7a49fb9aeaec8499338c5ccf0118fc66f45d00786eb278698ea43120'),
    'data/USD_JPY/USD_JPY_S5_2011.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', '8629d1fbb392f92bc285a164a47707d0eef873def6bee2e31fa5958b8f318b2f'),
    'data/USD_JPY/USD_JPY_S5_2012.zip': (FIVE, '9f0c71614109c2ec64649dc5fac4be82be950b93', '20a6af4b5fde81cb3f6450448c74e5172aed36d389642abfd39864847c5dde4f'),
    'TY-5minHLV.csv': (FUT, '51afcb113e2139577df1b1408463231b2e1e0eaf', 'f27735447d748b6602fcd478d486ec6a3d81a1bd9cba9adadb9acfe825096a79'),
    'DX-5minHLV.csv': (FUT, '51afcb113e2139577df1b1408463231b2e1e0eaf', '2580ac396396439ebc17bc8a02d5945c232982debeb39708de9903d4d60dd2f8'),
    'ZN_5m.csv': (WILDER, '3d4a27fdb14982ba25fee2dac2f05a0a071eba83', '4cb7d2552028d278bb023b977fcdfeb2b2a924d04395c8a4e78b5f1f64cfdaf0'),
    'ZN_5m.json': (WILDER, '3d4a27fdb14982ba25fee2dac2f05a0a071eba83', '5c5f92da955a7e0aab7db0dcae40dbdefe4d213dcbc9b10acae198dca6069609'),
    '6E_5m.csv': (WILDER, '3d4a27fdb14982ba25fee2dac2f05a0a071eba83', '130a37e835d2181071e4f8dccc072be4ec271f410029ab5c7e19c7764512de81'),
    '6E_5m.json': (WILDER, '3d4a27fdb14982ba25fee2dac2f05a0a071eba83', '14e446011a9c5558341d509343241899336a36bb369b310b7a8a521e51174cbf'),
    'multiple_prices_csv/JGB.csv': (CARVER, 'bbf5cf823e16be1cca27493a94099eb8cf33f6e7', '2f12c32c5430ea740b56ab8379a57682626c3fb2f1a5ed05337d584a9548e9da'),
    'csvconfig/instrumentconfig.csv': (CARVER, 'bbf5cf823e16be1cca27493a94099eb8cf33f6e7', '33d4cecb6eacebf8400e23727036b28cfead50b7c74030f28487e0c119a5776b'),
}


def sources():
    """Fixed market sources. Yahoo bars are subject to provider retention."""
    urls = {k.replace('/', '_'): GIT + prefix + k + '?ref=' + ref for k, (prefix, ref, _) in PIN.items()}
    urls['mof.csv'] = 'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv'
    for code in ('ko', 'in'):
        urls[f'h10_{code}.html'] = f'https://www.federalreserve.gov/releases/h10/hist/dat00_{code}.htm'
    for symbol in ['CNH=X', 'KRW=X', 'INR=X', 'DX-Y.NYB', '^KS11', '^NSEI', '^HSCE', '^TNX', 'HG=F']:
        for freq, start in [('1d', 1136073600), ('1h', 1735603200), ('5m', 1793232000)]:
            if symbol == 'CNH=X' and freq != '1h':
                continue
            if symbol in ('KRW=X', 'INR=X') and freq == '1d':
                continue  # daily FX vendor labels do not certify the 17:00 NY roll
            if freq != '1d' and symbol in ['^KS11', '^NSEI', '^HSCE']:
                continue  # cash shut immediately before these reports
            if freq == '1h' and symbol in ('^TNX', 'DX-Y.NYB'):
                continue
            url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + quote(symbol)
            urls[symbol + '_' + freq + '.json'] = url + f'?period1={start}&period2={int(LAST.timestamp())}&interval={freq}'
    return urls


def chart_url(asset, width, end):
    """The chart API returns bar-open timestamps in ms UTC, latest first."""
    n = 5000 if width == 1 else 3600
    return DUKA + urlencode(dict(path='chart/json3', instrument=NAMES[asset], offer_side='BID',
        interval=f'{width}MIN', time_direction='P', last_update=int(end.timestamp() * 1000),
        limit=n, splits='true', stocks='true', jsonp='c20chart'))


def chart_rows(raw):
    raw = raw.strip()
    if not (raw.startswith(b'c20chart(') and raw.endswith(b');')):
        raise ValueError('invalid chart envelope')
    return json.loads(raw[9:-2])


def chart_jobs(calendar):
    """Combine nearby release windows. Include prior same-clock control days."""
    jobs = {}
    for asset in NAMES:
        country = 'jp' if asset == 'JPY' else 'cn'
        stamp = calendar.loc[calendar.release.str.startswith(country), 'time_utc']
        stamp = stamp.loc[(stamp >= pd.Timestamp(START[asset], tz='UTC')) & (stamp < LAST)]
        stamp = sorted(set(stamp))
        # Japanese 23:50 UTC observations belong to the next Tokyo session.
        groups = []
        for t in stamp:
            if not groups or t - groups[-1][0] > 4 * D:
                groups.append([])
            groups[-1].append(t)
        for group in groups:
            for width in (5, 1):
                values = [t for t in group if (t.minute % 5 == 0) == (width == 5)]
                if not values:
                    continue
                if width == 5:
                    ends = [max(values).ceil('h') + 2 * H]
                else:
                    # One-minute data cover irregular historical clocks. Pull
                    # the preceding week as well for the same-clock controls.
                    base = {t.normalize() + 4 * H if t.hour < 3 else t.ceil('h') + 2 * H for t in values}
                    ends = sorted({t - n * D for t in base for n in (0, 3, 6)})
                for end in ends:
                    key = f"{asset.split()[0]}_{width}m_{end:%Y-%m-%d-%H}.chart"
                    jobs[key] = chart_url(asset, width, end)
    # Newer data first within release priority. All dated panels are prespecified.
    return dict(sorted(jobs.items(), key=lambda x: x[0].split('_')[-1], reverse=True))


def hour_jobs():
    """Long dated FX history. Derive each close on the New York local clock."""
    jobs = {}
    for asset in ('JPY', 'AUD', 'CNH'):
        until = LAST
        while until >= pd.Timestamp(START[asset], tz='UTC') - 7 * D:
            name = f"{asset}_60m_{until:%Y-%m-%d-%H}.chart"
            jobs[name] = DUKA + urlencode(dict(path='chart/json3', instrument=NAMES[asset],
                offer_side='BID', interval='1HOUR', time_direction='P',
                last_update=int(until.timestamp() * 1000), limit=5000, splits='true',
                stocks='true', jsonp='c20chart'))
            until -= 200 * D
    return jobs


def get(job):
    name, url = job
    path = CACHE / name
    if path.is_file():
        return 'cached'
    h = {'User-Agent': 'Mozilla/5.0'}
    if url.startswith(GIT):
        h['Accept'] = 'application/vnd.github.raw+json'
    if url.startswith(DUKA):
        h['Referer'] = 'https://freeserv.dukascopy.com/'
    status = 'error'
    for attempt in range(3):
        try:
            r = requests.get(url, headers=h, timeout=35 if url.startswith(DUKA) else 90)
            status = str(r.status_code)
            if r.ok and r.content:
                if url.startswith(DUKA):
                    chart_rows(r.content)
                elif 'yahoo.com' in url:
                    assert r.json()['chart']['result'][0]['timestamp']
                elif url.startswith(GIT):
                    pin = next(item for k, item in PIN.items() if k.replace('/', '_') == name)
                    assert sha256(r.content).hexdigest() == pin[2]
                path.write_bytes(r.content)
                return 'ok'
            if r.status_code in (400, 404, 410):
                break
            if r.status_code == 429:
                time.sleep(int(r.headers.get('Retry-After', 30)))
                continue
        except (requests.RequestException, ValueError, KeyError) as exc:
            status = type(exc).__name__
        time.sleep(2 ** attempt)
    return status


def fetch(jobs):
    counts = {}
    with ThreadPoolExecutor(max_workers=2) as ex:
        for n, (name, status) in enumerate(zip(jobs, ex.map(get, jobs.items())), start=1):
            counts[status] = counts.get(status, 0) + 1
            if status not in ('cached', 'ok'):
                print('Unavailable', name, status, flush=True)
            if n % 40 == 0:
                print(n, len(jobs), counts, flush=True)
    print(len(jobs), counts, flush=True)


def manifest(jobs):
    rows = []
    for name, url in jobs.items():
        p = CACHE / name
        record = dict(file=name, url=url, status='missing')
        if p.exists():
            b = p.read_bytes()
            stamp = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).replace(microsecond=0)
            record.update(sha256=sha256(b).hexdigest(), fetched_utc=stamp.isoformat(), size=len(b),
                          status='ok' if not name.endswith('.chart') or chart_rows(b) else 'no bars')
        rows.append(record)
    pd.DataFrame(rows).to_csv(TABLES / 'market_sources.csv', index=False)


def prepare():
    """Optional prefetch of raw quotes using no outcome information."""
    rows = []
    with (ROOT / '.cache/ff.csv').open() as f:
        for r in csv.reader(f):
            if (r[1], r[3]) in {('JPY', 'Prelim Industrial Production m/m'), ('JPY', 'Retail Sales y/y'),
                                  ('CNY', 'Manufacturing PMI'), ('CNY', 'Non-Manufacturing PMI')}:
                rows.append(('jp' if r[1] == 'JPY' else 'cn', pd.Timestamp(r[0])))
    rows.append(('jp', pd.Timestamp('2026-11-29T23:50Z')))
    return pd.DataFrame(rows, columns=['release', 'time_utc'])


if __name__ == '__main__':
    if sys.argv[1:] == ['prepare']:
        events = prepare()
    else:
        events = pd.read_csv(EVENTS, usecols=['release', 'time_utc'])
        events['time_utc'] = pd.to_datetime(events.time_utc, utc=True)
    fetch({**sources(), **chart_jobs(events), **hour_jobs()})
