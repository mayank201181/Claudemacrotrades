"""D05 public market inputs. Run from research/d05. No credentials or redirects."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import quote, urlparse
import pandas as pd
import requests

C12 = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
C03 = '9d8052a742960f610468e3fbab950ae261984177'
SRC = Path('work/research/c12/code')
CACHE = Path('work/markets')
OUTPUT = Path('work/prices')
END = pd.Timestamp('2026-12-18')
YAHOO = {'DXY': 'DX-Y.NYB', 'SPX': '^GSPC', 'NDX': '^NDX', 'SOX': '^SOX',
         'Gold': 'GC=F', 'Brent': 'BZ=F', 'USDJPY': 'JPY=X', 'EURUSD': 'EURUSD=X',
         'AUDUSD': 'AUDUSD=X', 'USDKRW': 'KRW=X'}
HOSTS = {'raw.githubusercontent.com', 'www.federalreserve.gov', 'home.treasury.gov',
         'query1.finance.yahoo.com', 'www.cftc.gov', 'www.eia.gov'}


def snapshots():
    """Materialise only the C12 code/data and C03 tables actually used, by object ID."""
    c12 = ['events.csv'] + ['code/' + file for file in (
        'fx.py', 'tff.py', 'early_fx.py', 'fx_series.csv', 'fx_sources.csv',
        'early_sources.csv', 'asia_exclusions.csv', 'rates_pins.csv',
        'tff_calendar.csv', 'tff_inputs.csv')]
    c03 = ['events.csv', 'reaction_table.csv'] + ['code/' + file for file in (
        'published_polls.csv', 'calendar_schedule.csv', 'forward_polls.csv', 'calendar_quotes.csv')]
    for name, revision, files in [('c12', C12, c12), ('c03', C03, c03)]:
        for filename in files:
            item = f'research/{name}/{filename}'
            dst = Path('work') / item
            dst.parent.mkdir(exist_ok=True, parents=True)
            obj = revision + ':' + item
            if not dst.exists():
                dst.write_bytes(subprocess.check_output(['git', 'cat-file', 'blob', obj]))
            assert subprocess.check_output(['git', 'hash-object', str(dst)]).strip() == (
                subprocess.check_output(['git', 'rev-parse', obj]).strip()), item


def verify_receipts(rows, name):
    """Keep original retrieval times intact and distinguish rolling from pinned files."""
    records = pd.DataFrame(rows).set_index('file').sort_index()
    records.to_csv(Path('work') / name)
    original = pd.read_csv(Path('code') / name).set_index('file').sort_index()
    assert records.index.equals(original.index)
    assert records.url.equals(original.url)
    changes = records.index[records.sha256 != original.sha256]
    if len(changes):
        if name == 'wire_sources.csv':
            raise ValueError(f'Wire archive changed: {changes.tolist()}')
        print('Rolling file changes (check normalized panel hashes):', changes.tolist())


def jobs():
    for r in pd.read_csv(SRC / 'rates_pins.csv').itertuples():
        if r.file in {'h15.zip', 'tsy2026.csv'}:
            yield r.file, r.url, None
    yield ('BRENT_W.csv', 'https://raw.githubusercontent.com/pst-group/pysystemtrade/'
           'bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/BRENT_W.csv',
           '40725d00c7074ebac6a1249acd179238b78c492b3bc82c3f78c854cc97061cb7')
    yield ('Brent05.csv',
           'https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv',
           '6ee2a264a2ff1f585c2a83990d2f254e3f7be9bdce5f0b5860259ca1eb583add')
    yield ('Brent16.csv',
           'https://raw.githubusercontent.com/JoelKetola/Brent_Vol_Model/3e9ce7e79c72cb8309f1dd124bd35a5a9fa3d66e/Brent%20Oil%20Futures%20Historical%20Data.csv',
           'c51ca0f92527e0da42c5fca54dba727e704442368bee4e6d3af76fc480430730')
    for tag in ['ko', 'al', 'eu', 'ja']:
        yield tag + '.htm', f'https://www.federalreserve.gov/releases/h10/hist/dat00_{tag}.htm', None
    yield 'RBRTEd.xls', 'https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls', None
    for f in ['fx_sources.csv', 'early_sources.csv']:
        for r in pd.read_csv(SRC / f).itertuples():
            if r.input.startswith(('OANDA_USDJPY', 'OANDA_EURUSD', 'OANDA_AUDUSD')) or (
                    getattr(r, 'role', '') == 'panel' and r.input.startswith(
                        ('USDJPY_PS_', 'EURUSD_PS_', 'qhs_AUDUSD', 'qhs_xquotes'))):
                yield r.input, r.url, r.sha256
    for r in pd.read_csv(SRC / 'tff_inputs.csv').itertuples():
        if r.file.endswith('.zip'):
            yield r.file, r.url, None
    yield ('financial_lf121626.htm', 'https://www.cftc.gov/sites/default/files/files/dea/'
           'cotarchives/2026/futures/financial_lf121626.htm', None)
    for asset, symbol in YAHOO.items():
        hourly = symbol.endswith('=X')
        start = '2026-11-20' if hourly else '1998-01-01'
        p1 = int(pd.Timestamp(start, tz='UTC').timestamp())
        p2 = int(pd.Timestamp('2026-12-19', tz='UTC').timestamp())
        yield (asset + '.json', f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}'
               f'?period1={p1}&period2={p2}&interval={"1h" if hourly else "1d"}', None)


def fetch(job):
    name, url, pin = job
    assert urlparse(url).hostname in HOSTS and url.startswith('https://')
    dest, meta = CACHE / name, CACHE / (name + '.meta')
    if not dest.exists():
        r = requests.get(url, timeout=90, allow_redirects=False,
                         headers={'User-Agent': 'D05-markets-research/1.0'})
        if r.status_code != 200:
            raise ValueError(f'{name}: HTTP {r.status_code} {url} {r.headers.get("Retry-After","")}')
        dest.write_bytes(r.content)
        meta.write_text(json.dumps(dict(file=name, url=url,
            fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
            sha256=sha256(r.content).hexdigest())))
    record = json.loads(meta.read_text())
    assert record['url'] == url and record['sha256'] == sha256(dest.read_bytes()).hexdigest()
    if pin:
        assert record['sha256'] == pin, name
    return record


def group(items):
    result = []
    for job in items:
        cached = (CACHE / job[0]).exists()
        try:
            result.append(fetch(job))
        except (ValueError, requests.RequestException) as exc:
            print(str(exc), flush=True)
            continue
        if not cached and job[0].endswith('.json'):
            time.sleep(1)
    return result


def acquire():
    CACHE.mkdir(exist_ok=True, parents=True)
    all_jobs = list(jobs())
    by_host = {}
    for job in all_jobs:
        by_host.setdefault(urlparse(job[1]).hostname, []).append(job)
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = [row for records in pool.map(group, by_host.values()) for row in records]
    assert len(rows) == len(all_jobs)
    verify_receipts(rows, 'market_sources.csv')


if __name__ == '__main__':
    snapshots()
    acquire()
