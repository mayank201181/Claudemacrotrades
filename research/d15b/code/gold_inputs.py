"""Acquire public gold confirmation inputs. No event calculations here."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache/gold'
OUT = ROOT / 'gold'
D15 = '6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac'
CARVER = 'a62269d27707806ba61f516791b71a9cd14cf268'
CUTOFF = pd.Timestamp('2026-12-28')


def original(path):
    return subprocess.check_output(['git', 'show', f'{D15}:research/d15/{path}'], cwd=ROOT)


def scan_csv(path, **kwargs):
    return pd.read_csv(BytesIO(original('t01_' + path + '.csv')), **kwargs)


def sources():
    for row in scan_csv('sources').itertuples():
        if row.file in ['ff.csv', 'jobs_vintage.csv'] or (row.file.startswith('20') and row.file.endswith('.zip')):
            yield row.file, row.url, row.sha256
    yield ('bn.csv',
           'https://raw.githubusercontent.com/raj-rao-rr/BBG-ECO-EXCEL/'
           'e7da7237a2a5b96e46aa8d963883172a68f91d87/Output/bloomberg_economic_releases.csv',
           '942264a071297c20224e659543198365f7b483196ef6b4fdf9ae835454bd3255')
    yield ('fml.csv',
           'https://raw.githubusercontent.com/vojtechbrezna/FML-project-repository_GROUP5_MacroeconomicSurprises/'
           'b4b83a1914d5aedfc53c1c71e4fe7f5c05794478/FINAL%20-%20Datasets%20used%20for%20final%20analysis/'
           'macro_surprises_final_fedincl.csv',
           '4c949088283590b1854f9247a5756835f4e548519a28292be396e24c0255e5f1')
    for ticker in ['GOLD', 'SILVER']:
        yield ticker+'.csv', (f'https://raw.githubusercontent.com/robcarver17/pysystemtrade/{CARVER}/'
                              f'data/futures/multiple_prices_csv/{ticker}.csv'), ''
    for ticker in ['GDX', 'GLD', 'SLV', 'GC%3DF', 'GCG27.CMX', 'GCZ26.CMX']:
        url = ('https://query1.finance.yahoo.com/v8/finance/chart/' + ticker +
               '?interval=1d&period1=1136073600&period2=1798502400')
        yield ticker.replace('%3D', '=')+'.json', url, ''
    for interval, start in [('5m',1793404800),('1h',1735689600)]:
        yield 'GC'+interval+'.json', ('https://query1.finance.yahoo.com/v8/finance/chart/'
                                      f'GC%3DF?interval={interval}&period1={start}&period2=1798502400'), ''


def get(item):
    name, url, pin = item
    dest = CACHE / name
    meta = CACHE / (name+'.meta')
    if not meta.exists() or not dest.exists():
        r = requests.get(url, timeout=150, headers={'User-Agent':'Mozilla/5.0'})
        r.raise_for_status()
        digest = sha256(r.content).hexdigest()
        if pin and digest != pin:
            raise ValueError(f'Input changed {name}')
        dest.write_bytes(r.content)
        info = dict(name=name, url=url, fetched_utc=datetime.now(timezone.utc).isoformat(), sha256=digest)
        meta.write_text(json.dumps(info))
    info = json.loads(meta.read_text())
    assert info['url'] == url and info['sha256'] == sha256(dest.read_bytes()).hexdigest()
    if pin:
        assert pin == info['sha256']
    return info


def inputs():
    CACHE.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        return pd.DataFrame(pool.map(get, sources()))


if __name__ == '__main__':
    print(inputs()[['name','sha256']].to_string(index=False))
