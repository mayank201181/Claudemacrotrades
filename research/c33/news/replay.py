"""Optional source-level validation using an external directory of exact archived bytes.

Directory names in this cache are macro_events, asia_fiscal, supply_trade,
fx_evidence/sources and yentiming. Set C33_NEWS to the parent directory.
For an online restore use --fetch. A live page may differ. We never accept a
different response merely because it still has the same URL.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from assemble import HERE, OUT, combine, read, sources
from trade.read_headline import headline

FOLDERS = dict(asia='asia_fiscal',macro='macro_events',trade='supply_trade',
               yen='yentiming',fx='fx_evidence/sources')
HOSTS = {'raw.githubusercontent.com','api.github.com','www.mof.go.jp','www.nber.org','www.eia.gov',
         'www.bis.org','www.bankofengland.co.uk','www.federalreserve.gov','www.rba.gov.au',
         'home.treasury.gov','arxiv.org'}


def obtain(path, record, fetch):
    url = record['url']
    parts = urlsplit(url)
    if parts.scheme!='https' or parts.username or parts.hostname not in HOSTS:
        raise ValueError('Unrecognized publisher '+url)
    if not path.exists() and fetch:
        import requests
        headers = {'Accept':'application/vnd.github.raw+json'} if parts.hostname=='api.github.com' else {}
        r = requests.get(url,headers=headers,timeout=180,allow_redirects=False)
        r.raise_for_status()
        if sha256(r.content).hexdigest()!=record['sha256']:
            raise ValueError('New response, restore original edition of '+url)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(r.content)
    if path.stat().st_size!=int(record['bytes']) or sha256(path.read_bytes()).hexdigest()!=record['sha256']:
        raise ValueError('Wrong downloaded file '+str(path))


def verify(root,fetch=False):
    if root.is_relative_to(OUT.parents[1]):
        raise ValueError('Keep raw files outside the repository')
    meta=sources()
    urlmap={}
    originals=read(OUT/'events.csv')
    with TemporaryDirectory(prefix='c33-news-') as tmp:
        base=Path(tmp)
        for category in FOLDERS:
            folder=base/category
            folder.mkdir(parents=True)
            receipt=folder/('raw_receipts.csv' if category=='fx' else 'receipts.csv')
            shutil.copyfile(HERE/category/'receipts.csv',receipt)
            for build in (HERE/category).glob('*.py'):
                shutil.copyfile(build,folder/build.name)
        (base/'fx/sources').mkdir()
        for (area,name),r in meta.items():
            p=root/FOLDERS[area]/name
            obtain(p,r,fetch)
            urlmap[r['url']]=p
            if area in ('macro','asia','fx'):
                dest=base/area/('sources' if area=='fx' else '.')/name
                shutil.copyfile(p,dest)
        count=0
        for r in originals:
            if r['source'].endswith('.pkl'):
                i,wire=re.search(r'Reuters mirror #(\d+), (id[A-Z0-9]+)',r['evidence']).groups()
                record=headline(urlmap[r['source']].read_bytes(),int(i))
                if wire not in record['href']:
                    raise ValueError('Story ID changed for '+r['date'])
                count+=1
        print(len(meta),'raw receipts and',count,'Reuters IDs verified',flush=True)
        for area,script in [('macro','macro_news.py'),('asia','build.py'),('fx','curate.py')]:
            subprocess.run([sys.executable,script],cwd=base/area,check=True)
        events,policy=combine(base/'macro',base/'asia',base/'fx',OUT/'events.csv')
        if events!=originals or policy!=read(OUT/'policy.csv'):
            raise AssertionError('Rebuilt source rows differ from this edition')
        print('Exact row replay. Oil and trade classifications are hand-entered in events.csv.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root',type=Path,default=os.getenv('C33_NEWS'))
    p.add_argument('--fetch',action='store_true')
    args=p.parse_args()
    if not args.input_root:
        p.error('Set C33_NEWS or --input-root to an external source directory.')
    verify(args.input_root.resolve(),args.fetch)
