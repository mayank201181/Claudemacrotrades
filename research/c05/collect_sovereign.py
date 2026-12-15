"""Supplement the audit CSVs with verified official closes when native OHLC is blocked.

Run from the pinned repo with PYTHONPATH=. and the same paths as collect_technicals.py.
No intraday ranges are inferred. Private output directories only.
"""
from pathlib import Path
import argparse,json
import pandas as pd
from technicals import data, sovereign_tail, feeds


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('release',type=Path)
    p.add_argument('destination',type=Path)
    args = p.parse_args()
    if args.destination.resolve().is_relative_to(Path.cwd().resolve()):
        p.error('Keep inputs outside the checkout')
    snap = json.loads((args.release/'index.json').read_text())
    now = pd.Timestamp(snap['snapshot_utc'])
    root = args.destination/'official'
    rows = [dict(asset=s,status='unavailable', asset_class='Rates', reason='no native OHLC',
                 expected=data.clock(s,now)[0].date().isoformat()) for s in sorted(sovereign_tail.FALLBACK)]
    sovereign_tail.complete(rows,root,now)
    for row in rows:
        symbol = row['asset']
        if row.get('last'):
            frame = pd.read_csv(root/'states'/(symbol+'.csv'),usecols=['date',*feeds.OHLC])
            data.atomic_csv(frame[['date',*feeds.OHLC]],args.destination/'tech'/(symbol+'.csv'))
        print(symbol,row['status'],row.get('last'),row.get('rows'),row.get('source'),flush=True)


if __name__=='__main__':
    main()
