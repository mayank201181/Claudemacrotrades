"""Dated Spanish CPI and German futures sources. Reuse C45 public-source pins."""
from hashlib import sha256
from io import BytesIO
import json
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen

import pandas as pd

from common import D, INPUTS, blob

W=D/'.cache/t10'
W.mkdir(exist_ok=True,parents=True)
C45='c5eb9eb991690498ea564976d4d2f9cb5cb62b54'
RATES='79ce3a39f6d8bde4abcd3b503d7c3ce83c8f9d15'
YIELDS='4dfe2578e5744b3ac48e1dc0a1d51159acfc6e91'
FFLIVE='be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96'
FXS='b27225f455fb2b9ac316d30456582bbbe35f01c2'


def c45(name):
    return pd.read_csv(BytesIO(blob(C45,'research/c45/'+name+'.csv')))


def sources():
    m=c45('tables/market_sources')
    for r in m.itertuples():
        if r.file.startswith(('EUREX_FGB','f_BUND','f_SHATZ','bund.zip')):
            yield r.file,r.url,r.sha256
        if r.file in ['de10_official.csv','de2_official.csv','de_yield.csv']:
            part=r.url.split('/')
            part[5]=YIELDS if r.file=='de_yield.csv' else RATES
            yield r.file,'/'.join(part),None
    for r in c45('inputs/sources').itertuples():
        if r.file in ['mfb.json','fflive.json','fxs.json']:
            part=r.url.split('/')
            part[5]=FXS if r.file=='fxs.json' else FFLIVE
            yield r.file,'/'.join(part),None


def fetch(args):
    name,url,pin=args
    file=W/name
    rec=W/(name+'.meta')
    if rec.exists():
        m=json.loads(rec.read_text())
        assert m['url']==url and m['sha256']==sha256(file.read_bytes()).hexdigest()
    else:
        with urlopen(Request(url,headers={'User-Agent':'D15/1.0'}),timeout=110) as r:
            b=r.read()
        m=dict(file=name,url=url,utc=datetime.now(timezone.utc).isoformat(),sha256=sha256(b).hexdigest())
        file.write_bytes(b)
        rec.write_text(json.dumps(m))
    if pin:assert m['sha256']==pin
    return m


if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:
        tasks={n:pool.submit(fetch,(n,u,h)) for n,u,h in sources()}
        receipts=[]
        for n,t in tasks.items():
            try:receipts.append(t.result())
            except Exception as e:print(n,e)
    records=[]
    for code,path in [(C45,'research/c45/'+name+'.csv') for name in
                    ['inputs/events','inputs/indicators','inputs/states','tables/market_clock','tables/market_events']]+[
                    (INPUTS,'us_surveys/nonus_calendar_tradingview_20261226.csv')]:
        b=blob(code,path)
        records.append(dict(file=path,url='https://github.com/mayank201181/Claudemacrotrades/blob/'+code+'/'+path,
                            utc=datetime.now(timezone.utc).isoformat(),sha256=sha256(b).hexdigest()))
    pd.DataFrame(receipts+records).to_csv(D/'t10_sources.csv',index=False)
