"""Verify public raw inputs. Without --fetch nothing is downloaded."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

import requests

from calendar_data import BASE,C,T,STAGE,ROOT
from quotes import HEAD
from vintages import verify
from crosschecks import weekly

ALLOWED={'api.github.com','raw.githubusercontent.com','www.eia.gov','home.treasury.gov',
         'query1.finance.yahoo.com','freeserv.dukascopy.com'}


def sources(market):
    for r in csv.DictReader((T/'sources.csv').open()):
        if r['file'].startswith('market/')==market:
            yield r['file'],r['url'],r['sha256']
    if market:
        for r in csv.DictReader((T/'intraday_sources.csv').open()):
            if r['sha256']:
                yield 'market/'+r['file'],r['url'],r['sha256']


def verify_raw(entry,fetch=False):
    name,url,sha=entry
    path=C/name
    assert path.resolve().is_relative_to(C.resolve())
    if url.startswith('git:'):
        _,rev,rel=url.split(':')
        assert rev in [STAGE,BASE] and name==rel
        data=subprocess.check_output(['git','show',rev+':'+rel],cwd=ROOT)
        if rev==STAGE and path.exists():
            assert path.read_bytes()==data,name
        if rev==STAGE and not path.exists() and not fetch:
            raise FileNotFoundError(name)
    elif path.exists():
        data=path.read_bytes()
    elif fetch:
        addr=urlsplit(url)
        assert addr.scheme=='https' and addr.hostname in ALLOWED
        headers=HEAD.copy() if name.endswith('.chart') else {'User-Agent':'Mozilla/5.0'}
        if addr.hostname=='api.github.com':
            headers['Accept']='application/vnd.github.raw+json'
        r=requests.get(url,timeout=90,headers=headers)
        r.raise_for_status()
        data=r.content
    else:
        raise FileNotFoundError(name)
    if hashlib.sha256(data).hexdigest()!=sha:
        raise ValueError(f'{name} changed. Do not silently replace a research snapshot.')
    if fetch and not path.exists() and not url.startswith('git:'+BASE):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    return name


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--market',action='store_true',help='Also include the much larger market quote archive')
    parser.add_argument('--fetch',action='store_true',help='Recover any missing public files and require exact hashes')
    args=parser.parse_args()
    verify()
    weekly()
    entries=list(sources(False))+(list(sources(True)) if args.market else [])
    with ThreadPoolExecutor(max_workers=3) as pool:
        names=list(pool.map(lambda e:verify_raw(e,args.fetch),entries))
    print('Verified',len(names),'raw sources and both sets of ALFRED cells.')
