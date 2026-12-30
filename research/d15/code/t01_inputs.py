"""Fetch D15 payroll inputs, checking the immutable public receipts used in C33."""
import csv
import subprocess
from pathlib import Path
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.request import Request, urlopen
import json

D = Path(__file__).resolve().parents[1]
WORK = D/'.cache/t01'
WORK.mkdir(exist_ok=True, parents=True)
C33 = 'b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba'
TV = '7347b50e9ea982b251341c058608c93cbc1b2d0a'

def readgit(s):
    return subprocess.check_output(['git', 'show', s], cwd=D).decode()

def fetch(name, url, pin=''):
    f = WORK/name
    if f.exists():
        data=f.read_bytes()
    else:
        with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0'}), timeout=120) as resp:
            data=resp.read()
    digest=sha256(data).hexdigest()
    if f.exists():
        rec=json.loads((WORK/(name+'.json')).read_text())
        assert rec['url']==url and rec['sha256']==digest
    if pin and digest!=pin:
        raise ValueError('Source changed '+url)
    if not f.exists():
        f.write_bytes(data)
        (WORK/(name+'.json')).write_text(json.dumps(dict(file=name,url=url,sha256=digest,utc=datetime.now(timezone.utc).isoformat())))
    print(f.name,len(data),digest,flush=True)
    return f

def sources():
    for r in csv.DictReader(readgit(C33+':research/c33/news/macro/receipts.csv').splitlines()):
        if r['file'] in ['ff.csv','jobs_vintage.csv']:
            yield r['file'], r['url'], r['sha256']
    for r in csv.DictReader(readgit(C33+':research/c33/sources/intraday_sources.csv').splitlines()):
        for tag,file in [('OANDA_EURUSD','EURUSD.zip'),('OANDA_USDJPY','USDJPY.zip'),('TU-5minHLV','TU.csv'),('TY-5minHLV','TY.csv')]:
            if tag in r['url']:
                yield file,r['url'],r['sha256']

    for years,pin in [
        ('2004-2009','32b5ac79774680797215267ac807d3884b05deb8'),
        ('2010-2014','627b3b5adef8d8aa70d876c046b7bcc03ea60841'),
        ('2015-2019','654002e81dc1ada541d1f20d4964d831d08843ee'),
        ('2020-2025','b2cfdc571ffac9eff9f2132ea6946da559d29af2')]:
        yield years+'.zip', f'https://codeload.github.com/parshant65-lang/Gold-XAUUSD-1m-{years}-Historical-Data/zip/{pin}'
    for asset in ['USDJPY','EURUSD','GC','ZT','ZN']:
        ticker=asset+('%3DX' if len(asset)==6 else '%3DF')
        for interval in (['1h'] if len(asset)==6 else ['1d','5m','1h']):
            p1={'1d':1136073600,'5m':1793404800,'1h':1780272000 if len(asset)==6 else 1735689600}[interval]
            yield asset+interval+'.json',f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval={interval}&period1={p1}&period2=1798502400'

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[pool.submit(fetch,*x) for x in sources()]
        for job in jobs:
            job.result()
