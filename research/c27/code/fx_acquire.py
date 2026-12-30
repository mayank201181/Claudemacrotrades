"""Assemble raw inputs only. Never uses C18 outcomes or any fitted quantity."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlparse
from urllib.request import build_opener, Request, HTTPRedirectHandler
from urllib.error import HTTPError
import json
import re
import subprocess
import time
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / '.cache' / 'fx'
INPUTS = ROOT / 'inputs'
C18 = '5ebdd803ee0c5f39d6aea6764f5180e471320acc'
DIRECT = '5a7e7f41aef8f0b2f56743641797c388a319bf35'
NY = 'America/New_York'
END = pd.Timestamp('2026-12-24')
PAIRS = 'EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCHF USDCAD USDSEK USDNOK'.split()
HOSTS = {'www.federalreserve.gov','raw.githubusercontent.com','query1.finance.yahoo.com',
         'data.bis.org','www.rba.gov.au'}


def tasks():
    receipt = subprocess.check_output(['git','show',f'{C18}:research/c18/tables/sources.csv'], cwd=ROOT)
    rows = pd.read_csv(BytesIO(receipt))
    out = {}
    for row in rows.itertuples():
        name = row.file
        if (name.startswith('OANDA_') and name.split('_')[1] in PAIRS or
                name.split('_')[0] in PAIRS and name.endswith(('_hour.json','_minute.json')) or
                name in ['h10.zip','SPX.json','Gold.json']):
            out[name] = (row.url,row.sha256 if name.endswith('parquet') else '')
    for y in [2000,2010,2020]:
        name = f'OANDA_EURAUD_EURAUD_D_{y}-01-01_to_{y+9}-12-31.parquet'
        out[name] = (f'https://raw.githubusercontent.com/bunqii/OANDA_EURAUD_EURAUD/{DIRECT}/D/'+name,'')
    for name,s in [('Copper','HG=F'),('China','000001.SS'),('FXI','FXI')]:
        out[name+'.json'] = ('https://query1.finance.yahoo.com/v8/finance/chart/'+quote(s)+
                             '?period1=441763200&period2=1798149600&interval=1d','')
    out['policy.zip'] = ('https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip','')
    for yr in ('1983-1986','1987-1990','1991-1994','1995-1998','1999-2002','2003-2006',
               '2007-2009','2010-2013','2014-2017','2018-2022','2023-current'):
        out[yr+'.xls'] = ('https://www.rba.gov.au/statistics/tables/xls-hist/'+yr+'.xls','')
    return out


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(item):
    name,(url,pin) = item
    assert urlparse(url).hostname in HOSTS and url.startswith('https://')
    path, meta = RAW/name, RAW/(name+'.meta')
    if not meta.exists():
        req = Request(url,headers={'User-Agent':'C27-public-research/1.0'})
        for i in range(4):
            try:
                with build_opener(NoRedirect()).open(req,timeout=90) as response:
                    assert response.status == 200
                    content = response.read()
                break
            except HTTPError as exc:
                if i==3 or exc.code not in (429,502,503,504):
                    raise
                time.sleep(max(int(exc.headers.get('Retry-After') or 1), 4*2**i))
        path.write_bytes(content)
        stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
        meta.write_text(json.dumps(dict(file=name,url=url,sha256=sha256(content).hexdigest(),
                                        bytes=len(content),retrieved_utc=stamp)))
        print(name,len(content),flush=True)
        time.sleep(1.1 if 'yahoo' in url else .35)
    row = json.loads(meta.read_text())
    assert url==row['url'] and row['sha256']==sha256(path.read_bytes()).hexdigest()
    assert not pin or pin == row['sha256']
    return row


def acquire():
    RAW.mkdir(exist_ok=True,parents=True)
    jobs = tasks()
    def batch(host):
        return [fetch(x) for x in jobs.items() if urlparse(x[1][0]).hostname==host]
    with ThreadPoolExecutor(5) as pool:
        receipts = [r for sub in pool.map(batch,sorted(HOSTS)) for r in sub]
    df = pd.DataFrame(receipts).sort_values('file')
    dest = INPUTS/'fx_receipts.csv'
    if dest.exists() and not df.sha256.to_list()==pd.read_csv(dest).sha256.to_list():
        df.to_csv(RAW/'changed_vintage.csv',index=False)
        raise RuntimeError('Raw vendor bytes changed. Review .cache/fx/changed_vintage.csv before rebuilding.')
    if not dest.exists():
        df.to_csv(dest,index=False)


if __name__ == '__main__':
    acquire()
