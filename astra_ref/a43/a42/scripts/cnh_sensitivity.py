"""Compare USD/CNH noon and vendor daily marks on native and identical windows.

Pass normalized files including calculated crosses. On matched windows both
series use exactly the same start and end. Each retains its own native trailing
daily volatility. Main rankings and the shipped production bundle are untouched.
"""
import argparse
import csv
from pathlib import Path
import numpy as np
import pandas as pd
from engine import (MAX_DATE_LAG, MIN_HIST, STUDY_START, calendar_targets,
                    get_window, iso, load_series)


def window_data(series, shared, targets, first):
    end_i = np.array([np.searchsorted(x.dates, shared) for x in series])
    target = targets[3][shared-first]
    start_i = np.maximum(0, np.searchsorted(shared, target, side="right") - 1)
    start = shared[start_i]
    valid = (start <= target) & (target - start <= MAX_DATE_LAG) & (start >= STUDY_START)
    zs = []
    for instrument, native_ends in zip(series, end_i):
        _, z, usable = get_window(instrument, native_ends[start_i], native_ends, 3)
        valid &= usable
        zs.append(z)
    # Match the monitor's latest-window exclusion and minimum history.
    keep = np.flatnonzero(valid)[:-1]
    if len(keep) < MIN_HIST:
        raise ValueError("Insufficient matched sample")
    return shared[keep], [z[keep] for z in zs]


def stats(scenario, sym, dates, anchor, partner):
    for name, sign in (("up",1),("down",-1)):
        event = sign * anchor >= 1
        directions = [("up", partner >= 1), ("down", partner <= -1)]
        hits_by_side = [(direction, int((event & other).sum()), int(other.sum()))
                        for direction, other in directions]
        direction, hits, partner_hits = max(hits_by_side, key=lambda row:row[1])
        n = len(dates)
        joint = 100 * hits / n
        independent = 100 * int(event.sum()) * partner_hits / n**2
        yield dict(sample=scenario, anchor_direction=name, rank=0, partner=sym,
                   best_direction=direction, n=n, hits=hits, joint_pct=round(joint,6),
                   independent_pct=round(independent,6), gain_pp=round(joint-independent,6),
                   joint_with_up_pct=round(100*hits_by_side[0][1]/n,6),
                   joint_with_down_pct=round(100*hits_by_side[1][1]/n,6),
                   first_end=iso(dates[0]), last_end=iso(dates[-1]))


def run(raw, sources, alternate, asof, out):
    with sources.open() as f:
        meta={r['symbol']:r for r in csv.DictReader(f)}
    if alternate.name != "USDCNH.csv":
        raise ValueError("Alternate input must be named USDCNH.csv")
    main = load_series(raw,meta['USDCNH'],asof)
    alt = load_series(alternate.parent,meta['USDCNH'],asof)
    records=[]
    for sym,row in sorted(meta.items()):
        if sym == 'USDCNH':
            continue
        p = load_series(raw,row,asof)
        first = min(main.dates[0],alt.dates[0],p.dates[0])
        targets = calendar_targets(first, int(np.datetime64(asof,'D').astype(int)))
        for label, anchor in (('official_full',main),('vendor_full',alt)):
            days=np.intersect1d(anchor.dates,p.dates,assume_unique=True)
            dt,(za,zp)=window_data([anchor,p],days,targets,first)
            records.extend(stats(label,sym,dt,za,zp))
        triple=np.intersect1d(np.intersect1d(main.dates,alt.dates,assume_unique=True),
                              p.dates,assume_unique=True)
        dt,(zm,zv,zp)=window_data([main,alt,p],triple,targets,first)
        records.extend(stats('official_matched',sym,dt,zm,zp))
        records.extend(stats('vendor_matched',sym,dt,zv,zp))
    records.sort(key=lambda r:(r['sample'],r['anchor_direction'],-r['hits']/r['n'],r['partner']))
    previous=None
    for row in records:
        group=(row['sample'],row['anchor_direction'])
        rank=rank+1 if group == previous else 1
        row['rank']=rank
        previous=group
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=records[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw',type=Path,required=True,help='Normalized universe, including crosses')
    parser.add_argument('--sources',type=Path,required=True)
    parser.add_argument('--alternate',type=Path,required=True)
    parser.add_argument('--as-of',required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    run(args.raw,args.sources,args.alternate,args.as_of,args.out)
