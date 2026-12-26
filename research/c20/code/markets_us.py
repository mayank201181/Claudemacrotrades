"""Supplementary overlap and direction audit. Never used for grades.

Exclude nearby USD high-impact calendar entries and retain controls selected
before this screen. Neither rematch ordinary dates nor optimize the radius.
"""
from __future__ import annotations

from bisect import bisect_left
import csv
from functools import lru_cache

import numpy as np
import pandas as pd

from markets import H, KEYS, MARKET, TABLES, csv_out, load_events, stats
from markets_sources import ROOT

TITLE = {'us_chicago': 'Chicago PMI', 'us_claims': 'Unemployment Claims',
         'us_goods': 'Goods Trade Balance', 'us_dallas': 'Dallas Fed Manufacturing Index'}


def flagger():
    events = []
    last = pd.Timestamp('2000-01-01T00:00Z')
    with (ROOT / '.cache/ff.csv').open() as f:
        for r in csv.reader(f):
            if r[1] != 'USD':
                continue
            t = pd.Timestamp(r[0])
            last = max(last, t)
            if r[2] == 'High Impact Expected':
                events.append((t, r[3]))
    events.sort()
    stamps = [r[0] for r in events]

    @lru_cache(maxsize=30000)
    def other(stamp, release):
        if pd.isna(stamp) or stamp + H > last or stamp - H < stamps[0]:
            return 'unknown'
        j = bisect_left(stamps, stamp - H)
        k = bisect_left(stamps, stamp + H)
        names = [name for t, name in events[j:k] if t != stamp or name != TITLE.get(release)]
        return ' | '.join(names)
    return other


def flag(df):
    high = flagger()
    z = df.loc[df.release.str.startswith('us_') & df.horizon.eq('60m')].copy()
    z['other_high'] = [high(t, r) for t, r in zip(z.time_utc, z.release)]
    ordinary = pd.to_datetime(z.ordinary_start, utc=True)
    z['ordinary_high'] = [high(t, '') for t in ordinary]
    z['event_clear'] = z.other_high.eq('') & z.co_state.eq('isolated')
    z['pair_clear'] = z.event_clear & z.ordinary_high.eq('') & z.ordinary.notna()
    # Calendar entries and control dates, no vendor prices.
    csv_out(z[KEYS + ['asset', 'ordinary_start', 'other_releases', 'other_high', 'ordinary_high',
                      'event_clear', 'pair_clear']], 'us_overlap')
    return z


def direction(z, models):
    y = z.merge(models[KEYS + ['model', 'lean', 'surprise']], on=KEYS, how='left')
    y = y.loc[y.lean.ne(0) & y.surprise.notna()].copy()
    y['drift'] = y.pre * y.polarity * y.lean
    y['post'] = y.change * y.polarity * y.lean
    y['match'] = y.ordinary * y.polarity * y.lean
    y['result'] = np.sign(y.surprise) * y.lean
    outputs = []
    groups = MARKET + ['model']
    for key, g in y.groupby(groups):
        for sample, sub in [('full', g), ('event_clear', g[g.event_clear]),
                            ('pair_clear', g[g.pair_clear])]:
            for label, h in [('both', sub), ('above', sub[sub.lean > 0]), ('below', sub[sub.lean < 0])]:
                if h.empty:
                    continue
                row = dict(zip(groups, key))
                row.update(sample=sample, side=label)
                for name, v in [('pre', h.drift), ('post', h.post), ('right', h.loc[h.result > 0, 'post']),
                                ('wrong', h.loc[h.result < 0, 'post']), ('tie', h.loc[h.result == 0, 'post']),
                                ('priced', h.loc[h.drift > 0, 'post']), ('unpriced', h.loc[h.drift <= 0, 'post']),
                                ('ordinary', h.match)]:
                    if sample == 'event_clear' and name == 'ordinary':
                        v = v[h.pair_clear]
                    row.update(stats(v, name))
                    row[name + '_positive'] = int(v.gt(0).sum())
                    row[name + '_flat'] = int(v.eq(0).sum())
                # Subtract the ordinary change within each pair before
                # summarising. Positive = a larger move in the call direction.
                paired = h if sample == 'full' else h[h.pair_clear]
                gap = paired.post - paired.match
                for label2, v in [('right_excess', gap[paired.result > 0]),
                                  ('wrong_excess', gap[paired.result < 0])]:
                    row.update(stats(v, label2))
                    row[label2 + '_positive'] = int(v.gt(0).sum())
                    row[label2 + '_flat'] = int(v.eq(0).sum())
                outputs.append(row)
    csv_out(pd.DataFrame(outputs), 'us_directions')


def chicago_pre_clock(z, x):
    """Separate the last bar from the prior 55 minutes. Descriptive audit."""
    k = z[(z.release == 'us_chicago') & z.asset.isin(['TY', 'DX'])].copy()
    y = k.merge(x[KEYS + ['model', 'lean', 'surprise']], on=KEYS, how='left')
    y = y[y.lean.ne(0)].copy()
    out = []
    for (asset, unit, model), g in y.groupby(['asset', 'unit', 'model']):
        for label, q in [('full', g), ('event_clear', g[g.event_clear]),
                         ('pair_clear', g[g.pair_clear])]:
            if q.empty:
                continue
            record = dict(asset=asset, unit=unit, model=model, sample=label)
            for name in ('event_55', 'event_5', 'pre', 'change', 'control_55', 'control_5'):
                s = q[name] * q.polarity * q.lean
                if name.startswith('control') and label == 'event_clear':
                    s = s[q.pair_clear]
                record.update(stats(s, name))
                record[name + '_positive'] = int(s.gt(0).sum())
                record[name + '_flat'] = int(s.eq(0).sum())
            out.append(record)
    csv_out(pd.DataFrame(out), 'chicago_clock')


def screen(df, x):
    z = flag(df)
    counts = []
    for key, g in z.groupby(MARKET):
        for name, w in [('full', g), ('event_clear', g[g.event_clear]),
                        ('pair_clear', g[g.pair_clear])]:
            row = dict(zip(MARKET, key))
            row['sample'] = name
            for group in ('above', 'below', 'near'):
                row.update(stats(w.loc[w.group == group, 'change'], group))
            row.update(stats(w.change, 'all'))
            row.update(stats(w.loc[w.holiday, 'change'], 'holiday'))
            row.update(stats(w.loc[~w.holiday, 'change'], 'other'))
            row.update(stats(w.loc[w.pair_clear if name != 'full' else w.ordinary.notna(), 'ordinary'],
                             'ordinary'))
            counts.append(row)
    csv_out(pd.DataFrame(counts), 'us_screen')
    direction(z, x)
    chicago_pre_clock(z, x)


def main():
    data = pd.read_csv(TABLES / 'market_events.csv', parse_dates=['time_utc'])
    screen(data, load_events())


if __name__ == '__main__':
    main()
