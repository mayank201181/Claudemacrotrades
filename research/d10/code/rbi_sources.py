"""Pin RBI release indexes, T-bill results and the D08/D09 FBIL and liquidity inputs."""
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from urllib.parse import quote, urlsplit

import pandas as pd
import requests

from sources import WORK, PINS, read_git, verify

WORKING = WORK / 'prior'
BILLS = WORKING / 'bills'
RBI = ('https://raw.githubusercontent.com/imsovikde/rbi-regulatory-archive-1991-2026/'
       '6cbe73bc2837691c20b4d2bcf648e7839908bc26/data/Press-Releases/')
D08 = '590753c4ef3c796014085b8ae2d3c936c4069d47'


def get(path, url, digest=None):
    assert urlsplit(url).hostname in {'api.github.com','raw.githubusercontent.com'}
    assert url.startswith('https://') and path.resolve().is_relative_to(WORKING.resolve())
    if not path.is_file():
        r = requests.get(url, timeout=60, allow_redirects=False,
                         headers={'User-Agent':'D10-public-research/1.0'})
        if r.status_code != 200:
            raise RuntimeError(f'{path.name} HTTP {r.status_code}')
        blob = r.content
        time.sleep(.40)
    else:
        blob = path.read_bytes()
    if digest:
        h = hashlib.sha256(blob).hexdigest() if len(digest)==64 else hashlib.sha1(
            f'blob {len(blob)}\0'.encode()+blob).hexdigest()
        if h != digest:
            raise ValueError(f'input revision changed: {path}')
    if not path.is_file():
        path.write_bytes(blob)
    return blob


def seed():
    verify()
    BILLS.mkdir(parents=True,exist_ok=True)
    for pin, d, k in [(D08,'08','11'), (PINS['d09'],'09','06')]:
        key = f'research/d{d}/code/t{k}'
        for ext in (['_sources.csv','.py','_inputs.py','_auctions.csv'] if d=='08' else ['_sources.csv','.py']):
            (WORKING/f'd{d}t{k}{ext}').write_bytes(read_git(pin,key+ext))
    a = pd.read_csv(WORKING/'d08t11_sources.csv')
    b = pd.read_csv(WORKING/'d09t06_sources.csv')
    jobs = [(WORKING/x.file,x.url,x.sha256) for x in a.itertuples()
            if not x.role.startswith(('RBI','Policy'))]
    jobs += [(WORKING/x.file,x.url,x.sha256) for x in b.itertuples() if not x.file.endswith('res.csv')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda args: get(*args), jobs))
    for r in json.loads((WORKING/'t06_rbi_index.json').read_bytes()):
        if r['name'] in ('2010','2011','2012'):
            get(WORKING/f"t06_{r['name']}.json",r['git_url'])
    series = json.loads((WORKING/'data_seed_manifest.json').read_text())['series']
    bill, = [r for r in series if r['series_id']=='fbil/tbill/3M']
    url = a.loc[a.file.eq('data_seed_manifest.json'),'url'].item()
    get(WORKING/'bill3m.csv',url.replace('manifest.json',bill['file']),bill['sha256'])


def auction_files():
    for y in range(2026,2009,-1):
        index = json.loads((WORKING/f't06_{y}.json').read_bytes())
        assert not index['truncated']
        for entry in index['tree']:
            path = entry['path']
            if '_Press-Release_' not in path:
                continue
            stamp, _, code, title = path.split('_',3)
            if not re.search(r'(?:treasury bills?|t-bill)',title,re.I):
                continue
            if not re.search(r'result|reject',title,re.I) or re.search(r'cut[ -]*off',title,re.I):
                continue
            yield (BILLS/f'{code}.md', RBI+str(y)+'/'+quote(path), entry['sha'])


def download():
    seed()
    jobs = list(auction_files())
    print('T-bill press releases',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for n,_ in enumerate(pool.map(lambda args: get(*args), jobs),1):
            if n%100 == 0:
                print(n,flush=True)


if __name__=='__main__':
    download()
