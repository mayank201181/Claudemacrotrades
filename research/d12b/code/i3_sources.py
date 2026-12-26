"""Retrieve only the public data needed for the Thai customs confirmation.

Based on D12 code/sources.py, t3_inputs.py and common.py at shared.D12.
No event labels, returns or tests are constructed by this download step.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import time
from urllib.parse import urlparse, quote

import requests

from shared import CACHE, TABLES, d12

LOCAL = CACHE / 'i3'
LOCAL.mkdir(parents=True, exist_ok=True)
LEDGER = TABLES / 'i3_sources.csv'


def manifest():
    items = {}
    for name in ['code/t3_sources.csv', 'tables/market_sources.csv']:
        for r in csv.DictReader(io.StringIO(d12(name).decode())):
            f = r['file']
            if f.startswith(('t3_xau', 't3_OANDA_', 'tv.', 'tv_current.', 'OANDA_USDTHB_USDTHB_D_20',
                             'THB=X_1h_', 'THB=X_5m_')):
                items[f] = (r['url'], r['sha256'] if 'raw.githubusercontent.com' in r['url'] else '',
                            r.get('role') or r['purpose'])
    for cur in ['KRW','IDR']:
        for period, start in [('1h',1735689600),('5m',1793232000)]:
            url = ('https://query1.finance.yahoo.com/v8/finance/chart/'+quote(cur+'=X',safe='')+
                   f'?period1={start}&period2=1798243200&interval={period}')
            items[f'{cur}_{period}.json'] = (url, '', f'Yahoo USD{cur} {period} bars stamped at open')
    items['older_idr.csv']=('https://raw.githubusercontent.com/mfaishalif/finsight/'
                            'e1ce84c56e98a4fa7cf3baefe35c058e8934b328/ml/data/cache/USDIDR=X_1h.csv',
                            '739b5cc6aba1281e4441326aeff0ad8446352dcdee508f8c79a77503f649f376',
                            'Yahoo USDIDR=X hourly, Finsight archive')
    items['ecb.csv']=('https://data-api.ecb.europa.eu/service/data/EXR/D.IDR+KRW+USD.EUR.SP00.A?'
                      'startPeriod=2006-12-20&endPeriod=2026-12-24&format=csvdata','',
                      'ECB 14:15 Central Europe daily reference crosses, weaker comparator')
    # Fill calendar months omitted in D12 for windows that might span a month end.
    import calendar
    for ym in ('2017-01','2021-11','2022-02','2022-05','2023-02','2023-05','2024-02',
               '2024-05','2024-06','2024-08','2024-09','2024-12','2025-03','2025-06',
               '2025-12','2026-01','2026-02','2026-04'):
        last=calendar.monthrange(*map(int,ym.split('-')))[1]
        file=f'OANDA_USDTHB_USDTHB_1_{ym}-01_to_{ym}-{last}.parquet'
        items['t3_'+file]=('https://raw.githubusercontent.com/bunqii/OANDA_USDTHB_USDTHB/'
                           'e651ca492ce3018aadcf40d65d816e34d710720d/1/'+file,'',
                           'OANDA USDTHB 1m, supplement at month turns')
    return items


def fetch(arg):
    name, (url, digest, role) = arg
    assert Path(name).name == name and urlparse(url).hostname in {
        'raw.githubusercontent.com','query1.finance.yahoo.com','data-api.ecb.europa.eu'}
    dest = LOCAL / name
    meta = LOCAL / (name+'.receipt')
    if not meta.exists() or not dest.exists():
        for pause in (0, 2, 6, 12, 20):
            if pause:
                time.sleep(pause)
            r = requests.get(url, timeout=60, allow_redirects=False,
                             headers={'User-Agent':'D12b-public-research/1.0'})
            if r.status_code not in (502, 503, 504):
                break
        if r.status_code != 200:
            raise ValueError(f'{name} HTTP {r.status_code}')
        h = sha256(r.content).hexdigest()
        if digest:
            assert h == digest, name
        dest.write_bytes(r.content)
        meta.write_text(json.dumps(dict(file=name, url=url, sha256=h, role=role,
                             fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
    row = json.loads(meta.read_text())
    assert row['url']==url and sha256(dest.read_bytes()).hexdigest()==row['sha256']
    if digest:
        assert digest == row['sha256']
    return row


def acquire(save=True):
    items=manifest()
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(fetch, items.items()))
    if save:
        if LEDGER.exists():
            with LEDGER.open() as f:
                old = {r['file']: r for r in csv.DictReader(f)}
            for row in rows:
                assert row['sha256']==old[row['file']]['sha256'], ('Input vintage changed',row['file'])
        else:
            with LEDGER.open('w') as f:
                writer=csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)


if __name__=='__main__':
    acquire(save=False)
