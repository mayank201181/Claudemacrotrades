"""D16 / ISM. Pinned archives from D15, C19 and public exchange proxies."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import csv
import json
import subprocess
from urllib.request import Request, urlopen

HOME = Path(__file__).resolve().parents[1]
WORK = HOME / '.cache/t02'
WORK.mkdir(parents=True, exist_ok=True)
DETAIL = HOME / 'details'
DETAIL.mkdir(exist_ok=True)
D15 = '6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac'
TV = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
C19 = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/eba8be1011363e3f2a1e04b293cc72281d870445/research/c19/'
NY = 'America/New_York'


def readgit(name):
    return subprocess.check_output(['git', 'show', name], cwd=HOME).decode()


def fetch(name, url, pin=''):
    f = WORK / name
    meta = f.with_suffix(f.suffix + '.json')
    if f.exists():
        raw = f.read_bytes()
        rec = json.loads(meta.read_text())
        assert rec['url'] == url and rec['sha256'] == sha256(raw).hexdigest()
    else:
        hdr = {'User-Agent':'Mozilla/5.0'}
        with urlopen(Request(url, headers=hdr), timeout=120) as rsp:
            raw = rsp.read()
        rec = dict(file=name, url=url, sha256=sha256(raw).hexdigest(),
                   fetched_utc=datetime.now(timezone.utc).isoformat())
        if pin and rec['sha256'] != pin:
            raise ValueError(f'Changed archive {url}')
        f.write_bytes(raw)
        meta.write_text(json.dumps(rec))
    print(name, len(raw), flush=True)
    return rec


def sources():
    for row in csv.DictReader(readgit(D15 + ':research/d15/t01_sources.csv').splitlines()):
        if row['file'] in {'ff.csv', 'TU.csv', 'TY.csv', 'USDJPY.zip'} or row['file'].startswith('20'):
            yield row['file'], row['url'], row['sha256']
    yield 'gold.parquet', 'https://raw.githubusercontent.com/sherwynjoel/xauusd-historical-data/c6aa5743aecfd4c065d69f61a579a3b65b0ef2ec/xauusd_m1_full.parquet'
    yield 'c19_evidence.md', C19+'evidence.md'
    yield 'c19_events.csv', C19+'tables/market_events.csv'
    yield 'DX.csv', 'https://raw.githubusercontent.com/nl2992/MATH5360_Final_Project/51afcb113e2139577df1b1408463231b2e1e0eaf/data/DX-5minHLV.csv', '2580ac396396439ebc17bc8a02d5945c232982debeb39708de9903d4d60dd2f8'
    yield 'ES.csv', 'https://raw.githubusercontent.com/DexWilder/algo-lab/3d4a27fdb14982ba25fee2dac2f05a0a071eba83/data/processed/ES_5m.csv'
    yield 'dxy_minute.csv', 'https://raw.githubusercontent.com/krishanggupta/MarketAnalysis/35ee534a0dad559ca0aa868f621583dfb3a37969/Intraday_data_files/Intraday_data_DXY_1m_2024-09-30_to_2025-06-27.csv','298a5b121b6f79a3898b55268ed6b98c542265f9c26dfbd1422792895cfc1a7c'
    for a in ['ZT','ZN','GC','ES','DX-Y.NYB','USDJPY']:
        ticker = {'USDJPY':'USDJPY%3DX', 'DX-Y.NYB':'DX-Y.NYB'}.get(a,a+'%3DF')
        for width, first in [('1d',1136073600),('1h',1735689600),('5m',1793577600)]:
            if a=='USDJPY' and width=='1d':
                continue
            yield f'{a}{width}.json',f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval={width}&period1={first}&period2=1798588800'


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(fetch,*row) for row in sources()]
        results = []
        for row,j in zip(sources(),jobs):
            try:
                results.append(j.result())
            except OSError as e:
                print(row[0], e, flush=True)
                results.append(dict(file=row[0],url=row[1],sha256=str(e),fetched_utc=datetime.now(timezone.utc).isoformat()))
    with (DETAIL/'t02_sources.csv').open('w') as f:
        out=csv.DictWriter(f,fieldnames=results[0])
        out.writeheader()
        out.writerows(results)
