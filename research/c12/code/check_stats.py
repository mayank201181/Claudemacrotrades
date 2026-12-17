"""Independent, read-only replay of the C12 statistics. Run python code/check_stats.py.

Rebuilds samples, fits and distances from the published event and setup rows
without importing the production analysis modules or downloading any data.
"""
from __future__ import annotations

from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[1]
AS_OF = '2026-12-17T11:42:03Z'
BANKS = ('BoE', 'ECB', 'Fed', 'BoJ', 'RBA', 'BoC', 'RBNZ')
HORIZONS = (0, 1, 5)
SIGNS = {'negative': -1, 'zero': 0, 'positive': 1}
WEEK = 'fx_5d_pct'
BLOCKS = {
    'run': (WEEK, 'fx_21d_pct', 'fx_63d_pct', 'z_5d', 'z_21d', 'z_63d'),
    'trend': ('above_50', 'above_200', 'mom_20_sign', 'from_high_pct', 'from_low_pct'),
    'rates': ('y2_5_bp', 'y2_21_bp', 'repricing_bp'),
    'position': ('tff_net', 'tff_pctile', 'tff_change'),
    'risk': ('rv_ratio', 'dxy_5d_pct'),
    'pricing': ('priced_bp',),
}
FEATURES = sum(BLOCKS.values(), ())
RULES = {'rv_ratio': ('>1', '<=1'), 'tff_pctile': ('>50', '<=50'),
         'from_high_pct': ('>=-5', '<-5'), 'from_low_pct': ('<=5', '>5')}


def read(name):
    return pd.read_csv(ROOT / name, float_precision='round_trip', dtype={'tff_code': str})


def populations(decisions, releases):
    """Construct sample membership from moves and raw quotes, independently of pass flags."""
    for group in ('All', *BANKS):
        d = decisions if group == 'All' else decisions[decisions.bank == group]
        yield group, 'scheduled', d, FEATURES
        pre = d[d.priced_bp >= 17.5]
        yield group, 'pre_17p5', pre, [WEEK]
        if group == 'BoE':
            yield group, 'pre_17p5_BoE_curve', pre[pre.price_method == 'BoE OIS 1m - SONIA'], [WEEK]
        for name, sign in SIGNS.items():
            move = {'negative': 'cut', 'zero': 'hold', 'positive': 'hike'}[name]
            yield group, move, d[np.sign(d.delivered_bp) == sign], [WEEK]
            shock = (d.delivered_bp - d.priced_bp).round(8)
            yield group, 'surprise_' + name, d[np.sign(shock) == sign], [WEEK]
        hikes = d[(d.delivered_bp > 0) & (d.priced_bp >= .7 * d.delivered_bp)]
        yield group, 'priced_hike_70', hikes, [WEEK]
        old = d[d.d03_priced_pct >= 70]
        yield group, 'd03_70_expanded_fx', old, [WEEK]
        yield group, 'd03_70', old, [WEEK]
        swaps = old[old.d03_method == '1m OIS / ZQ']
        yield group, 'd03_ois_zq_70', swaps, [WEEK]
        yield group, 'd03_ois_zq_70_100', swaps[swaps.d03_priced_pct <= 100], [WEEK]
        yield group, 'd03_ois_zq_gt100', swaps[swaps.d03_priced_pct > 100], [WEEK]
        if group == 'All':
            yield group, 'd03_70_ex_Fed', old[old.bank != 'Fed'], [WEEK]
            yield group, 'd03_70_ex_Fed_BoE', old[~old.bank.isin(['Fed', 'BoE'])], [WEEK]
        if group == 'BoE':
            yield group, 'd03_ois_gbpeur_70', swaps, [WEEK]
    for event, rows in releases.groupby('event'):
        fields = [f for f in FEATURES if f not in ('priced_bp', 'repricing_bp') and rows[f].count()]
        yield event, 'release', rows, fields
        for name, sign in SIGNS.items():
            yield event, 'release_' + name, rows[np.sign(rows.release_surprise) == sign], [WEEK]


