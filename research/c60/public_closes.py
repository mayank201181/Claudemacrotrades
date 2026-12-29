"""Optional public replay only. Keep the cache and all hourly data outside Git."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from hybrid import cnh_repair, duka_guard, ny_fx
from technicals import feeds
from vol import sources
from .coverage import load


def collect(root, cache):
    index, assets = load(root)
    cutoff = index['as_of']
    now = pd.Timestamp(cutoff, tz='UTC') + pd.Timedelta(days=1)
    meta = {r['symbol']: r for r in index['universe']}
    symbols = [s for s, a in assets.items() if any(t['iv_info']['history_n'] >= 2 for t in a['tenors'].values())]

    def fetch(s):
        if meta[s]['fx_coverage']['source_counts'][ny_fx.DUKA]:
            feeds.duka_request(s, cache, int(now.timestamp()) - 1, 30000)
        feeds.fetch_yahoo(s, cache, now, 'backfill', True)
        with duka_guard.record(cache, s) as events:
            panel, _ = ny_fx._hourly_panels(s, cache, now, {ny_fx.DUKA, ny_fx.YAHOO})
        for row in events:
            bar = panel.get(row['date'])
            if row['action'] == 'quarantine' and bar and bar.source == ny_fx.DUKA:
                del panel[row['date']]
        if s in cnh_repair.SYMBOLS and duka_guard.ledger(cache, s).is_file():
            with duka_guard.record(cache, s) as events:
                fixed = cnh_repair.load(cache, s, events, refresh=True)
            for event in events:
                d = event['date']
                panel.pop(d, None)
                if d in fixed:
                    source = ny_fx.DUKA if event['action'] == 'verified_bi5' else ny_fx.YAHOO
                    panel[d] = ny_fx.Bar(*fixed[d], source)
        bars = {d: bar[:4] for d, bar in panel.items()
                if '2023-11-01' <= d <= cutoff and d[5:] not in ('12-25', '01-01')}
        sources.write_bars(cache, s, bars)
        return len(bars)

    with ThreadPoolExecutor(4) as pool:
        counts = list(pool.map(fetch, symbols))
    print(len(symbols), 'pairs,', sum(counts), 'completed bars')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('cache', type=Path)
    args = p.parse_args()
    if args.cache.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        p.error('Choose a cache outside the repository')
    collect(args.root, args.cache)
