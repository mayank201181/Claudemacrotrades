"""Reacquire public daily observations using the baseline adapters, never commit inputs.

From project root PYTHONPATH=. python research/c05/collect_technicals.py /path/to/technicals-data /path/outside/repo
Uses the Technicals branch snapshot for the cut. Vendor revisions and missing cached
history mean that these are fresh retrievals, not an archive of the original quotes.
"""
from pathlib import Path
import argparse, json
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from technicals import data, feeds, fx_tail


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('release',type=Path)
    p.add_argument('destination',type=Path)
    p.add_argument('--workers',type=int,default=5)
    p.add_argument('--symbols',nargs='+')
    p.add_argument('--mode',choices=['refresh','backfill','replay'],default='refresh')
    args=p.parse_args()
    if args.destination.resolve().is_relative_to(Path.cwd().resolve()):
        p.error('Keep private inputs outside the checkout')
    snap=json.loads((args.release/'index.json').read_text())
    now=pd.Timestamp(snap['snapshot_utc'])
    root=args.destination/'native'
    out=args.destination/'tech'
    out.mkdir(exist_ok=True,parents=True)
    symbols=args.symbols or list(dict.fromkeys([*feeds.FUTURES,'DXY','SPX','EURUSD','USDJPY','AUDUSD','USDCNH','GBPUSD','USDKRW','USDSGD','USDMXN','EURJPY','AUDJPY','US2Y10Y','EU10Y','EU2Y','US5Y30Y','US2Y30Y',*[x for x in feeds.YAHOO if x!='MOVE'],*[x for x in feeds.assets() if feeds.assets()[x][0].startswith('FX')]]))
    def copy(symbol):
        inputs=[root/d/(symbol+'.csv') for d in ('states','bars')]
        path=next((i for i in inputs if i.is_file()),None)
        if path is not None:
            frame=pd.read_csv(path,usecols=['date',*feeds.OHLC])
            data.atomic_csv(frame[['date',*feeds.OHLC]],out/path.name)
    def pull(symbol):
        row,logs=data.get(symbol,root,now,args.mode)
        print(symbol,row['rows'],row['last'],row['status'],row['reason'][:100],flush=True)
        if row['rows'] and symbol not in fx_tail.cnh_repair.SYMBOLS:
            copy(symbol)
        return row,logs
    with ThreadPoolExecutor(args.workers) as pool:
        results=list(pool.map(pull,symbols))
    rows=[r for r,l in results]
    if args.mode=="replay":
        fx_tail.offshore(rows,root,now,refresh=False)
    else:
        fx_tail.complete(rows,root,now)
    for r in rows:
        if r['rows']:
            copy(r['asset'])
    data.atomic_csv(pd.DataFrame(rows),root/'acquired.csv')
    data.atomic_csv(pd.DataFrame([v for r,l in results for v in l],columns=['asset','date','action','reason']),root/'acquired_log.csv')


if __name__=='__main__':
    main()
