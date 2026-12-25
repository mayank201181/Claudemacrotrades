"""Fetch only public topic 10 inputs, using the D08 and C12 source pins."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys
import time
from urllib.parse import urlparse

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
D08B = HERE.parents[1]
REPO = HERE.parents[3]
SCAN = '590753c4ef3c796014085b8ae2d3c936c4069d47'
C12 = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
FREEZE = '7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834'
ROOT = Path(os.environ['D08B_I3_WORK']).resolve()
if ROOT.is_relative_to(REPO):
    raise ValueError('Use a scratch directory outside this repository.')
SCAN_CODE = ROOT / 'refs/research/d08/code'
C12_CODE = ROOT / 'refs/research/c12/code'
CACHE = ROOT / 'cache'
PRICES = ROOT / 'prices'
SYMBOLS = ('USDJPY', 'USDCAD', 'USDCHF', 'EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD')
HOSTS = {'raw.githubusercontent.com', 'www.federalreserve.gov', 'query1.finance.yahoo.com',
         'www.cftc.gov', 'datafeed.dukascopy.com', 'stats.bis.org', 'www.rba.gov.au'}
os.environ['D08_WORK'] = str(ROOT)
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / 'mpl'))


def blob(ref, name):
    return subprocess.check_output(['git', '-C', REPO, 'cat-file', 'blob', f'{ref}:{name}'])


def prepare():
    """Copy the exact original code from Git objects into the external cache."""
    for path in (SCAN_CODE, C12_CODE, CACHE, PRICES):
        path.mkdir(exist_ok=True, parents=True)
    assert blob(FREEZE, 'research/d08b/rules.md') == blob(SCAN, 'research/d08/confirm_candidates.md')
    for name in ('markets.py', 'sources.py', 'common.py', 't10_inputs.py', 't10.py',
                 'market_sources.csv', 'market_coverage.csv', 't10_sources.csv', 't10_events.csv',
                 't10_targets.csv', 't10_scenarios.csv', 't10_other_months.csv', 't10_paths.csv', 't10_noon.csv'):
        (SCAN_CODE / name).write_bytes(blob(SCAN, 'research/d08/code/' + name))
    for name in ('fx.py', 'early_fx.py', 'tff.py', 'fx_series.csv'):
        (C12_CODE / name).write_bytes(blob(C12, 'research/c12/code/' + name))
    sys.path.insert(0, str(SCAN_CODE))
    os.chdir(D08B)  # Original sources.py checks the path relative to research/<task>.


def fetch(job):
    name, url, pin = job
    assert urlparse(url).hostname in HOSTS and url.startswith('https://')
    assert Path(name).name == name
    path, meta = CACHE / name, CACHE / (name + '.meta')
    if not meta.is_file():
        r = requests.get(url, timeout=120, allow_redirects=False,
                         headers={'User-Agent': 'D08-public-research/1.0'})
        receipt = dict(file=name, url=url, status=r.status_code,
                       fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
        if r.status_code == 200:
            path.write_bytes(r.content)
            receipt.update(sha256=sha256(r.content).hexdigest())
        meta.write_text(json.dumps(receipt))
    result = json.loads(meta.read_text())
    assert result['url'] == url
    if result['status'] == 200:
        assert result['sha256'] == sha256(path.read_bytes()).hexdigest()
        if pin:
            assert result['sha256'] == pin, name
    return result


def grouped(group):
    results = []
    for job in group:
        new = not (CACHE / (job[0] + '.meta')).is_file()
        row = fetch(job)
        if new:
            print(row['file'], row['status'], flush=True)
            if 'yahoo.com' in row['url']:
                time.sleep(1.5)
        results.append(row)
    return results


def acquire():
    groups = {}
    for table in ('market_sources.csv', 't10_sources.csv'):
        for r in pd.read_csv(SCAN_CODE / table).itertuples():
            if not (r.file in ('h10.zip', 'financial_lf121626.htm', 'rba_201902.html', 'global.json',
                               'emcarry_bis.csv', 'boj.csv', '2019-01.parquet')
                    or r.file.startswith('qhs_')
                    or any(r.file.startswith(('OANDA_' + s + '_', s + '_PS_M1_'))
                           or r.file in (s + '.json', s + '_last.json') for s in SYMBOLS)):
                continue
            host = urlparse(r.url).hostname
            pin = r.sha256 if host == 'raw.githubusercontent.com' else None
            groups.setdefault(host, []).append((r.file, r.url, pin))
    groups['www.federalreserve.gov'].append((
        'fed_20261209.html',
        'https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm', None))
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = [r for batch in pool.map(grouped, groups.values()) for r in batch]
    return rows


def prices():
    """D08 timestamp validation, archived minute coverage and panel hashes."""
    import markets
    import common
    coverage = pd.read_csv(SCAN_CODE / 'market_coverage.csv').set_index('asset')
    px = {}
    for symbol in SYMBOLS:
        f = PRICES / (symbol + '.csv')
        pin = coverage.loc[symbol, 'sha256']
        if not f.is_file():
            x, *_ = markets.fx_price(symbol, [])
            x.rename_axis('date').rename('value').to_csv(f, float_format='%.12g')
        assert sha256(f.read_bytes()).hexdigest() == pin, symbol
        px[symbol] = common.price(symbol)
    return px


if __name__ == '__main__':
    prepare()
    acquire()
    prices()
