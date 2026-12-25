"""Fixed descriptive splits and nested in-sample logistic summaries."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit

from fx import BANKS, WINDOWS

BLOCKS = {
    'run': ('fx_5d_pct', 'fx_21d_pct', 'fx_63d_pct', 'z_5d', 'z_21d', 'z_63d'),
    'trend': ('above_50', 'above_200', 'mom_20_sign', 'from_high_pct', 'from_low_pct'),
    'rates': ('y2_5_bp', 'y2_21_bp', 'repricing_bp'),
    'position': ('tff_net', 'tff_pctile', 'tff_change'),
    'risk': ('rv_ratio', 'dxy_5d_pct'),
    'pricing': ('priced_bp',),
}
LABELS = {
    'fx_5d_pct': 'FX 1w', 'fx_21d_pct': 'FX 1m', 'fx_63d_pct': 'FX 3m',
    'z_5d': 'FX 1w z', 'z_21d': 'FX 1m z', 'z_63d': 'FX 3m z',
    'above_50': 'Above 50d', 'above_200': 'Above 200d', 'mom_20_sign': '20d momentum',
    'from_high_pct': 'Within 5% of high', 'from_low_pct': 'Within 5% of low',
    'y2_5_bp': '2y yield 1w', 'y2_21_bp': '2y yield 1m', 'repricing_bp': 'Repricing 1w',
    'tff_net': 'Lev. net', 'tff_pctile': 'Lev. percentile', 'tff_change': 'Lev. change',
    'rv_ratio': 'RV vs median', 'dxy_5d_pct': 'DXY 1w', 'priced_bp': 'Priced bp',
}
assert tuple(LABELS) == sum(BLOCKS.values(), ())
SPECIAL = {'from_high_pct': ('>=', -5), 'from_low_pct': ('<=', 5),
           'rv_ratio': ('>', 1), 'tff_pctile': ('>', 50)}
CLOCK = '17 NY (US DXY daily)'


def condition(name, values):
    op, level = SPECIAL.get(name, ('>', 0))
    test = {'>': np.greater, '>=': np.greater_equal, '<=': np.less_equal}[op]
    other = {'>': '<=', '>=': '<', '<=': '>'}[op]
    return test(values, level), f'{op}{level}', f'{other}{level}'


def stats(v, dates):
    if not len(v):
        return {'n': 0, 'down': 0, 'up': 0, 'flat': 0}
    lo, hi = v.argmin(), v.argmax()
    return dict(n=len(v), down=(v < 0).sum(), up=(v > 0).sum(), flat=(v == 0).sum(),
                hit_pct=100 * (v < 0).mean(), median_pct=np.median(v),
                min_pct=v[lo], min_event=dates[lo], max_pct=v[hi], max_event=dates[hi])


def describe(df, group, sample, features, clock=CLOCK, *, strict=False):
    """One pair of mutually exclusive cells per row. 'yes' satisfies the named rule."""
    dates = df.id.to_numpy()
    if group == 'Fed':
        clock = 'DXY daily proxy'
    elif group != 'All' and clock == CLOCK:
        clock = '17 NY'
    for h in WINDOWS:
        base = dict(group=group, sample=sample, horizon=h, clock=clock,
                    start='last strictly before', end=f'first after +{h} observed sessions',
                    calendar_n=len(df))
        v = df[f'fx_{h}_pct'].to_numpy(float)
        valid = np.isfinite(v)
        base['observed_n'] = valid.sum()
        for col in features:
            z = df[col].to_numpy(float)
            use = valid & np.isfinite(z)
            yes, upper, lower = condition(col, z)
            if strict:
                assert col == 'fx_5d_pct'
                use &= z != 0
                lower = '<0'
            entry = {**base, 'feature': col, 'yes_rule': upper, 'no_rule': lower,
                     'paired_n': use.sum()}
            for side, select in [('yes', use & yes), ('no', use & ~yes)]:
                entry.update({f'{side}_{key}': value for key, value in stats(v[select], dates[select]).items()})
            if entry['yes_n'] and entry['no_n']:
                entry['hit_gap_pp'] = entry['yes_hit_pct'] - entry['no_hit_pct']
                entry['median_gap_pct'] = entry['yes_median_pct'] - entry['no_median_pct']
            yield entry


def breakdown(events):
    """All pre-state columns for decisions and releases. Extra panels isolate the motivating claim."""
    decisions = events[events.kind == 'decision']
    rows = []
    for bank in ['All', *BANKS]:
        df = decisions if bank == 'All' else decisions[decisions.bank == bank]
        rows.extend(describe(df, bank, 'scheduled', LABELS))
        subsets = {name: df.action.eq(name) for name in ('hike', 'hold', 'cut')}
        for sign, name in ((1, 'positive'), (0, 'zero'), (-1, 'negative')):
            subsets['surprise_' + name] = df.surprise_sign.eq(sign)
        subsets['priced_hike_70'] = df.action.eq('hike') & df.priced_share_pct.ge(70)
        # Reconciliation only. Separate the effect of completing FX history
        # from the effect of a refreshed price on the D03 hike population.
        subsets['d03_70_expanded_fx'] = df.d03_passes.eq(1)
        for name, keep in subsets.items():
            rows.extend(describe(df.loc[keep], bank, name, ['fx_5d_pct'], strict=True))
        # Unranked illustration of the motivating threshold fixed to a 25 bp step.
        # Selection is available before delivery and includes every action.
        pre = df[df.priced_bp.ge(.70 * 25)]
        rows.extend(describe(pre, bank, 'pre_17p5', ['fx_5d_pct']))
        if bank == 'BoE':
            same = pre[pre.price_method.eq('BoE OIS 1m - SONIA')]
            rows.extend(describe(same, bank, 'pre_17p5_BoE_curve', ['fx_5d_pct']))
        # Re-run the cited split on D03's exact marks, original pre-week and in-ledger selection.
        original = df[df.d03_passes.eq(1)].copy()
        for h in WINDOWS:
            original[f'fx_{h}_pct'] = original[f'd03_fx_{h}_pct']
        original['fx_5d_pct'] = original.d03_fx_5d_pct
        ois = original[original.d03_method.eq('1m OIS / ZQ')]
        cases = {'d03_70': original, 'd03_ois_zq_70': ois,
                 'd03_ois_zq_70_100': ois[ois.d03_priced_pct.le(100)],
                 'd03_ois_zq_gt100': ois[ois.d03_priced_pct.gt(100)]}
        if bank == 'All':
            cases['d03_70_ex_Fed'] = original[original.bank != 'Fed']
            cases['d03_70_ex_Fed_BoE'] = original[~original.bank.isin(['Fed', 'BoE'])]
        for name, t in cases.items():
            rows.extend(describe(t, bank, name, ['fx_5d_pct'], strict=True))
        if bank == 'BoE':
            cross = ois.copy()
            cross['fx_1_pct'] = cross.d03_gbpeur_1_pct
            rows.extend(r for r in describe(cross, bank, 'd03_ois_gbpeur_70',
                                            ['fx_5d_pct'], strict=True) if r['horizon'] == 1)
    for event, t in events[events.kind == 'release'].groupby('event'):
        country = t.bank.iloc[0]
        clock = ('DXY daily proxy' if country == 'Fed' else '17 NY' if country in BANKS
                 else 'ECB 14:15 Frankfurt' if country in ('ID', 'PH') else 'H.10 noon NY')
        inputs = [c for c in LABELS if c not in ('priced_bp', 'repricing_bp') and t[c].notna().any()]
        rows.extend(describe(t, event, 'release', inputs, clock))
        for sign, name in ((1, 'positive'), (0, 'zero'), (-1, 'negative')):
            by_print = t[np.sign(t.release_surprise).eq(sign)]
            rows.extend(describe(by_print, event, 'release_' + name, ['fx_5d_pct'], clock))
    table = pd.DataFrame(rows)
    eligible = (table.yes_n >= 10) & (table.no_n >= 10) & table['sample'].isin(['scheduled', 'release'])
    for name, field in [('hit_rank', 'hit_gap_pp'), ('median_rank', 'median_gap_pct')]:
        table[name] = table[field].abs().round(10).where(eligible).groupby(
            [table['sample'], table.group, table.horizon]).rank(ascending=False, method='min')
    return table


def standardized(df, features):
    """Centered inputs with missingness separated. The DXY self-cross enters only once."""
    cols = {}
    for f in features:
        s = df[f].astype(float)
        if f == 'dxy_5d_pct':
            s = s.mask(df.bank.eq('Fed'))
        sd = s.std()
        if not np.isfinite(sd) or sd < 1e-10:
            continue
        cols[f] = ((s - s.mean()) / sd).fillna(0)
        missing = s.isna()
        if f == 'dxy_5d_pct':
            missing = missing & df.bank.ne('Fed')
        if missing.any():
            cols['missing_' + f] = missing.astype(float)
    return pd.DataFrame(cols, index=df.index)


def logit(df, h, features):
    """Unpenalized bank intercepts and unit L2 on standardized slopes. No outcome-based selection."""
    dummy = pd.get_dummies(df.bank, prefix='intercept', dtype=float)
    z = pd.concat([dummy, standardized(df, features)], axis=1)
    x, y = z.to_numpy(), df[f'fx_{h}_pct'].lt(0).to_numpy(float)
    penalty = np.r_[np.zeros(dummy.shape[1]), np.ones(z.shape[1] - dummy.shape[1])]

    def objective(w):
        logits = x @ w
        loss = (np.logaddexp(0, logits) - y * logits).sum() + .5 * (penalty * w**2).sum()
        return loss, x.T @ (expit(logits) - y) + penalty * w

    # The largest design has fewer than fifty columns. Direct Newton steps
    # avoid a quasi-Newton stopping rule based on relative loss alone.
    w = np.zeros(x.shape[1])
    for _ in range(60):
        loss, grad = objective(w)
        p = expit(x @ w)
        if np.max(np.abs(grad)) < 1e-7:
            return dict(zip(z.columns, w)), np.mean((y - p)**2)
        hessian = x.T @ ((p * (1 - p))[:, None] * x) + np.diag(penalty)
        step = np.linalg.solve(hessian, grad)
        while objective(w - step)[0] > loss + 1e-10:
            step *= .5
        w -= step
    raise ValueError('Logistic fit did not converge')


def fits(decisions):
    models = {'price': BLOCKS['pricing'],
              'price_run': BLOCKS['pricing'] + BLOCKS['run'],
              'other_states': tuple(c for c in LABELS if c not in BLOCKS['run']),
              'all_states': tuple(LABELS)}
    scores, slopes = [], []
    for bank in ['All', *BANKS]:
        sample = decisions if bank == 'All' else decisions[decisions.bank == bank]
        for h in WINDOWS:
            obs = sample.dropna(subset=[f'fx_{h}_pct'])
            rec = dict(group=bank, horizon=h, n=len(obs), clock=CLOCK if bank == 'All' else (
                'DXY daily proxy' if bank == 'Fed' else '17 NY'),
                       window=f'last strictly before to first strictly after +{h} observed sessions', fit='in-sample')
            for name, cols in models.items():
                coeff, brier = logit(obs, h, cols)
                rec[name] = brier
                if name == 'all_states':
                    slopes.extend(dict(group=bank, horizon=h, feature=c, log_odds=w, n=len(obs),
                                       clock=rec['clock'], window=rec['window'], fit='in-sample')
                                  for c, w in coeff.items())
            rec['run_gain'] = rec['price'] - rec['price_run']
            rec['incremental_run_gain'] = rec['other_states'] - rec['all_states']
            rec['full_gain'] = rec['price'] - rec['all_states']
            scores.append(rec)
    return pd.DataFrame(scores), pd.DataFrame(slopes)
