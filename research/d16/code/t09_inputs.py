"""Permitted public sources only. Keep raw news and PDFs outside the work product."""
from hashlib import sha256,file_digest
from urllib.parse import urlsplit
from datetime import datetime,UTC
from concurrent.futures import ThreadPoolExecutor
import json
import requests
import pandas as pd
from bs4 import BeautifulSoup
from common import D,blob,END

C=D/'.cache/t09'
C.mkdir(exist_ok=True,parents=True)
O=D/'details'
D08='590753c4ef3c796014085b8ae2d3c936c4069d47'
MOF='https://www.mof.go.jp/english/policy/jgbs/'
RAW='https://raw.githubusercontent.com/'
WURL='https://github.com/signalharbor27/historical-bbg-data/releases/download/v7/historical-bbg-data-v7.zip'
WPIN='287c5d83ae6276e9d5c22305d9e577acab5c141a98597b868c8e7ebf5cc7e5fb'


def get(k,u,expected=None):
    assert urlsplit(u).hostname in ['www.mof.go.jp','github.com','api.github.com','raw.githubusercontent.com','codeload.github.com','www.bankofengland.co.uk']
    p=C/k
    if not p.exists():
        with requests.get(u,timeout=180,stream=True,allow_redirects=False) as r:
            if k=='wires.zip' and r.is_redirect:
                uri=r.headers['Location']
                assert urlsplit(uri).hostname=='release-assets.githubusercontent.com'
                r=requests.get(uri,timeout=300,stream=True,allow_redirects=False)
            if r.status_code!=200:
                print('missing',k,r.status_code,flush=True)
                return
            temp=p.with_suffix(p.suffix+'.part')
            with temp.open('wb') as sink:
                for bl in r.iter_content(2**20):
                    sink.write(bl)
            temp.rename(p)
    with p.open('rb') as f:
        digest=file_digest(f,'sha256').hexdigest()
    if expected:
        assert digest==expected,k
    row=dict(file=k,url=u,sha256=digest,utc=datetime.fromtimestamp(p.stat().st_mtime,UTC).isoformat(timespec='seconds'))
    (C/(k+'.meta')).write_text(json.dumps(row))
    print(k,p.stat().st_size,flush=True)
    return p


def replay():
    sources=pd.read_csv(O/'t09_sources.csv')
    def restore(r):
        path=get(r.file,r.url,r.sha256)
        assert path and path.is_file(),r.file
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(restore,sources.itertuples(index=False)))


if __name__=='__main__':
    replay()