def check_splits(decisions, releases):
    keys = ['group', 'sample', 'horizon', 'feature']
    table = read('splits.csv').set_index(keys, verify_integrity=True)
    checked, ranks = set(), {}
    for group, sample, rows, fields in populations(decisions, releases):
        prefix = 'd03_' if sample.startswith('d03_') and sample != 'd03_70_expanded_fx' else ''
        strict = sample != 'scheduled' and not sample.startswith(('release', 'pre_'))
        cross = sample == 'd03_ois_gbpeur_70'
        ids = rows.id.to_numpy()
        for horizon, feature in product((1,) if cross else HORIZONS, fields):
            key = group, sample, horizon, feature
            row = table.loc[key]
            checked.add(key)
            x = rows[prefix + feature].to_numpy()
            y = rows['d03_gbpeur_1_pct' if cross else f'{prefix}fx_{horizon}_pct'].to_numpy()
            valid = np.isfinite(x) & np.isfinite(y)
            if strict:
                valid &= x != 0
            rule = RULES.get(feature, ('>0', '<0' if strict else '<=0'))
            assert (row.yes_rule, row.no_rule) == rule, key
            assert row.calendar_n == len(rows) and row.observed_n == np.isfinite(y).sum(), key
            assert row.paired_n == valid.sum(), key
            high = {'>1': x > 1, '>50': x > 50, '>=-5': x >= -5, '<=5': x <= 5}.get(rule[0], x > 0)
            gaps = np.zeros(2)
            for side, mask, weight in [('yes', valid & high, 1), ('no', valid & ~high, -1)]:
                values, labels = y[mask], ids[mask]
                counts = len(values), (values < 0).sum(), (values > 0).sum(), (values == 0).sum()
                assert tuple(row[side + '_' + c] for c in ('n', 'down', 'up', 'flat')) == counts, key
                figures = ['hit_pct', 'median_pct', 'min_pct', 'max_pct']
                observed = [row[side + '_' + c] for c in figures]
                if not len(values):
                    gaps[:] = np.nan
                    assert pd.isna(observed).all(), key
                    assert pd.isna(row[side + '_min_event']) and pd.isna(row[side + '_max_event']), key
                    continue
                expected = [100 * counts[1] / counts[0], np.median(values), min(values), max(values)]
                np.testing.assert_allclose(observed, expected, rtol=0, atol=1e-9, err_msg=str(key))
                assert row[side + '_min_event'] == labels[np.argmin(values)], key
                assert row[side + '_max_event'] == labels[np.argmax(values)], key
                gaps += weight * np.array(expected[:2])
            np.testing.assert_allclose([row.hit_gap_pp, row.median_gap_pct], gaps,
                                       rtol=0, atol=1e-9, err_msg=str(key))
            if sample in ('scheduled', 'release') and min(row.yes_n, row.no_n) >= 10:
                reported = [row.hit_rank, row.median_rank]
                ranks.setdefault(key[:3], []).append((np.abs(gaps).round(10), reported))
            else:
                assert pd.isna(row.hit_rank) and pd.isna(row.median_rank), key
    assert checked == set(table.index) and len(checked) == 2254
    for key, cells in ranks.items():
        scores, reported = map(np.array, zip(*cells))
        # Tied values share the rank one plus the number strictly larger.
        expected = [1 + (scores > s).sum(axis=0) for s in scores]
        np.testing.assert_array_equal(reported, expected, err_msg=str(key))
    print(f'Checked {len(checked)} splits, both tails and all eligible ranks.')


