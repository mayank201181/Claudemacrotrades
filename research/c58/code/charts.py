"""Top up pre-open S&P observations from C21's public bid candles, sequentially."""
from acquire import M, T, rows
from hashlib import sha256
import csv
import sys
import time
import json
import requests


def run():
    path = M/'charts'
    path.mkdir(exist_ok=True,parents=True)
    dest=(path/'verification.csv') if '--verify' in sys.argv else (T/'chart_sources.csv')
    with dest.open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['file','url','bars','sha256','same_as_C21'])
        for r in rows('c21/tables/market_sources.csv'):
            if not r['file'].startswith(('SP500proxy_','DXproxy_','USDJPY_')) or int(r['rows'] or 0)<1:
                continue
            target=path/r['file']
            if not target.exists():
                for delay in (1.7,10,60,120):
                    time.sleep(delay)
                    try:
                        a=requests.get(r['url'],headers={'User-Agent':'Mozilla/5.0','Referer':'https://freeserv.dukascopy.com/'},timeout=50)
                        if a.status_code==429:
                            time.sleep(max(60,int(a.headers.get('Retry-After',60))))
                            continue
                        a.raise_for_status()
                        data=a.content.strip()
                        if data.startswith(b'c20chart(') and json.loads(data[9:-2]):
                            target.write_bytes(a.content)
                            break
                    except (requests.RequestException,ValueError) as e:
                        print(str(e)[:90],flush=True)
                else:
                    print('unavailable',target.name,flush=True)
                    continue
            blob=target.read_bytes()
            digest=sha256(blob).hexdigest()
            w.writerow([r['file'],r['url'],len(json.loads(blob.strip()[9:-2])),digest,digest==r['sha256']])
            f.flush()


if __name__=='__main__':
    run()
