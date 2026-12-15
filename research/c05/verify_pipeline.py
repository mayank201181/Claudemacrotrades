"""Offline integration replay against reacquired public inputs, with no uploads.

From a checkout with C05 changes, use PYTHONPATH=. python <this file> CACHE SNAPSHOTS TEMP
where CACHE has native, official, tech and tl1 from the acquisition scripts,
SNAPSHOTS has the pinned data branch checkouts and TEMP is a new scratch folder.
Inputs, generated HTML fixtures and any raw histories must stay outside Git.
"""
from pathlib import Path
import argparse
import csv
import json
import shutil
import time

import pandas as pd

from technicals import data, feeds, comparisons, publish
from scripts.trendlabels import desk, ta_metrics as m, ta_summary as ta, ta_sources as sources
from scripts.trendlabels import trendlabels as tl


def prepare(cache, snapshots, local, public, fixed):
    local.mkdir(parents=True, exist_ok=True)
    release = cache/'fresh-derived-v2' if fixed else snapshots/'technicals-data'
    now = pd.Timestamp(json.loads((release/'index.json').read_bytes())['snapshot_utc'])
    manifest = {}
    for file in (cache/'native/acquired.csv', cache/'official/coverage.csv'):
        with file.open() as stream:
            manifest.update((r['asset'], r) for r in csv.DictReader(stream))
    updated = {}
    if fixed:
        with (cache/'fresh-v2/coverage.csv').open() as stream:
            updated = {r['asset']: r for r in csv.DictReader(stream)}
    coverage = []
    for asset, (category, name) in feeds.assets().items():
        target, week = data.clock(asset, now)
        inp = cache/'tech'/(asset+'.csv')
        r = manifest.get(asset)
        if asset in updated:
            r = updated[asset]
            files = [cache/'fresh-v2'/d/(asset+'.csv') for d in ('states','bars')]
            inp = next((path for path in files if path.is_file()), files[0])
        if not inp.exists() or not r or not (r.get('state_last') or r.get('last')):
            r = dict(asset=asset, asset_class=category, status='unavailable', rows=0,
                     expected=str(target.date()), last='', last_week=str(week.date()), first='',
                     reason='Missing history in audit replay')
        else:
            dest = local/'states'/inp.name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(inp, dest)
        r.update(name=name)
        if asset in data.yield_feed.BONDS:
            r.update(instrument_type='yield', unit='bp')
        coverage.append(r)
    data.atomic_csv(pd.DataFrame(coverage), local/'coverage.csv')
    release = publish.publish(local, public, Path('technicals/base_rates.csv'), str(now.date()), now.isoformat())
    print('Rebuilt public studies',release['indicator_cells_available'],flush=True)
    return comparisons.build(local, public)


def replay(cache, snapshots, local, public, comp, fixed):
    base = cache/'tl1-fixed-v2' if fixed else snapshots/'trend-data'
    pinned = json.loads((base/'labels.json').read_text())
    if fixed:
        # Use the later acquisition cutoff. Recheck each session against it.
        pinned['generated_utc'] = max(pinned['generated_utc'], comp['as_of'])
    now = pd.Timestamp(pinned['generated_utc']).to_pydatetime()
    inputs = sources.overlays(pinned['generated_utc'], snapshots)
    inputs['technical'] = comp
    bars, rows = {}, []
    for a in tl.ASSETS:
        asset = a['id']
        path = (base if fixed else cache/'tl1')/(asset+'.csv')
        if not path.is_file():
            continue
        f = pd.read_csv(path,index_col='date',parse_dates=True,float_precision='round_trip')
        bars[asset] = m.tl_bars(f)
        meta = next(r for r in pinned['rows'] if r['asset']==asset)
        rows.append(tl.make_row(a,bars[asset],meta['source'],meta.get('note'),now))
    doc = dict(pinned,rows=rows,n_rows=len(rows),n_stale=sum(r['stale'] for r in rows),
               public=False,reversals=tl.reversals(rows))
    del doc['public']
    tech = sources.histories(local,doc['generated_utc'],set(bars),live=False)
    panel = ta.Panel.from_inputs(doc,bars,tech,inputs)
    if hasattr(desk, 'add_ratios'):
        stored = {json.loads(path.with_suffix('.json').read_text())['url']: path.read_bytes()
                  for path in (cache/'ratios').glob('*.bin')}
        def read(url):
            if url not in stored:
                raise FileNotFoundError('No public response')
            return stored[url]
        desk.add_ratios(panel, read=read)
    if hasattr(desk, 'add_drivers'):
        extra = {p.stem: pd.read_csv(p, index_col='date', parse_dates=True)
                 for p in (cache/'divergence').glob('*.csv')}
        desk.add_drivers(panel, extra)
    desk.publish(public,panel)
    actual = json.loads((public/'ta_summary.json').read_bytes())
    ta.guard(actual)
    assert len((public/'ta_summary.txt').read_bytes()) < ta.LIMIT
    assert {m.ALIASES.get(a,a) for a in feeds.assets()} <= {r['asset'] for r in actual['rows']}
    assert {r['asset'] for r in rows} <= {r['asset'] for r in actual['rows']}
    print('Ready',len(tech),'A51 histories and',len(bars),'TL1 histories',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('cache','snapshots','temp'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--reuse',action='store_true')
    parser.add_argument('--fixed',action='store_true')
    args=parser.parse_args()
    if args.temp.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error('Use a directory outside the checkout')
    local=args.temp/'local'
    public=args.temp/'technicals-data'
    comparisons_file=public/'ta_comparisons.json'
    start=time.monotonic()
    if not args.reuse:
        result=prepare(args.cache,args.snapshots,local,public,args.fixed)
        comparisons_file.write_bytes(publish.encoded(result))
        print('Comparisons ready',round(time.monotonic()-start,2),flush=True)
    replay(args.cache,args.snapshots,local,args.temp/'trend-data',json.loads(comparisons_file.read_bytes()),args.fixed)
    print('Seconds',round(time.monotonic()-start,2))


if __name__=='__main__':
    main()
