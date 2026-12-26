"""Read public Dukascopy five-minute bid charts using the C20 timestamp convention."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urlencode

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'market'
CACHE.mkdir(parents=True, exist_ok=True)
D = pd.Timedelta(days=1)
URL = 'https://freeserv.dukascopy.com/2.0/index.php?'
HEAD = {'User-Agent': 'Mozilla/5.0', 'Referer':'https://freeserv.dukascopy.com/'}
SOURCES = {'USDJPY':('USD/JPY', '2012-12-01'), 'SP500':('USA500.IDX/USD','2010-01-01'),
           'DollarCFD':('DOLLAR.IDX/USD','2026-04-01')}


def jobs():
    for label,(ticker,first) in SOURCES.items():
        end = pd.Timestamp('2026-12-25',tz='UTC')
        while end >= pd.Timestamp(first,tz='UTC'):
            name = f'{label}_{end:%Y%m%d}.chart'
            url = URL + urlencode(dict(path='chart/json3', instrument=ticker, offer_side='BID',
                                interval='5MIN', time_direction='P', last_update=int(end.timestamp()*1000),
                                limit=5000, splits='true', stocks='true', jsonp='c22chart'))
            yield name,url
            end -= 21*D


def rows(data):
    assert data.startswith(b'c22chart(') and data.endswith(b');')
    return json.loads(data[9:-2])


def download(job):
    name,url = job
    path = CACHE / name
    if path.exists():
        return name,'cached'
    for attempt in range(4):
        try:
            r = requests.get(url,headers=HEAD,timeout=45)
            if r.status_code == 429:
                time.sleep(int(r.headers.get('Retry-After',30)))
                continue
            r.raise_for_status()
            x = rows(r.content)
            path.write_bytes(r.content)
            return name,len(x)
        except (requests.RequestException,AssertionError,ValueError):
            time.sleep(2**attempt)
    return name,'missing'


def manifest():
    for name,url in jobs():
        path = CACHE / name
        if not path.exists():
            yield name,url,None,0
        else:
            data = path.read_bytes()
            yield name,url,hashlib.sha256(data).hexdigest(),len(rows(data))


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for i,(name,result) in enumerate(pool.map(download,jobs())):
            if i % 40 == 0 or result == 'missing':
                print(i,name,result,flush=True)
    pd.DataFrame(manifest(),columns=['file','url','sha256','rows']).to_csv(
        ROOT / 'tables' / 'intraday_sources.csv',index=False)
