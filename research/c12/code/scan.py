"""Offline replay of descriptive outputs using the frozen C12 panels."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from metrics import breakdown, fits
from neighbours import readouts
from panel import save


def read(name):
    return pd.read_csv(name, dtype={'tff_code':str}, float_precision='round_trip')


def scan():
    events = read('events.csv')
    pending = read('code/setup_states.csv')
    mp = events[events.kind.eq('decision')]
    table = breakdown(events)
    scores, slopes = fits(mp)
    neighbours, snapshots = readouts(mp, pending)
    save(table, 'splits.csv')
    save(scores, 'code/fit.csv')
    save(slopes, 'code/coefficients.csv')
    save(neighbours, 'nearest.csv')
    Path('today.json').write_text(json.dumps(snapshots, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    print(f'{len(mp)} decisions • {len(events)-len(mp)} releases • {len(table)} comparisons')
    print(scores.loc[scores.group == 'All'].round(6).to_string(index=False))
    print(neighbours.loc[neighbours['rank'] == 1].pivot(
        index=['date', 'event'], columns='scenario', values='down_1_of_10').to_string())


if __name__ == '__main__':
    scan()
