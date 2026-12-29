"""Run the production maps on the dated, publicly recoverable subset only."""
import argparse
import csv
from datetime import date, timedelta
from pathlib import Path

from vol import engine, maps
from .coverage import load, observations


def replay(root, private, out):
    index, assets = load(root)
    stamp = index['as_of']
    known = (date.fromisoformat(stamp) + timedelta(days=1)).isoformat()
    checks = []
    for s in assets:
        f = engine._book(private, assets[s], engine.day(stamp))
        assets[s]['asset_class'] = 'fx'
        assets[s]['coverage_breaks'] = [engine.day(b) for a, b in zip(f.index, f.index[1:]) if (b-a).days > 20]
        if f.empty:
            continue
        for term, cell in assets[s]['tenors'].items():
            o = engine.outcomes(f, assets[s], int(term))
            current = cell['current']
            ends = list(map(engine.iso, o['end']))
            row = dict(pair=s, tenor=term, end=current['end'])
            for k in ('classic_rv', 'range'):
                v = engine.num(o[k][ends.index(current['end'])]) if current['end'] in ends else None
                row[k+'_delta'] = round(v-current[k], 8) if v is not None and current[k] is not None else None
            checks.append(row)
    doc = maps.build(private, assets.values(), observations(assets), stamp, known,
                     index['build_id'], preview=True)
    engine.dump(out / 'maps.json', doc)
    engine.dump(out / 'vol.json', index)
    if checks:
        with (out / 'close_checks.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, list(checks[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(checks)
    for kind, specs in doc['maps'].items():
        for term, looks in specs.items():
            print(kind, term, *(len(group['rows']) for group in looks.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('vol_tree', 'private', 'out'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    replay(args.vol_tree, args.private, args.out)
