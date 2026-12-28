"""Collect raw inputs, capture response times, timestamps and content digests. No transformations."""
from pathlib import Path
import datetime as dt
import hashlib,json,urllib.request as req,urllib.error,concurrent.futures,time
ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'work'/'raw'
CUT=dt.datetime.fromisoformat('2026-12-17T09:54:02+00:00')
LAST=CUT.date()-dt.timedelta(days=1)
MOF='https://www.mof.go.jp/english/policy/international_policy/reference/feio/'
FRED='https://fred.stlouisfed.org/graph/fredgraph.csv?id='
YAHOO='https://query1.finance.yahoo.com/v8/finance/chart/JPY=X?'
CBOE='https://cdn.cboe.com/api/global/us_indices/daily_prices/'
def stamp(iso):
    return int(dt.datetime.fromisoformat(iso).replace(tzinfo=dt.UTC).timestamp())
def fetch(name,url,retries=2,refresh=False,timeout=25):
    CACHE.mkdir(exist_ok=True,parents=True)
    f=CACHE/name
    meta=f.with_suffix(f.suffix+'.meta')
    if not refresh and f.exists() and meta.exists() and json.loads(meta.read_text())['url']==url:
        return f.read_bytes()
    for t in range(retries):
        now=dt.datetime.now(dt.UTC).isoformat()
        try:
            with req.urlopen(req.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; public research)','Accept':'*/*'}),timeout=timeout) as r:
                data=r.read()
                receipt={'url':url,'final_url':r.geturl(),'retrieved_utc':now,'server_date':r.headers.get('Date'),'modified':r.headers.get('Last-Modified'),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
            f.write_bytes(data)
            meta.write_text(json.dumps(receipt, indent=2))
            return data
        except Exception as e:
            err=str(e)
            if t+1<retries:time.sleep(1+t)
    meta.with_suffix('.error').write_text(json.dumps({'url':url,'retrieved_utc':now,'error':err}))
    return None
def inspect(pair):
    name,url=pair
    b=fetch(name,url)
    print(name, (len(b),b[:65],b[-95:]) if b is not None else 'failed',flush=True)
def collect(sources,workers=5):
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        list(pool.map(inspect,sources.items()))
def sources():
    return {'mof.csv':MOF+'foreign_exchange_intervention_operations.csv','mofindex.html':MOF+'index.html',
            'fred.csv':FRED+'DEXJPUS','fredalt.csv':FRED+'DEXJPUS&cosd=1990-01-01',
            'yahoo.json':YAHOO+f'period1={stamp("1990-01-01")}&period2={stamp(str(CUT.date()))}&interval=1d',
            'yahoo10.json':YAHOO+'range=10y&interval=1d','yahoo5.json':YAHOO+'range=5y&interval=1d','hourly.json':YAHOO+'range=1mo&interval=1h',
            'jyvix.csv':CBOE+'JYVIX_History.csv','vxyen.csv':CBOE+'VXYEN_History.csv',
            'stooq.csv':'https://stooq.com/q/d/l/?s=usdjpy&i=d',
            'fredv.csv':FRED+'VXYEN'}
if __name__=='__main__':collect(sources())
