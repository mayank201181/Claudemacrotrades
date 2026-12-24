"""Relay MUFG AM histories as three bucket aggregates (A68).

MUFG refuses GitHub-hosted runners (policy 403) but answers the Claude cloud
container. A scheduled cloud routine runs this module, which downloads all
registered MUFG classes, applies the regular engine (same anchors, review
flags, weekly exclusions and global US weights) and writes only yen sums per
bucket. No per-class valuation leaves the container. The Actions job reads
the file from the public flows-mufg branch when its own MUFG request is refused.

    python -m flows.mufg_relay --out DIR
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path

import pandas as pd

from . import engine, mufg
from .expansion import catalogue
from .sources import ROOT, download

START = pd.Timestamp('2016-07-11')
# Constant conversion so the engine's USD review threshold ($25m) applies at about
# the same size. It cancels out: published flows are yen.
YEN = 150.
BUCKETS = {'us': ('Japan', 'us', 'no'), 'hedged': ('hedged', 'us', 'yes'),
           'global': ('global_us', 'global', 'no')}
VERSION = 1


def build(get=download, now=None):
    funds = catalogue(ROOT / 'mufg.csv')
    frames = {}
    for f in funds:
        frame = mufg.parse(get(f['url']), f)
        if frame.empty:
            raise ValueError('Empty MUFG history')
        frames[f['id']] = frame
    return bundle(funds, frames, now)


def bundle(funds, frames, now=None):
    """Bucket totals from already parsed classes. Used by the relay and by a direct answer."""
    now = now or datetime.now(timezone.utc)
    frames = dict(frames)
    closed = []
    # Only issuer-confirmed redemptions (mufg_closed.csv) are zero-filled. Any other
    # class that stops publishing holds the whole relay at its last report.
    redeemed = {r['id']: r for r in catalogue(ROOT / 'mufg_closed.csv')}
    live = [q.index[-1] for k, q in frames.items() if k not in redeemed]
    end = min(live)
    for key, row in redeemed.items():
        q = frames.get(key)
        if q is None or str(q.index[-1].date()) != row['last_report']:
            raise ValueError('MUFG closure record does not match the file')
        tail = pd.bdate_range(q.index[-1], end)[1:]
        if len(tail):
            extra = pd.DataFrame({'nav': q.nav.iloc[-1], 'tr': q.tr.iloc[-1], 'cash': 0.,
                                  'assets': 0.}, index=tail)
            frames[key] = pd.concat([q, extra])
        closed.append(key)
    days = pd.bdate_range(START, end)
    fx = {'JPY': pd.Series(YEN, index=pd.bdate_range(min(q.index[0] for q in frames.values()), end))}
    daily, _, _, _ = engine.aggregate(funds, frames, fx, end, START)
    rows = {}
    out = {}
    for key, (column, bucket, hedge) in BUCKETS.items():
        members = [f for f in funds if f['bucket'] == bucket and f['hedge'] == hedge]
        if not members or column not in daily:
            raise ValueError('Missing MUFG bucket')
        flow = daily[column] * YEN
        assets = pd.DataFrame({f['id']: frames[f['id']].assets.reindex(days).ffill()
                               for f in members}).sum(axis=1, min_count=1)
        first = flow.first_valid_index()
        series = []
        # Trailing nulls (a lagging class) are not new reports: stop at the last complete day.
        last = flow.last_valid_index()
        for d in days[(days >= first) & (days <= last)]:
            v, a = flow.get(d), assets.get(d)
            series.append([d.date().isoformat(),
                           round(float(v), 9) if pd.notna(v) and math.isfinite(v) else None,
                           round(float(a)) if pd.notna(a) else None])
        out[key] = dict(classes=len(members), rows=series)
    return dict(version=VERSION, generated_utc=now.isoformat(timespec='seconds'),
                as_of=end.date().isoformat(), registered=len(funds), closed=len(closed), units='JPY bn flow, JPY assets',
                buckets=out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    doc = build()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'mufg.json').write_text(json.dumps(doc, allow_nan=False, separators=(',', ':')) + '\n')
    print('MUFG relay', doc['as_of'], {k: v['classes'] for k, v in doc['buckets'].items()})


if __name__ == '__main__':
    main()
