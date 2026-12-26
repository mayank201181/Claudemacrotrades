"""D12 sources. Public inputs only. Date and pin checks adapted from D11 / C12."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import json
import subprocess
import time
from urllib.parse import urlparse, quote
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CODE, WORK, TABLES = ROOT / 'code', ROOT / '.work', ROOT / 'tables'
CACHE, OUTPUT, C12 = WORK / 'cache', WORK / 'prices', WORK / 'c12'
NY = 'America/New_York'
END = pd.Timestamp('2026-12-25')
BASE = '4b9265c924528f8ca93d074049b0198f4e36c7c7'
TASK = 'astra_tasks/D12_daily_2026-12-26.md'
CHECKSUM = 'a283db3283d3bbbcf9f9cbb7eca1a94162acf15d4072ed34babedc3d37d75f88'
C12_PIN = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
D11_PIN = 'e714cc712f58c83e74cc903ca9c9576e9a43185d'
for path in (CACHE,OUTPUT,C12,TABLES):
    path.mkdir(parents=True,exist_ok=True)


def read_git(rev,path):
    return subprocess.check_output(['git','cat-file','blob',f'{rev}:{path}'],cwd=ROOT)


def verify():
    assert sha256(read_git(BASE,TASK)).hexdigest()==CHECKSUM
    assert sha256((ROOT.parents[1]/TASK).read_bytes()).hexdigest()==CHECKSUM


def prepare():
    verify()
    for f in ['fx.py','tff.py','tff_calendar.csv','tff_inputs.csv']:
        p = C12/f
        source = read_git(C12_PIN,'research/c12/code/'+f)
        if not p.exists():
            p.write_bytes(source)
        assert p.read_bytes()==source


@lru_cache(None)
def old(ledger='market_sources'):
    return pd.read_csv(BytesIO(read_git(D11_PIN,'research/d11/code/'+ledger+'.csv'))).set_index('file')


def fetch(name, url, pin=None):
    assert Path(name).name == name
    host = urlparse(url).hostname
    assert url.startswith('https://') and host in {
        'www.federalreserve.gov','home.treasury.gov','www.cftc.gov','query1.finance.yahoo.com',
        'raw.githubusercontent.com','data-api.ecb.europa.eu','www.mof.go.jp'}
    dest = CACHE/name
    meta = CACHE/(name + '.meta')
    if not dest.exists():
        for pause in (0, 2, 6):
            if pause:
                time.sleep(pause)
            r = requests.get(url, timeout=100, allow_redirects=False,
                             headers={'User-Agent':'D12-public-research/1.0'})
            if r.status_code not in (502, 503, 504):
                break
        if r.status_code != 200:
            raise ValueError(f'{name} HTTP {r.status_code}')
        h = sha256(r.content).hexdigest()
        if pin:
            assert h==pin,name
        tmp=dest.with_suffix('.'+str(os.getpid())+'.part')
        tmp.write_bytes(r.content)
        meta.write_text(json.dumps(dict(file=name,url=url,sha256=h,
            fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
        tmp.replace(dest)
    receipt = json.loads(meta.read_text())
    assert receipt['url']==url and sha256(dest.read_bytes()).hexdigest()==receipt['sha256']
    if pin:
        assert receipt['sha256']==pin,name
    return dest


def previous(name, ledger='market_sources'):
    r = old(ledger).loc[name]
    return fetch(name, r.url,r.sha256 if 'raw.githubusercontent.com' in r.url else None)


def yf_file(symbol, interval='1d', start=None):
    start = start or ('1996-01-01' if interval=='1d' else '2025-01-01')
    epoch = lambda v: int(pd.Timestamp(v,tz='UTC').timestamp())
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/'+quote(symbol,safe='')+
           f'?period1={epoch(start)}&period2={epoch("2026-12-26")}&interval={interval}')
    return fetch(f'{symbol}_{interval}_{start}.json',url)


DAILY = ['^GSPC','DX-Y.NYB','BZ=F','CL=F','HO=F','GC=F','SI=F','HG=F','NG=F','^SPGSCI',
         'BZG27.NYM','HOF27.NYM','CLG27.NYM','000300.SS','^HSCE','^SOX','FXI','KWEB','^NSEI']
HOURLY = ['DX-Y.NYB','USDCNH=X','THB=X']


def inputs(group):
    for name in group:
        try:
            if isinstance(name,tuple):
                ticker,interval,*date=name
                start=date[0] if date else ('1996-01-01' if interval=='1d' else '2025-01-01')
                dest_present=(CACHE/f'{ticker}_{interval}_{start}.json').exists()
                f=yf_file(*name)
            else:
                dest_present=(CACHE/name).exists()
                f=previous(name,'t05_sources' if name=='ff.csv' else 'market_sources')
            print(f.name, f.stat().st_size,flush=True)
        except Exception as e:
            raise RuntimeError(f'No verified input for {name}') from e
        if not dest_present:
            time.sleep(.7)


if __name__=='__main__':
    prepare()
    jobs = [[(s,'1d') for s in DAILY[:2]]+[(s,'1h') for s in HOURLY]+
            [(s,'1d') for s in DAILY[2:]]+
            [(s,'5m','2026-10-29') for s in ('^GSPC','^TNX')],
            ['h15.zip','tsy2026.csv'],['back.zip']+
            [s for s in old().index if s.startswith(('tff20','financial_lf'))],
            ['dxy_ref0.csv','dxy_ref4.csv','CSI300.parquet','ff.csv']+
            [s for s in old().index if s.startswith(('OANDA_USDCNH','OANDA_USDTHB'))]]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(inputs,jobs))
