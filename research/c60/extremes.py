"""Inspect the largest absolute default-lookback scores on the public replay."""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path

from .coverage import LABELS, load, observations

TERMS = {name: t for t, name in LABELS.items() if t != 504}
NAMES = dict(gamma='Gamma', vega='Vega', fva='FVA', correlation='Correlation', spread='IV − RV')


def inspect(assets, doc):
    tape = defaultdict(dict)
    for r in observations(assets):
        tape[r['symbol'], r['tenor']][r['date']] = r['iv']

    def leg(c):
        return c + 'USD' if c + 'USD' in assets else 'USD' + c

    def adjacent(pair, terms, day):
        neighbours = set()
        for t in terms:
            i = list(TERMS.values()).index(t)
            neighbours.update(list(TERMS.values())[max(0, i-1):i+2])
        marks = []
        for t in sorted(neighbours - set(terms)):
            days = tape[pair, t]
            stamp = max((d for d in days if d <= day), default=None)
            if stamp:
                lag = (date.fromisoformat(day)-date.fromisoformat(stamp)).days
                if lag <= 7:
                    marks.append(f'{LABELS[t]} {days[stamp]:.2f}' + (f' (−{lag}d)' if lag else ''))
        return ', '.join(marks) or '—'

    def triangles(pair, terms, day):
        checks = []
        for s in assets:
            if 'USD' in s:
                continue
            a, b = leg(s[:3]), leg(s[3:])
            if pair not in (s, a, b):
                continue
            for t in terms:
                u, v, cross = [tape[k,t].get(day) for k in (a,b,s)]
                if u and v and cross:
                    rho = (u*u+v*v-cross*cross)/(2*u*v)
                    checks.append(f'{s} {LABELS[t]} {rho:+.2f}' + (' outside' if abs(rho)>1 else ''))
        return ', '.join(checks) or '—'

    for kind, group in doc['maps'].items():
        candidates = [(r, label) for label, looks in group.items() for r in looks['1Y']['rows']]
        top = sorted(candidates, key=lambda z: (-abs(z[0]['score']), z[0]['age'], z[0]['pair'], z[1]))[:10]
        for r, label in top:
            pair, stamp = r['pair'], r['date']
            ts = [TERMS[v['tenor']] for v in r['inputs'] if v['symbol'] == pair]
            inputs = ', '.join(f"{v['tenor']} {v['iv']:.2f} ({v['n'] or '?'})" for v in r['inputs'])
            yield [NAMES[kind], pair+' '+label, stamp, f"{r['score']:+.1f}", str(r['x']['n']),
                   inputs, adjacent(pair, ts, stamp), triangles(pair, ts, stamp)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('preview', type=Path)
    args = parser.parse_args()
    index, assets = load(args.root)
    doc = json.loads(args.preview.read_bytes())
    assert doc['preview'] and index['build_id'] == doc['build_id']
    print('| Map | Pair | IV date | Score | Prior days | IV % (prints) | Neighbours % | Triangle ρ |')
    print('|---|---|---|---:|---:|---|---|---|')
    for row in inspect(assets, doc):
        print('| ' + ' | '.join(row) + ' |')
