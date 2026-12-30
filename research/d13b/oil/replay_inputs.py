"""Inputs for an all-asset T01 search audit. No test outcomes generated here."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys
import types

from inputs import OIL, source

ROOT = OIL/'.cache'/'replay'
DETAIL = ROOT/'detail'
DETAIL.mkdir(exist_ok=True,parents=True)


def d13module(name):
    # Execute the exact archived source, relocating its cache under this study.
    mod = types.ModuleType(name)
    mod.__file__ = str(ROOT/'code'/(name+'.py'))
    sys.modules[name] = mod
    exec(compile(source('d13/code/'+name+'.py'), mod.__file__, 'exec'), vars(mod))
    return mod


common, clocks, _, states, event_stats, scan, quotes = [
    d13module(k) for k in ['common','clocks','t04_sources','states','event_stats','t01','t01_quotes']]
for name in ('t01_oil','t01_asia','t01_splits','t01_quote_splits'):
    (DETAIL/(name+'.csv')).write_bytes(source('d13/detail/'+name+'.csv'))


def preload():
    # Reuse exact Yahoo response bytes if already cached in Item 1.
    cache = OIL/'.cache'/'public'
    for symbol in ('BZ=F','CL=F','^OVX'):
        for key in (f'y_{symbol}_1d',f'y_{symbol}_1h'):
            for suffix in ('','.json'):
                path=cache/(key+suffix)
                if path.exists():
                    shutil.copyfile(path,common.CACHE/path.name)
    urls = [(scan.BRENT,'Brent_Oil_Futures_Historical_Data.csv')]
    urls += [(quotes.PACKAGE+repo+'/zip/'+rev,'proxy_'+repo+'.zip') for repo,rev in quotes.HIST.items()]
    pair='OANDA_USDJPY_USDJPY'
    urls += [('https://codeload.github.com/bunqii/'+pair+'/zip/'+clocks.PINS['USDJPY'],pair+'.zip')]
    def collect(job):
        url, key = job
        try:
            print(key,len(common.get(url,key,timeout=180,retries=1)),flush=True)
        except Exception as exc:
            print(key,type(exc).__name__,getattr(exc,'code',''),flush=True)
    def daily(job):
        print(job,len(common.yahoo(*job)),flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(collect,urls))
        list(pool.map(daily,[(sym,i) for sym in list(scan.SYMS.values())+list(scan.ASIA.values())
                             for i in ('1d','1h')]))


if __name__=='__main__':
    preload()
