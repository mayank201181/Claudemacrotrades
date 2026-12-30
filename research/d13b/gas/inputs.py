"""Pinned D13 data and code. 'python -B inputs.py' fetches source material only."""
import sys
import json
import hashlib
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

BASE = Path(__file__).resolve().parent
CACHE = BASE / '.cache'
SCAN = '5205a4d9ca2bd47aacc48511af12c3b03ad902cf'
CODE = CACHE / 'code'
CODE.mkdir(parents=True, exist_ok=True)
sys.dont_write_bytecode = True
if (CACHE/'arrow').is_dir():
    sys.path.insert(0,str(CACHE/'arrow'))
sys.path.insert(0, str(CODE))


def d13(path):
    return subprocess.check_output(['git','show',f'{SCAN}:research/d13/{path}'], cwd=BASE)


for module in ('common', 'event_stats', 'states', 't04_sources', 't08', 't08_events'):
    (CODE / f'{module}.py').write_bytes(d13(f'code/{module}.py'))
for table in ('events', 'splits', 'sources', 'december', 'storage', 'paths'):
    (CACHE / (table+'.csv')).write_bytes(d13(f'data/t08_{table}.csv'))

import common
import t04_sources
import t08

EXTRA = {
    'gassco.csv':('https://raw.githubusercontent.com/Conrad288/north-sea-gas-monitor/'
        '709724bf3c5c8978413986449ed9711c6d48890e/data/history/acer_gassco_umm_messages.csv',
        '93540512734b42fd63bba7ddb945578f9446ae48b31dc465ce30fcd5f5c1769f'),
    'gie_agsi.parquet':('https://raw.githubusercontent.com/yieldchaser/Supply-Demand-Flows/'
        'ab41abe2a8046fe4976932f4277548a8a98a3b16/data/curated/gie_agsi.parquet',
        'a7fad34e7049c7dba3c650f6e1dd828da5d62a542aeec206f998d268d4a7a865'),
}
CME = ('https://raw.githubusercontent.com/c6npvbbvp9-creator/cvu_futures/'
       'd00a5b98119e5ee94ba5b76dae67ea29dffdff5f/data/CME_Futures_Database.xlsx')
SYMS = ('TTF=F','NBP=F','UKG=F','NG=F','BZ=F','MTF=F','CPO=F','HO=F','NICK.L',
        'TTFF27.NYM','TTFG27.NYM','TTFH27.NYM','TTFK27.NYM')


def fetch(sym):
    if sym in EXTRA:
        url, sha = EXTRA[sym]
        assert hashlib.sha256(common.get(url,sym)).hexdigest() == sha
    elif sym == 'curve':
        raw = common.get(t08.CURVE, 'curve.csv')
        sha = pd.read_csv(CACHE/'sources.csv').set_index('series').loc['M1','sha256']
        assert hashlib.sha256(raw).hexdigest() == sha
    elif sym == 'cme':
        raw = common.get(CME,'cvu.xlsx')
        assert hashlib.sha256(raw).hexdigest() == '1420fe278d34b97b0292a51baa20b9d099deb0d2b593c89e0ab7109ee598e645'
    elif sym == 'storage':
        raw = common.get(t08.AGSI, 'storage_raw.csv')
        sha = pd.read_csv(CACHE/'sources.csv').set_index('series').loc['EU18 fill %','sha256']
        assert hashlib.sha256(raw).hexdigest() == sha
    elif sym in t04_sources.SOURCES:
        t04_sources.load(sym)
    else:
        url = ('https://query1.finance.yahoo.com/v8/finance/chart/'+sym+
               '?period1=473385600&period2=1798243200&interval=1d')
        raw = common.get(url, f'y_{sym}_1d')
        q = json.loads(raw)['chart']['result'][0]
        print(sym, q['meta'].get('shortName'), q['meta'].get('currency'), len(q['timestamp']))


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, ['curve','storage','cme','brent.xls',*EXTRA,*SYMS,*[x for x in t04_sources.SOURCES if x.startswith('par-')]]))
