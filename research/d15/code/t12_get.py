"""Archived notices, local exchange bars and reproducible source receipts for §12."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile
import json
import pandas as pd
import requests

from common import D, END

TMP = D/'.cache/t12'
TMP.mkdir(parents=True,exist_ok=True)
YAHOO = 'https://query1.finance.yahoo.com/v8/finance/chart/'
RAW = 'https://raw.githubusercontent.com/'
DEFENSE = '6f3be5be2c2ba300f5513ac53ca6b9eb37d436c7'
ARCHIVE = 'https://codeload.github.com/asjou/1260H/zip/'+DEFENSE
PRESS = RAW+'asqw77918/Perps-news/c9d2cb11780aa3a2c1526f62f9ff7754db61c7c0/data/news.json'
UNDERLYINGS = ('1810.HK LKCOF HSAI 688012.SS 600764.SS 601186.SS 1186.HK 688788.SS 600990.SS '
               '601117.SS 002189.SZ 600562.SS 002368.SZ 603259.SS 2359.HK 688315.SS 688825.SS').split()
OTHER = '601668.SS 0728.HK 0883.HK'.split()
BENCH = ['^KS11','HSTECH.HK']
DOMESTIC = {'SS':'000001.SS','SZ':'399001.SZ','HK':'^HSI','US':'^IXIC'}
# Ordered by Korea, Japan, Taiwan and US. Proxies are documented in the admission ledger.
PEERS = {
    'smartphones': '005930.KS 6758.T 2357.TW AAPL',
    'geodata': '035420.KS 9474.T 2317.TW GRMN',
    'lidar': '012330.KS 6902.T 2317.TW OUST',
    'chip tools': '240810.KQ 8035.T 3583.TW LRCX',
    'private capital': '003530.KS 8473.T 2881.TW BX',
    'vision': '035420.KS 6701.T 3454.TW 2385.TW MSI',
    'naval electronics': '079550.KS 6814.T 2634.TW GRMN',
    'construction': '000720.KS 1802.T 3703.TW FLR',
    'telecom': '030200.KS 9432.T 2412.TW VZ',
    'radar': '272210.KS 6503.T 2634.TW RTX',
    'financial data': '039490.KS 8697.T 2881.TW ICE',
    'chemical engineering': '028050.KS 1963.T 9933.TW FLR',
    'oil': '096770.KS 1605.T 6505.TW XOM',
    'finance': '105560.KS 8306.T 2881.TW JPM',
    'optics': '009150.KS 7751.T 3008.TW COHR',
    'IT services': '018260.KS 6702.T 6214.TW ACN',
    'drug services': '207940.KS 4901.T 1789.TW TMO CRL',
    'genomics': '038290.KQ 6869.T 4195.TW AZTA ILMN',
    'memory': '000660.KS 005930.KS 285A.T 2408.TW 2344.TW MU',
}
SYMBOLS = sorted(set(UNDERLYINGS + OTHER + BENCH + list(DOMESTIC.values()) + ' '.join(PEERS.values()).split()))


def retrieve(name,url):
    f = TMP/name
    receipt = TMP/(name+'.receipt')
    if not receipt.exists():
        r=requests.get(url,timeout=60,allow_redirects=False,
                       headers={'User-Agent':'D15 research','Accept':'*/*'})
        meta = dict(name=name,url=url,status=r.status_code,utc=datetime.now(UTC).isoformat(timespec='seconds'))
        if r.status_code==200:
            meta.update(sha256=sha256(r.content).hexdigest())
            f.write_bytes(r.content)
        receipt.write_text(json.dumps(meta))
    info=json.loads(receipt.read_bytes())
    assert info['url']==url
    if info['status'] != 200:
        return None
    assert info['sha256']==sha256(f.read_bytes()).hexdigest()
    return f


def chart(symbol, interval='1d'):
    start = '2019-01-01' if interval=='1d' else '2025-01-01'
    lo=int(pd.Timestamp(start,tz='UTC').timestamp())
    hi=int((END+pd.Timedelta(days=1)).tz_localize('UTC').timestamp())
    url=YAHOO+quote(symbol,safe='.-')+f'?interval={interval}&period1={lo}&period2={hi}'
    return retrieve(symbol+'_'+interval+'.json',url)


def inspect(symbol):
    try:
        p=chart(symbol)
        if p is None:
            print('Missing',symbol,flush=True)
            return
        q,=json.loads(p.read_bytes())['chart']['result']
        s=q['meta']
        print(symbol,s.get('longName') or s.get('shortName'),s.get('exchangeTimezoneName'),
              datetime.fromtimestamp(q['timestamp'][0],UTC).date(),
              datetime.fromtimestamp(q['timestamp'][-1],UTC).date(),flush=True)
    except Exception as err:
        print('Failure',symbol,err,flush=True)


DATA = {
    'changes.json': 'flippant-t/Sanction-Scope/942e7236f2bf267a0b9e4fab6d2ba637af353791/site/data/changes.json',
    'rules.json': 'rikiosso/exports-watch/17b80f1c51ba0af3e6451d394ba12307b2d26271/data/notes.json',
    'cmic.json': 'FCC/consolidated-prohibited-entity-list/6e6e7365a6650e80e3d6cbd4393085ff4bb77cf7/references/treasury_ns_cmic_snapshot.json',
    'hstech_raw.json': 'alawahopi-oss/hsi-hstech-walkforward-backtest/5d6779b85492389c20bde4f550cc8feb8782fd69/data/raw/tencent_fqkline_hkHSTECH.json',
    'hstech_wind.json': 'pantheon5100/csi300-wind-chart/144474eb1006f4dba20fa0cc45d434bddc952394/site/markets-data.json',
}


def documents():
    for k, path in DATA.items():
        assert retrieve(k,RAW+path)
    archive = retrieve('defense.zip',ARCHIVE)
    news=retrieve('news.json',PRESS)
    assert archive and news
    with ZipFile(archive) as z:
        for n in z.namelist():
            if '/data/dow-1260h/' in n and n.endswith(('.txt','.json')):
                (TMP/Path(n).name).write_bytes(z.read(n))


def receipts():
    records=[json.loads(p.read_bytes()) for p in sorted(TMP.glob('*.receipt'))
             if p.name not in ['8404.TW_1d.json.receipt','export-readme.md.receipt','hstech_legacy.txt.receipt']]
    pd.DataFrame(records).to_csv(D/'t12_sources.csv',index=False)


if __name__=='__main__':
    documents()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(inspect,SYMBOLS))
    receipts()
