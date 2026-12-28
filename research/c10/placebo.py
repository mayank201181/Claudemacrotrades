"""C10 randomisation inference from the frozen main daily panel.

Shuffle labelled episode blocks uniformly over feasible starts in their own
calendar years. Preserve every constituent operation's year and session offset,
and require twenty clear sessions between blocks. Reject whole draws so that
the placement order cannot favour any block. Use the same draws for both eras.

The BoJ statistic is a share of first days, conditional on calendar coverage.
The level statistic is a difference of regime-day hit fractions, but the
randomisation unit for inference is the whole episode. No iid session tests.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SEED = 20261217
REPS = 1000
H = 5
GAP = 20


def binary(df, col):
    s = df[col].fillna(0)
    assert set(s.unique()).issubset({0, 1}), col
    return s.to_numpy(dtype=bool)


class Panel:
    def __init__(self, df, boj):
        self.dates = pd.DatetimeIndex(df.date)
        assert self.dates.is_monotonic_increasing and self.dates.is_unique
        self.day = self.dates.to_numpy().astype('datetime64[D]').astype('int64')
        self.year = self.dates.year.to_numpy()
        self.close = df.close.to_numpy(float)
        certified = binary(df, 'certified')
        self.cert = np.flatnonzero(certified)
        assert (np.diff(self.cert) == 1).all(), 'Need contiguous certified history'
        self.buys = np.flatnonzero(binary(df, 'buy') & certified)
        self.starts = self.buys[np.r_[True, np.diff(self.buys) > GAP]]
        assert np.array_equal(self.starts, np.flatnonzero(binary(df, 'episode') & certified))
        assert (self.starts > 0).all()
        self.eligible = certified & np.roll(certified, -H)
        self.eligible[-H:] = False
        self.eras = {'full': certified, 'modern': certified & (self.year >= 2022)}
        self.boj_covered = self.year >= 1998
        self.boj = np.zeros(len(df), dtype=bool)
        for j in self.dates.searchsorted(pd.DatetimeIndex(boj.date)):
            self.boj[max(0, j - 2):j+3] = True
        # Last included t has (t - two calendar years) <= operation date.
        left = self.dates - pd.DateOffset(years=2)
        self.stop_line = left.searchsorted(self.dates, side='right')
        self.stop_regime = self.day.searchsorted(self.day + 365, side='right')
        self.blocks = [self.buys[(self.buys >= lo) & (self.buys < hi)] - lo
                       for lo, hi in zip(self.starts, np.r_[self.starts[1:], len(df)])]
        self.span = np.array([b[-1] for b in self.blocks])
        self.support = []
        for s, offsets in zip(self.starts, self.blocks):
            candidates = self.cert[(self.cert > 0) & (self.year[self.cert] == self.year[s])
                                   & (self.cert + offsets[-1] <= self.cert[-1])]
            same_years = (self.year[candidates[:, None] + offsets] == self.year[s + offsets]).all(axis=1)
            valid = same_years & np.isfinite(self.close[candidates - 1])
            self.support.append(candidates[valid])
            assert s in self.support[-1]
        # Reconstruct rolling line, regime, labels without consuming the main
        # code. Compare against the actual panel before any randomisation.
        regime, near, target_episode = self.states(self.buys)
        for calculated, col in ((regime, 'regime'), (near, 'near')):
            mismatch = np.flatnonzero((calculated != binary(df, col)) & certified)
            assert not len(mismatch), (col, self.dates[mismatch[:10]])
        future = pd.concat([df.buy.shift(-h) for h in range(1, H + 1)], axis=1).max(axis=1)
        assert np.array_equal(target_episode[self.eligible] >= 0, future[self.eligible].to_numpy(bool))

    def states(self, buys):
        """Construct close-t level and regime including operations on t."""
        line = np.full(len(self.close), -np.inf)
        regime = np.zeros(len(line), dtype=bool)
        target_episode = np.full(len(line), -1, dtype=int)
        ep = np.cumsum(np.r_[True, np.diff(buys) > GAP]) - 1
        for k, i in enumerate(buys):
            section = line[i:self.stop_line[i]]
            np.maximum(section, self.close[i - 1], out=section)
            regime[i:self.stop_regime[i]] = True
            target_episode[max(0, i - H):i] = ep[k]
        near = np.isfinite(line) & (self.close >= .99 * line)
        assert np.isfinite(line[regime]).all()
        return regime, near, target_episode

    def shuffle(self):
        rng = np.random.default_rng(SEED)
        emitted = 0
        while emitted < REPS:
            trial = np.column_stack([rng.choice(s, size=4096) for s in self.support])
            order = trial.argsort(axis=1)
            starts = np.take_along_axis(trial, order, axis=1)
            gap = starts[:, 1:] - (starts + self.span[order])[:, :-1]
            for placement in trial[(gap > GAP).all(axis=1)]:
                buys = np.sort(np.concatenate([s + b for s, b in zip(placement, self.blocks)]))
                assert np.array_equal(np.sort(placement), buys[np.r_[True, np.diff(buys) > GAP]])
                assert np.array_equal(self.year[self.buys], self.year[buys])
                yield buys
                emitted += 1
                if emitted == REPS:
                    return

    def statistics(self, buys, draw):
        regime, near, target_episode = self.states(buys)
        first = buys[np.r_[True, np.diff(buys) > GAP]]
        for era, mask in self.eras.items():
            starts = first[mask[first]]
            window = starts[self.boj_covered[starts]]
            sample = mask & self.eligible & regime
            is_hit = target_episode >= 0
            n_near = int((sample & near).sum())
            n_far = int((sample & ~near).sum())
            hit_near = int((sample & near & is_hit).sum())
            hit_far = int((sample & ~near & is_hit).sum())
            n_boj = len(window)
            hit_boj = int(self.boj[window].sum())
            n_hit = len(np.unique(target_episode[sample & is_hit]))
            counts = dict(era=era, draw=draw, n_episodes=len(starts),
                          n_target_episodes_in_regime=n_hit,
                          n_boj_eligible_episodes=n_boj, boj_hits=hit_boj,
                          near_origins=n_near, near_hits=hit_near,
                          other_origins=n_far, other_hits=hit_far)
            # Integer ratios permit exact tie handling in both statistics.
            ratios = {'boj_share': (hit_boj, n_boj),
                      'near_minus_other_5s': (hit_near * n_far - hit_far * n_near, n_near * n_far)}
            for metric, (num, den) in ratios.items():
                yield dict(**counts, metric=metric, numerator=num, denominator=den,
                           value=num / den if den else None, inference_unit='episode')


def summarize(observed, rows):
    valid = [r for r in rows if r['denominator']]
    assert observed['denominator'] and len(rows) == REPS and len(valid)
    values = np.array([r['value'] for r in valid])
    comparison = [r['numerator'] * observed['denominator'] -
                  observed['numerator'] * r['denominator'] for r in valid]
    ties = comparison.count(0)
    lower = sum(c < 0 for c in comparison)
    upper = sum(c > 0 for c in comparison)
    n = len(values)
    p = (1 + upper + ties) / (1 + n)
    return dict(draws=REPS, valid_draws=n, undefined_draws=REPS - n,
                lower=lower, ties=ties, higher=upper,
                pctile_strict=100 * lower / n, pctile_inclusive=100 * (lower + ties) / n,
                upper_tail_p_plus_one=p, null_mean=values.mean(),
                null_p05=np.quantile(values, .05), null_p50=np.quantile(values, .50),
                null_p95=np.quantile(values, .95))


def main():
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    assert manifest['seed'] == SEED
    assert manifest['definitions_sha256'] == hashlib.sha256((ROOT / 'definitions.md').read_bytes()).hexdigest()
    panel = Panel(pd.read_csv(ROOT / 'daily.csv', parse_dates=['date']),
                  pd.read_csv(ROOT / 'boj.csv', parse_dates=['date']))
    obs = list(panel.statistics(panel.buys, 0))
    draws = [r for draw, buys in enumerate(panel.shuffle(), 1) for r in panel.statistics(buys, draw)]
    for row in obs:
        group = [r for r in draws if r['metric'] == row['metric'] and r['era'] == row['era']]
        row.update(summarize(row, group))
        print(row)
    with (ROOT / 'placebo.csv').open('w', newline='') as out:
        fields = ['era', 'metric', 'draw', 'value'] + [f for f in obs[0] if f not in ('era','metric','draw','value')]
        writer = csv.DictWriter(out, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(obs + draws)


if __name__ == '__main__':
    main()
