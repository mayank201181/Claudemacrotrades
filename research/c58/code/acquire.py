"""Rehydrate approved public inputs under .cache. No score or executable downloads."""
import csv
import hashlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / '.cache'
M = BASE / 'raw'
T = ROOT / 'tables'
PINS = {
    'c19': 'eba8be1011363e3f2a1e04b293cc72281d870445',
    'c20': '0f2aefc744891f269ef71faa49b48a39a5ffa1ae',
    'c21': '7c2d526b037382f7bd6031206dfe3449eb6b4f6c',
    'c45': 'c5eb9eb991690498ea564976d4d2f9cb5cb62b54',
    'input': '7347b50e9ea982b251341c058608c93cbc1b2d0a',
}


def ready():
    return all((BASE / name / ('us_calendar_tradingview_20261226.csv' if name=='input'
                                   else 'verdict.md')).is_file() for name in PINS)


def repos():
    # git archive implicitly scopes paths to its working directory. Run it
    # at the checkout root even if the updater was launched inside research/.
    top=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','--show-toplevel'],text=True).strip()
    for name, ref in PINS.items():
        target = BASE / name
        target.mkdir(exist_ok=True, parents=True)
        path = 'us_surveys' if name == 'input' else 'research/' + name
        if subprocess.call(['git', 'cat-file', '-e', ref], cwd=top, stderr=subprocess.DEVNULL):
            subprocess.run(['git', 'fetch', '--no-tags', '--depth=1', 'origin', ref], cwd=top, check=True)
        with subprocess.Popen(['git', 'archive', ref + ':' + path], cwd=top, stdout=subprocess.PIPE) as proc:
            subprocess.run(['tar', '-x', '-C', target], stdin=proc.stdout, check=True)
            assert proc.wait() == 0
    if not ready():
        raise RuntimeError('Missing pinned study or survey files after extraction')


def rows(name):
    with (BASE / name).open(encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)


def jobs():
    for r in rows('c21/tables/sources.csv'):
        if r['file'].startswith(('yiyousiow', 'ff.csv','inv.csv','live.csv','investing-us','macro.json')):
            yield r['file'], r['source'], r['sha256']
    for r in rows('c19/tables/calendar_sources.csv'):
        if r['file'].startswith('ind_'):
            yield r['file'], r['url'], r['sha256']
    for r in rows('c21/tables/market_sources.csv'):
        if r['file'].endswith('.chart') or r['file'].startswith('data_USD_'):
            continue
        yield r['file'], r['url'], r['sha256']
    for r in rows('c45/tables/market_sources.csv'):
        if r['file'].startswith(('EURUSD.', 'GBPUSD.', 'USDJPY.', 'USDCHF.', 'bund.', 'bb2.', 'bb10.',
                                 'f_SHATZ.', 'f_BUND.', 'EUREX_', 'de2_official.', 'de10_official.')):
            yield r['file'], r['url'], r['sha256']
    for ticker in ['CL=F','RB=F','HG=F','SLX','HRC=F','^GSPC','DX-Y.NYB']:
        yield ticker+'.json', ('https://query1.finance.yahoo.com/v8/finance/chart/'+requests.utils.quote(ticker)
            +'?period1=1136073600&period2=1798416000&interval=1d'), ''
    for name in ['DFF','DFEDTARU','DGS10','DGS2']:
        yield name+'.csv', 'https://fred.stlouisfed.org/graph/fredgraph.csv?id='+name+'&cosd=2006-01-01',''


def get(job):
    name, url, wanted = job
    path = M / name
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        for n in range(3):
            try:
                hdr = {'User-Agent':'Mozilla/5.0','Accept':'*/*'}
                if url.startswith('https://api.github.com/'):
                    hdr['Accept']='application/vnd.github.raw+json'
                resp=requests.get(url, headers=hdr, timeout=150)
                resp.raise_for_status()
                data=resp.content
                if not data or b'<html' in data[:256].lower():
                    raise ValueError("empty or HTML")
                path.write_bytes(data)
                break
            except (ValueError, requests.RequestException) as e:
                if n==2 or getattr(getattr(e,'response',None),'status_code',0) in (403,404):
                    print(name, str(e)[:90],flush=True)
                    return [name,url,0,'',wanted,'missing']
                time.sleep(4*(n+1))
    data=path.read_bytes()
    h=hashlib.sha256(data).hexdigest()
    status = ('same' if h==wanted else 'changed') if wanted else 'new'
    if status=='changed':
        print(name, status, flush=True)
    return [name,url,len(data),h,wanted,status]


def fetch(jobs, filename, threads=4):
    with ThreadPoolExecutor(threads) as pool:
        result=list(pool.map(get,jobs))
    with (T/filename).open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['file','url','bytes','sha256','prior_sha256','status'])
        w.writerows(result)
    print(filename, len(result), sum(r[2]>0 for r in result),flush=True)


if __name__=='__main__':
    if 'refresh' in sys.argv or not ready():
        repos()
    fetch(jobs(),'sources.csv')
