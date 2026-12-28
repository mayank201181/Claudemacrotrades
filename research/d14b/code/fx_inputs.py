"""D14b – retrieve D14's official FX and dollar inputs, plus BIS carry proxies."""
from pathlib import Path
import sys
import concurrent.futures as cf
import pandas as pd

DIR = Path(__file__).resolve().parents[1]
D14 = DIR / '.cache' / 'd14'
WORK = DIR / '.cache' / 'fx'
WORK.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(D14 / 'code'))
import common
common.CACHE = WORK
from common import get
from references import home
from t12_freeze import FX, price
from paths import paths

EARLY = 'https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB?period1=0&period2=1798243200&interval=1d'
def retrieve():
    urls = pd.read_csv(D14/'tables/source_receipts.csv', index_col=0).url
    files = ['ECB_FX.csv', 'H10.zip', 'exr_more.csv', 'y_DX-Y.NYB_1d','y_TWD=X_1h','t06_bis.zip']
    def fetch(item):
        key,url = item
        try:
            raw = get(url, key, timeout=110)
            print(key, len(raw), flush=True)
        except Exception as e:
            print(key, str(e), flush=True)
    with cf.ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, list(urls.loc[files].items())+[('dx1970',EARLY)]))

LEGACY = dict(DEM='DE',FRF='FR',ITL='IT',NLG='NL',BEF='BE',ESP='ES',ATS='AT')
def ohlc_symbol(cc):
    return cc+('USD' if cc in ('EUR','AUD','NZD','GBP') else '')+'=X'
def ranges():
    from time import sleep
    for cc in FX:
        try:
            key=ohlc_symbol(cc)
            url=f'https://query1.finance.yahoo.com/v8/finance/chart/{key}?period1=473385600&period2=1798243200&interval=1d'
            raw=get(url,'ranges_'+cc,timeout=25,retries=1);print(cc,len(raw),flush=True)
        except Exception as e: print(cc,e,flush=True)
        sleep(1)
OTHER = {
   'bis_fx.zip':'https://data.bis.org/static/bulk/WS_XRU_csv_col.zip',
   'bis_eer.zip':'https://data.bis.org/static/bulk/WS_EER_csv_col.zip',
}
def more():
    def fetch(item):
        key,url=item
        try:
            raw=get(url,key,timeout=120,retries=1)
            print(key,len(raw),flush=True)
        except Exception as e: print(key,e,flush=True)
    with cf.ThreadPoolExecutor(2) as pool: list(pool.map(fetch,OTHER.items()))
if __name__=='__main__':
    retrieve()
    more()
    ranges()
