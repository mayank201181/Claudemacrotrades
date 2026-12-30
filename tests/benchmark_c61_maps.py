"""Offline dense two-year stress test. Run PYTHONPATH=. python tests/benchmark_c61_maps.py."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from scripts.freshness import is_session
from vol import dtcc, engine, maps, maps_audit, sources
from vol.print_mix import PrintMix


def benchmark(root):
    end = date(2026, 12, 29)
    known = str(end + timedelta(days=1))
    dates = [str(d) for i in range(730, -1, -1)
             if is_session('FX', d := end - timedelta(days=i))]
    symbols = sorted(sources.fx_universe())
    meta = [dict(symbol=s, asset_class='fx') for s in symbols]
    index = dict(universe=meta, as_of=str(end), build_id='a'*20)
    rng = np.random.default_rng(61)
    for s in symbols:
        closes = 100*np.exp(rng.normal(0, .005, len(dates)).cumsum())
        sources.write_bars(root, s, {d: (c, c+1, c-1, c) for d, c in zip(dates, closes)})

    # Reconstruct forward-only and mixed histories from different daily medians.
    rows = []
    for d in dates:
        tape, groups = {}, {}
        for s in symbols:
            tape[s] = []
            for t, (lo, hi) in dtcc.BUCKETS.items():
                v = round(rng.uniform(9, 10), 4)
                trades = [[v+j/10, (lo+hi)//2, 0, int(j < 3)] for j in range(5)]
                groups[s, t] = trades
                tape[s].extend(trades)
        rows.extend(dtcc.quote_rows(d, {d: groups}))
        dtcc.gzip_json(root/'dtcc/days'/(d+'.json.gz'),
                       dict(date=d, version=dtcc.VERSION, raw=sum(map(len, tape.values())), atm=tape, spot_gaps=[]))
    mix = PrintMix(root, rows, str(end), known, dtcc.configure())
    candidate = root/'candidate/maps5.json'
    print(f'Synthetic: {len(symbols)} pairs, {len(dates)} sessions, {len(rows)} quotes', flush=True)
    start = perf_counter()
    doc = maps.build(root, meta, rows, str(end), known, index['build_id'], mix=mix, five_day=True)
    engine.dump(candidate, doc)
    maps_audit.report(candidate, index)
    path = candidate.replace(root/'maps5.json')
    elapsed = perf_counter() - start
    points = [r for terms in doc['maps'].values() for looks in terms.values()
              for group in looks.values() for r in group['rows']]
    assert points and all('comparison' in r for r in points)
    print(f'{len(points)} forward points with mixed comparisons, {path.stat().st_size} bytes, {elapsed:.2f}s')


if __name__ == '__main__':
    with TemporaryDirectory() as temp:
        benchmark(Path(temp))
