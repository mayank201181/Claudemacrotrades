"""D15 China SOE source ledger. Only pinned public primary or archive URLs."""
from common import D
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
import requests
import json
import pandas as pd

W = D/'.cache/t08'
W.mkdir(exist_ok=True,parents=True)
RAW = 'https://raw.githubusercontent.com/'


def fetch(item,url):
    p=W/item
    meta=W/(item+'.receipt')
    if not p.exists():
        r=requests.get(url,headers={'User-Agent':'D15-public-research/1.0','Accept':'*/*'},
                       allow_redirects=False,timeout=80)
        if r.status_code != 200:
            raise ValueError((url,r.status_code))
        p.write_bytes(r.content)
        meta.write_text(json.dumps(dict(item=item,url=url,utc=datetime.now(UTC).isoformat(),
                                        sha256=sha256(r.content).hexdigest())))
    receipt=json.loads(meta.read_bytes())
    assert receipt['url']==url and receipt['sha256']==sha256(p.read_bytes()).hexdigest()
    return p


def loads(urls):
    def one(pair):
        try:
            print(pair[0],fetch(*pair).stat().st_size,flush=True)
        except Exception as exc:
            print(pair[0],str(exc),flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one,urls.items()))


def save(x,key):
    x.to_csv(D/f't08_{key}.csv',index=False,date_format='%Y-%m-%d',float_format='%.7g')
