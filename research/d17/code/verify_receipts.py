"""Check local public input bytes against the committed receipts without network access.

The full byte check is for a populated source cache. The compact audit table
preserves the result when the public vendor no longer serves the same bytes.
"""
from collections import Counter
from datetime import datetime
from hashlib import file_digest, sha256
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import csv
import re
import subprocess

D = Path(__file__).resolve().parents[1]
C = D/'cases'
INPUTS = '55fe61521967e75be12c27cf8aa4107548578d0a'
SOURCE_HOSTS = {'api.github.com','codeload.github.com','raw.githubusercontent.com','github.com',
                'www.federalreserve.gov','www.bis.org','data.bis.org','query1.finance.yahoo.com',
                'www.cftc.gov','home.treasury.gov','indexes.nikkei.co.jp','freeserv.dukascopy.com'}


def inventory():
    bag = set()
    for folder in ['common','t02_minute','t02_hour','t03_src','t04_src','t07_raw','t08_src']:
        for p in (D/'.cache'/folder).rglob('*'):
            if p.is_file() and p.suffix not in ['.meta','.receipt']:
                with p.open('rb') as stream:
                    bag.add(file_digest(stream,'sha256').hexdigest())
    raw = subprocess.check_output(['git','show',INPUTS+':finra/margin_statistics.csv'],cwd=D)
    bag.add(sha256(raw).hexdigest())
    return bag


def audit(write=False):
    bag = inventory()
    result = []
    accepted = set()
    for path in sorted(C.glob('*source*.csv')):
        count = Counter()
        for row in csv.DictReader(path.open(encoding='utf-8-sig')):
            link = urlsplit(row['url'])
            assert link.scheme=='https' and link.hostname in SOURCE_HOSTS
            assert not link.password and not link.username
            stamp = next((row.get(k) for k in ('fetched','fetched_utc','retrieved_utc','utc') if row.get(k)),None)
            assert stamp and datetime.fromisoformat(stamp).tzinfo is not None, (path,stamp)
            digest = row.get('sha256','')
            status = row.get('status','observed')
            if path.name=='t06_sources_wanted.csv' or (path.name=='t08_stock_sources.csv' and status!='observed'):
                count['excluded'] += 1
                continue
            assert re.fullmatch('[a-f0-9]{64}',digest) and digest in bag,(path,row.get('file'),digest)
            count['verified'] += 1
            accepted.add(digest)
        result.append(dict(ledger=path.name,receipts=sum(count.values()),verified=count['verified'],
                           excluded_or_unavailable=count['excluded']))
    if write:
        with (C/'receipt_checks.csv').open('w',newline='') as stream:
            f=csv.DictWriter(stream,fieldnames=list(result[0]),lineterminator='\n')
            f.writeheader()
            f.writerows(result)
    else:
        expected = list(csv.DictReader((C/'receipt_checks.csv').open()))
        assert expected==[{k:str(v) for k,v in row.items()} for row in result]
    print('Ledgers',len(result),'accepted rows',sum(r['verified'] for r in result),
          'distinct input digests',len(accepted),'excluded or unavailable',sum(r['excluded_or_unavailable'] for r in result))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write',action='store_true')
    audit(p.parse_args().write)