def check_fits(decisions):
    """Use BFGS on signed margins and check the reported full-model score equations."""
    fits = read('code/fit.csv').set_index(['group', 'horizon'], verify_integrity=True)
    keys = ['group', 'horizon', 'feature']
    slopes = read('code/coefficients.csv').set_index(keys, verify_integrity=True)
    models = {'price': ('priced_bp',), 'price_run': (*BLOCKS['run'], 'priced_bp'),
              'other_states': FEATURES[len(BLOCKS['run']):], 'all_states': FEATURES}
    assert set(fits.index) == set(product(('All', *BANKS), HORIZONS))
    assert set(slopes.index.droplevel('feature')) == set(fits.index)
    for (group, horizon), row in fits.iterrows():
        sample = decisions if group == 'All' else decisions[decisions.bank == group]
        target = f'fx_{horizon}_pct'
        sample = sample[sample[target].notna()]
        assert len(sample) == row.n and row.fit == 'in-sample'
        falls = sample[target].lt(0).to_numpy(float)
        for model, fields in models.items():
            columns = {'intercept_' + b: (sample.bank == b).to_numpy(float)
                       for b in sorted(sample.bank.unique())}
            for field in fields:
                raw = sample[field].to_numpy(float, copy=True)
                if field == 'dxy_5d_pct':
                    raw[sample.bank == 'Fed'] = np.nan
                finite = raw[np.isfinite(raw)]
                if len(finite) < 2 or finite.std(ddof=1) <= 1e-10:
                    continue
                columns[field] = np.nan_to_num((raw - finite.mean()) / finite.std(ddof=1))
                missing = np.isnan(raw)
                if field == 'dxy_5d_pct':
                    missing &= (sample.bank != 'Fed').to_numpy()
                if missing.any():
                    columns['missing_' + field] = missing.astype(float)
            x = np.column_stack(list(columns.values()))
            signed = x * (1 - 2 * falls[:, None])
            penalty = np.array([not c.startswith('intercept_') for c in columns])

            def objective(w):
                margin = signed @ w
                loss = np.logaddexp(0, margin).sum() + .5 * np.dot(w[penalty], w[penalty])
                return loss, signed.T @ expit(margin) + penalty * w

            result = minimize(objective, np.zeros(len(columns)), jac=True, method='BFGS', tol=1e-8)
            assert np.max(abs(result.jac)) < 1e-5, (group, horizon, model, result.message)
            brier = np.mean((expit(x @ result.x) - falls)**2)
            assert abs(brier - row[model]) < 1e-8, (group, horizon, model)
            if model == 'all_states':
                published = slopes.xs((group, horizon), level=('group', 'horizon')).log_odds
                assert set(published.index) == set(columns)
                w = published.reindex(columns).to_numpy()
                assert np.max(abs(objective(w)[1])) < 2e-7, (group, horizon)
                np.testing.assert_allclose(w, result.x, atol=1e-5, rtol=0)
        np.testing.assert_allclose([row.run_gain, row.incremental_run_gain, row.full_gain],
                                   [row.price - row.price_run, row.other_states - row.all_states,
                                    row.price - row.all_states], rtol=0, atol=1e-10)
    print(f'Checked {len(fits) * len(models)} in-sample Brier scores and {len(slopes)} coefficients.')


def distances(history, target, sign):
    """Recompute the distance one candidate at a time, including the missing-field cost."""
    sd = history.select_dtypes(include='number').std(ddof=1)
    blocks = dict(BLOCKS, scenario=('surprise_sign',))
    at = target.to_dict() | {'surprise_sign': sign}
    if target.bank == 'Fed':
        at['dxy_5d_pct'] = np.nan
    active = {b: [f for f in fields if pd.notna(at[f]) and sd[f] > 1e-10]
              for b, fields in blocks.items()}
    scale = sd.to_dict()
    candidates = []
    for r in history.itertuples():
        if pd.isna(r.fx_5_date) or r.fx_5_date > target.pre_date:
            continue
        if any(pd.isna(getattr(r, f'fx_{h}_pct')) for h in HORIZONS):
            continue
        if sign is not None and pd.isna(r.surprise_sign):
            continue
        if pd.notna(target.priced_bp) and pd.isna(r.priced_bp):
            continue
        present = matched = total = 0
        costs = {}
        for block, fields in active.items():
            if not fields:
                continue
            observed = [f for f in fields if pd.notna(getattr(r, f))]
            present += int(bool(observed) and block not in ('pricing', 'scenario'))
            matched += len(observed)
            total += len(fields)
            loss = sum(((getattr(r, f) - at[f]) / scale[f])**2 for f in observed)
            costs['dist_' + block] = (loss + len(fields) - len(observed)) / len(fields)
        if present >= 3:
            dist = np.sqrt(sum(costs.values()) / len(costs))
            candidates.append(dict(past_id=r.id, past_date=r.date, distance=dist, state_blocks=present,
                                   matched_fields=matched, active_fields=total,
                                   **{k: np.sqrt(v) for k, v in costs.items()}))
    return pd.DataFrame(candidates).sort_values(['distance', 'past_date', 'past_id'],
                                                 ascending=[True, False, True]).head(10)


