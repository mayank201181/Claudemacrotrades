"""D15 growth cluster sources. Independent public archives, no account access."""
import json
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

import pandas as pd

D=Path(__file__).resolve().parents[1]
W=D/'.cache/t04'
W.mkdir(parents=True,exist_ok=True)
RAW='https://raw.githubusercontent.com/'
YF='https://query1.finance.yahoo.com/v8/finance/chart/'
TV='36ae8785135229c551a781135fc1da0bcac40b61'
URL={'trade.json': RAW+'worrawoot-git/economic-calendar/'+TV+'/data.json',
     'fed.zip':'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip',
     'pre.json':RAW+'worrawoot-git/economic-calendar/9e365453584bfade99bc40d0ce903eaee9402d4d/data.json',
     'op_current.html':'https://www.federalreserve.gov/monetarypolicy/openmarket.htm',
     'spx.csv':RAW+'JoyWu-302121/TS-Volatility/d9b788bcbed790b50049d62fa2f811c36eab6b71/extensions/data/raw/SPX_1min.csv',
     'dxy.csv':RAW+'codetestlearn/gold-backtester/b3cdcc94990434087d951731144482c2521c919a/data/dxy/dxy_2018_2026_5m.csv',
     'dxy_5m.json':YF+'DX-Y.NYB?period1=1796083200&period2=1798502400&interval=5m',
     'spx_5m.json':YF+'%5EGSPC?period1=1796083200&period2=1798502400&interval=5m',
     'schedule.html':'https://www.federalreserve.gov/newsevents/pressreleases/monetary20261112a.htm'}
for sym in ['ZQ=F','ZQF27.CBT','ZQG27.CBT']:
    for fq in ['1d','5m']:
        start=1072915200 if sym=='ZQ=F' and fq=='1d' else 1796083200
        URL[sym+fq]=YF+sym+f'?period1={start}&period2=1798502400&interval={fq}'

def fetch(pair):
    name,url=pair
    f=W/name
    meta=W/(name+'.meta')
    if f.exists() and meta.exists():
        rec=json.loads(meta.read_text())
        assert rec['sha256']==sha256(f.read_bytes()).hexdigest() and rec['url']==url
        return
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=90) as r:
        raw=r.read()
    f.write_bytes(raw)
    meta.write_text(json.dumps(dict(file=name,url=url,sha256=sha256(raw).hexdigest(),
                                    utc=datetime.now(timezone.utc).isoformat())))
    print(name,len(raw),flush=True)

if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        jobs={n:pool.submit(fetch,(n,u)) for n,u in URL.items()}
        for n,j in jobs.items():
            try:j.result()
            except Exception as e:print('Unavailable',n,e)
    pd.DataFrame([json.loads(m.read_text()) for m in sorted(W.glob('*.meta')) if m.stem in URL]).to_csv(D/'t04_sources.csv',index=False)
