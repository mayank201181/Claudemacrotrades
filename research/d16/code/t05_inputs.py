"""Public receipts for 1997–2026 high-yield / low-VIX episodes. No raw history exported."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request,urlopen
from io import BytesIO
import csv,json
from common import blob, C24, C12, D, END, NY

ROOT=D/'.cache/t05'
ROOT.mkdir(parents=True,exist_ok=True)
OUT=D/'details'
D15='6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac'
YH='https://query1.finance.yahoo.com/v8/finance/chart/'
TICKERS={'SPX':'^GSPC','RUT':'^RUT','BKX':'^BKX','BANK':'^BANK','KBE':'KBE','DXY':'DX-Y.NYB',
         'VIX':'^VIX','VVIX':'^VVIX','AUDUSD':'AUDUSD=X','AUDJPY':'AUDJPY=X'}


def inputs():
    for r in csv.DictReader(blob(D15,'research/d15/t03_sources.csv').decode().splitlines()):
        if r['url'].endswith(('BAMLH0A0HYM2.csv','data/fred-snapshot.json')):
            yield r['url'].split('/')[-1],r['url'],r['sha256']
    for r in csv.DictReader(blob(C24,'research/c24/market_receipts.csv').decode().splitlines()):
        if 'OANDA_AUDUSD_AUDUSD/' in r['url'] and '/D/' in r['url']:
            yield r['url'].split('/')[-1],r['url'],r['sha256']
    yield 'fred-list.json','https://api.github.com/repos/bpdulog/econ-dashboard/commits?path=data/fred-snapshot.json&until=2026-12-30T14:00:00Z&per_page=4',''
    yield 'fred29.json','https://raw.githubusercontent.com/bpdulog/econ-dashboard/ed6d5b5d90c7689980bd83398bbae77182ca6b08/data/fred-snapshot.json',''
    for r in csv.DictReader(blob(C12,'research/c12/code/early_sources.csv').decode().splitlines()):
        if r['input'] in ('qhs_AUDUSD.qhs4','qhs_xquotes_dictionary_candles.hpp'):
            yield r['input'],r['url'],r['sha256']
    yield 'stress.json', 'https://raw.githubusercontent.com/bhawanakatiyar/financial-stress-monitor/3a8088ac4ec5482e92042db06c4f8059485a9b37/data.json',''
    yield 'stress_README.md', 'https://raw.githubusercontent.com/bhawanakatiyar/financial-stress-monitor/3a8088ac4ec5482e92042db06c4f8059485a9b37/README.md',''
    yield 'credit.json', 'https://raw.githubusercontent.com/rrodrigoblanco/market-vitals-feed/84921e9e7739af239a888db5d69521e8d86f5072/credit.json',''
    for k in ('openmarket.htm','openmarket_archive.htm'):
        yield k,'https://www.federalreserve.gov/monetarypolicy/'+k,''
    for k in ('VIX','VVIX'):
        yield k+'.csv',f'https://cdn.cboe.com/api/global/us_indices/daily_prices/{k}_History.csv',''
    yield 'HY_fred.csv','https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2',''
    yield 'HY_current.html','https://fred.stlouisfed.org/series/BAMLH0A0HYM2',''
    yield 'HY_vintage.html','https://alfred.stlouisfed.org/series?seid=BAMLH0A0HYM2',''
    for k,t in TICKERS.items():
        mode,p1=('1h',1735689600) if k in ('AUDUSD','AUDJPY') else ('1d',788918400)
        yield k+'.json',YH+quote(t,safe='.-')+f'?interval={mode}&period1={p1}&period2=1798588800',''


def get(record):
    key,url,pin=record
    f=ROOT/key
    receipt=ROOT/(key+'.meta')
    if receipt.exists():
        doc=json.loads(receipt.read_text())
        assert doc['url']==url
        if doc['status']=='ok':
            assert doc['sha256']==sha256(f.read_bytes()).hexdigest()
        return doc
    doc=dict(key=key,url=url,utc=datetime.now(timezone.utc).isoformat(),status='',sha256='')
    try:
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=50) as response:
            content=response.read()
        doc['sha256']=sha256(content).hexdigest()
        assert not pin or pin==doc['sha256']
        doc['status']='ok'
        f.write_bytes(content)
        print(key,len(content),flush=True)
    except OSError as e:
        doc['status']=str(e)
        print(key,e,flush=True)
    receipt.write_text(json.dumps(doc))
    return doc


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows=list(pool.map(get,inputs()))
    with (OUT/'t05_sources.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
