"""January commodity weights and returns. Only public Git pins, Yahoo and CFTC."""
from pathlib import Path
from datetime import datetime,UTC
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from urllib.parse import quote
import requests
import pandas as pd
from common import D,blob

DIR=D/'.cache/t06'
DIR.mkdir(exist_ok=True,parents=True)
O=D/'details'
D12='4cda3f50f4bffda443337e70f429acc256d8f292'
BMR='https://raw.githubusercontent.com/BMR-Com/US-commodity-desk/b15f27c0541868748ae2f1da26036ce72da3db3a/'
BR='https://raw.githubusercontent.com/BMR-Com/Brazil--trade/fbac7ac74270cfaffd7e57bc3074875650248804/'
CURVE='https://codeload.github.com/aaryan-gandhi/commodity_carry_project/zip/d635210c2238b6aa7b072a69e35e5d8d5256aaf5'
YH='https://query1.finance.yahoo.com/v8/finance/chart/'
CFTC='https://www.cftc.gov/files/dea/history/'
SYM='CT SB KC CC ZC ZS ZM ZL ZW KE LE HE GF CL BZ HO RB NG GC SI HG'.split()


def take(pair):
    name,url=pair
    p=DIR/name
    receipt=DIR/(name+'.meta')
    if receipt.exists():
        rec=json.loads(receipt.read_text())
        assert url==rec['url']
        if rec['status']==200:
            assert sha256(p.read_bytes()).hexdigest()==rec['sha256']
        return rec
    try:
        r=requests.get(url,timeout=80,allow_redirects=False,headers={'User-Agent':'Mozilla/5.0'})
        status=r.status_code
        if status==200:
            p.write_bytes(r.content)
    except requests.RequestException as e:
        status=type(e).__name__
    rec=dict(file=name,url=url,status=status,fetched=datetime.now(UTC).isoformat(timespec='seconds'),
             sha256=sha256(p.read_bytes()).hexdigest() if status==200 else '')
    receipt.write_text(json.dumps(rec))
    print(name,status,p.stat().st_size if p.exists() else 0,flush=True)
    return rec


EXCH={v:k for k,vs in {
    'NYB':'CT SB KC CC','CBT':'ZC ZS ZM ZL ZW KE',
    'CME':'LE HE GF','NYM':'CL BZ HO RB NG','CMX':'GC SI HG'}.items() for v in vs.split()}


def monthlies():
    meta=json.loads((DIR/'weights.json').read_text())['markets']
    for y in [2027,2026]:
        for a,x in meta.items():
            a='BZ' if a=='BRN' else a
            if a not in EXCH: continue
            for letter in sorted(set(x.get('bcom','')[:2]+x.get('gsci','')[:2])):
                tick=f'{a}{letter}{y%100}.{EXCH[a]}'
                start=1797292800 if y==2027 else 1765756800
                end=1798588800 if y==2027 else 1767312000
                yield tick+'.json',YH+tick+f'?interval=1d&period1={start}&period2={end}'


def sources():
    yield 'curve.zip',CURVE
    for f in ['index_flows.json','closes.csv','positions.csv','oi.csv','index_defs.json']:
        yield 'br_'+f,BR+'data/index_flows/'+f
    yield 'br_model.txt',BR+'models/index_flows.py'
    yield 'br_pipeline.txt',BR+'pipelines/index_flows_data.py'
    yield 'weights.json',BMR+'data/index_flows/index_defs.json'
    for f in ['oi.csv','positions.csv','money.csv','closes.csv','index_flows.json']:
        yield f,BMR+'data/index_flows/'+f
    yield 'model.py.txt',BMR+'models/index_flows.py'
    yield 'rules.json','https://raw.githubusercontent.com/hoff01/roll-tracker/0483624aabfbbfcdcb1db12c0323b622339d2652/public_roll/config/index_methodologies.json'
    yield 'histoi.zip',CFTC+'fut_disagg_txt_2006_2016.zip'
    yield 'legacy09.zip',CFTC+'deacot2009.zip'
    for y in range(2026,2008,-1):
        yield f'disagg{y}.zip',CFTC+f'fut_disagg_txt_{y}.zip'
    for a in SYM:
        yield a+'.json',YH+quote(a+'=F')+'?interval=1d&period1=1199145600&period2=1798588800'


def download():
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(take,sources()))
        results.extend(pool.map(take,monthlies()))
    pd.DataFrame(results).to_csv(O/'t06_sources.csv',index=False)


if __name__=='__main__':
    download()
