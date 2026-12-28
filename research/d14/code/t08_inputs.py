"""Pinned prior calendar plus independent official vote, release and press conference documents."""
from pathlib import Path
import concurrent.futures
import re
import html
import io
import time
import subprocess
import hashlib
import json
from urllib.parse import urlparse
import pandas as pd
import requests
from common import ROOT, gitfile, CUT

D=ROOT/'tables'
W=ROOT/'.work'/'08'
W.mkdir(exist_ok=True,parents=True)
FED='https://www.federalreserve.gov'
D12='4cda3f50f4bffda443337e70f429acc256d8f292'
NY='America/New_York'

def save(frame,name):
    frame.to_csv(D/f'08_{name}.csv',index=False,float_format='%.7g',date_format='%Y-%m-%d',lineterminator='\n')

def original():
    x=pd.read_csv(io.BytesIO(gitfile(D12,'research/d12/code/t8_calendar.csv')),parse_dates=['meeting','release'])
    x=x[x.release.dt.year.ge(2005)].copy()
    return x.reset_index(drop=True)

def source(url):
    assert urlparse(url).netloc=='www.federalreserve.gov'
    path=W/url.rstrip('/').split('/')[-1]
    if not path.exists():
        time.sleep(0.20)
        r=requests.get(url,timeout=24,allow_redirects=False)
        if r.status_code!=200:
            raise ValueError(r.status_code)
        path.write_bytes(r.content)
    b=path.read_bytes()
    if path.suffix=='.pdf':
        if not b.startswith(b'%PDF'):
            raise ValueError('unexpected PDF')
        tmp=path.with_suffix('.txt')
        if not tmp.exists():
            t=subprocess.run(['pdftotext','-enc','UTF-8',str(path),'-'],check=True,capture_output=True)
            tmp.write_bytes(t.stdout)
        text=tmp.read_text()
    else:
        text=b.decode('utf-8',errors='replace')
        text=html.unescape(re.sub('<[^>]+>',' ',text))
    return ' '.join(text.split())

def receipt(url):
    try:
        source(url)
        b=(W/url.split('/')[-1]).read_bytes()
        return [url,'OK',len(b),hashlib.sha256(b).hexdigest()]
    except Exception as e:
        print('Unavailable',url,str(e)[:90],flush=True)
        return [url,str(e)[:90],0,'']

def press(day):
    return FED+'/mediacenter/files/FOMCpresconf'+day.strftime('%Y%m%d')+'.pdf'

def collect():
    x=original()
    jobs=list(x.calendar_url.unique())+list(x.vote_url)
    jobs+=list(x.clock_url.dropna().unique())
    jobs+=[FED+'/newsevents/pressreleases/monetary'+d.strftime('%Y%m%d')+'a.htm'
           for d in x.release if d.year<2019]
    for url in x.calendar_url.unique():
        source(url)
    available={d for url in x.calendar_url.unique() for d in re.findall(
        r'fomcpresconf(\d{8})\.htm',(W/url.split('/')[-1]).read_text(),re.I)}
    jobs+=[press(d) for d in x.meeting if d.strftime('%Y%m%d') in available]
    jobs=list(dict.fromkeys(jobs))
    print('requests',len(jobs),flush=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        receipts=list(pool.map(receipt,jobs))
    save(pd.DataFrame(receipts,columns=['url','status','size','sha256']),'receipts')

if __name__=='__main__':collect()