def check_nearest(decisions):
    setups = read('code/setup_states.csv')
    snapshots = json.loads((ROOT / 'today.json').read_text())
    today = {(s['event'], s['date']): s for s in snapshots}
    nearest = read('nearest.csv')
    assert len(setups) == len(today) == len(snapshots) == 9 and len(nearest) == 360
    assert set(today) == set(zip(setups.bank, setups.date))
    for _, target in setups.iterrows():
        key = target.bank, target.date
        info = today[key]
        assert set(info) == {'event', 'date', 'pre_state', 'nearest_hit_rate', 'n', 'caveat', 'as_of'}
        assert info['as_of'] == AS_OF and info['n'] == 10 and info['caveat']
        assert target.pre_date == '2026-12-16' and target.date > target.pre_date
        state = target.drop(['id', 'kind', 'event', 'date'])
        assert not any(f.startswith(('action', 'delivered', 'surprise', 'fx_0_', 'fx_1_', 'fx_5_',
                                     'd03_', 'c03_')) for f in state.index)
        assert set(state.index) == set(info['pre_state'])
        for field, v in info['pre_state'].items():
            ref = state[field]
            if v is None:
                assert pd.isna(ref), (key, field)
            elif isinstance(v, str):
                assert v == ref, (key, field)
            else:
                assert abs(v - ref) < 1e-10, (key, field)
        history = decisions[(decisions.bank == target.bank) & (decisions.date < target.date)
                            & (decisions.release_utc < AS_OF)]
        for scenario, sign in {'unknown': None, **SIGNS}.items():
            match = nearest[(nearest.event == target.bank) & (nearest.date == target.date)
                            & (nearest.scenario == scenario)].sort_values('rank')
            assert match['rank'].tolist() == list(range(1, 11)), (key, scenario)
            assert match.pre_date.eq(target.pre_date).all()
            assert match.target_priced_bp.eq(target.priced_bp).all()
            expected = distances(history, target, sign)
            pd.testing.assert_frame_equal(match[expected.columns].reset_index(drop=True),
                                          expected.reset_index(drop=True), atol=1e-10, rtol=0)
            assert match.dist_scenario.isna().all() == (sign is None)
            past = history.set_index('id').loc[match.past_id]
            fields = [f for f in match if f in past and f not in ('event', 'date', 'pre_date')]
            pd.testing.assert_frame_equal(match[fields].reset_index(drop=True),
                                          past[fields].reset_index(drop=True),
                                          check_dtype=False, atol=1e-10, rtol=0)
            for h in HORIZONS:
                hits = past[f'fx_{h}_pct'].lt(0).sum()
                assert match[f'down_{h}_of_10'].eq(hits).all(), (key, scenario, h)
                if sign is None and h == 1:
                    assert info['nearest_hit_rate'] == hits / 10, key
    print(f'Checked {len(nearest)} neighbour ranks, distances and returns and {len(today)} snapshots.')


if __name__ == '__main__':
    events = read('events.csv')
    decisions = events[events.kind == 'decision']
    check_splits(decisions, events[events.kind == 'release'])
    check_fits(decisions)
    check_nearest(decisions)
