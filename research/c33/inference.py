"""One family of paired tests. The unit is a UTC news date within kind."""
from __future__ import annotations

import numpy as np
import pandas as pd

from rules import ASSET, CLASSES, PERIODS, STATES

NA = float('nan')


def bh(p):
    """Benjamini–Hochberg adjusted tail areas. Retain ties and original order."""
    p = np.asarray(p, dtype=float)
    if not len(p):
        return p.copy()
    if not (np.isfinite(p).all() and (p >= 0).all() and (p <= 1).all()):
        raise ValueError('Invalid family')
    order = np.argsort(p, kind='stable')
    out = np.empty_like(p)
    scale = p[order] * len(p) / np.arange(1,len(p)+1)
    out[order] = np.minimum.accumulate(scale[::-1])[::-1].clip(max=1.)
    return out


def middle(x, valid, n):
    """Row-wise nanmedian without warnings for empty placebo cells."""
    y = np.sort(np.where(valid, x, np.nan), axis=1)
    i = np.arange(len(n))
    return (y[i,(n-1)//2]+y[i,n//2])/2


def aggregate(x, valid, n, median):
    if median:
        return middle(x, valid, n)
    return np.sum(np.where(valid, x, 0.), axis=1)/np.where(n, n, np.nan)


def statistic(x, b, valid, median, flag=None):
    """Difference to matched days or difference of the two such differences."""
    a = valid if flag is None else valid & (flag == 1)
    n = a.sum(axis=1)
    event = aggregate(x, a, n, median)
    base = aggregate(b, a, n, median)
    if flag is None:
        ref_n = np.zeros_like(n)
        ref = ref_b = np.full(len(n), np.nan)
        diff = event - base
        weight = n
    else:
        c = valid & (flag == 0)
        ref_n = c.sum(axis=1)
        ref = aggregate(x, c, ref_n, median)
        ref_b = aggregate(b, c, ref_n, median)
        diff = event - base - ref + ref_b
        weight = n * ref_n / np.maximum(1, n+ref_n)
    return n, ref_n, event, base, ref, ref_b, diff, diff*np.sqrt(weight)


def tail(stat, two_sided):
    """Missing placebo windows conservatively count against discovery."""
    if not np.isfinite(stat[0]) or len(stat) < 2:
        return NA
    z = np.abs(stat) if two_sided else stat
    return (1 + np.count_nonzero(~np.isfinite(z[1:]) | (z[1:] >= z[0]-1e-12))) / len(z)


def point(x, b, keep, median=False, flag=None):
    if not keep.any():
        return (0, 0, NA, NA, NA, NA, NA)
    def avg(a):
        if not a.size:
            return NA
        return np.median(a) if median else a.mean()
    if flag is None:
        event, base = avg(x[keep]), avg(b[keep])
        return int(keep.sum()), 0, event, base, NA, NA, event-base
    a, r = keep & (flag == 1), keep & (flag == 0)
    event, base = avg(x[a]), avg(b[a])
    ref, ref_b = avg(x[r]), avg(b[r])
    return int(a.sum()), int(r.sum()), event, base, ref, ref_b, event-base-ref+ref_b


def best_years(x, b, valid, years, side=1., flag=None):
    """Largest additive contributions to the tested direction, for stress only."""
    score = (x-b)*side
    if flag is not None:
        a, r = (flag == 1), (flag == 0)
        valid = valid & (a | r)
        score *= np.where(a, 1/max(1,(valid&a).sum()), -1/max(1,(valid&r).sum()))
    contributions = [(float(score[valid & (years == y)].sum()), y) for y in np.unique(years[valid])]
    return [y for _, y in sorted(contributions, reverse=True)[:2]]


def fmt(x, pct=False):
    if pd.isna(x):
        return 'unavailable'
    return f'{100*x:.1f}%' if pct else f'{x:+.2f}z'


def explain(row):
    """Each unsuccessful cell carries its own numerical counterexample."""
    if row['grade'] in ['A','B']:
        return ''
    pct = row['measure'] != 'median'
    a, c, n = row['event'], row['control'], row['n']
    if not n:
        if row['ref_n']:
            return (f'Only the reference group has observations, giving {fmt(row["reference"],pct)} on '
                    f'{row["ref_n"]} dates. Zero flagged dates qualify, so the state effect is unknown.')
        return 'Zero paired dates. Neither a pattern nor a test against matched days is available.'
    if row['test'] in STATES and not row['ref_n']:
        return f'The flagged dates give {fmt(a,pct)} on {n} observations. No reference dates qualify, so the difference is unknown.'
    if row['test'] in STATES:
        first = f'The flagged group gave {fmt(a,pct)} against {fmt(row["reference"],pct)} in the other group.'
    else:
        first = f'Cases gave {fmt(a,pct)} against {fmt(c,pct)} on matched dates.'
    early, late = row['early_edge'], row['late_edge']
    if not row['eligible']:
        why = f'Only {n} paired dates' + (f' and {row["ref_n"]} reference dates' if row['test'] in STATES else '')
        why += ' meet the rule, too few for a grade above C.'
    elif row['grade'] == 'D':
        why = f'The excess changed from {fmt(early,pct)} to {fmt(late,pct)}.' if np.isfinite(early+late) and early*late < 0 else (
            f'The full excess of {fmt(row["edge"],pct)} runs against the hypothesis.')
    elif pd.isna(early) or pd.isna(late):
        why = f'The period counts are {row["early_n"]} and {row["late_n"]}. One period cannot test this effect.'
    else:
        why = f'Excess went from {fmt(early,pct)} to {fmt(late,pct)}. The adjusted probability is {row["q"]:.3f}.'
    side = row['side']
    if np.isfinite(late) and late*side > 0:
        support = f'The later excess of {fmt(late,pct)} still supports the sign.'
    elif np.isfinite(early) and early*side > 0:
        support = f'The early excess of {fmt(early,pct)} remains the support.'
    elif np.isfinite(row['edge']) and row['edge']*side > 0:
        support = 'Only the pooled difference supports it.'
    else:
        support = 'Neither period provides positive evidence for that sign.'
    return ' '.join([first,why,support])


def grades(table):
    df = pd.DataFrame(table)
    eligible = df.eligible & df.p.notna()
    df['q'] = np.nan
    df.loc[eligible,'q'] = bh(df.loc[eligible,'p'])
    df['passes_cut'] = df.q.le(.10)
    df['beats_matched'] = (df.edge * df.side).gt(1e-12)
    df['holds'] = True
    states = df.test.isin(STATES)
    for prefix in ['early_', 'late_']:
        enough = (df[prefix+'n'] >= 3) & (~states | (df[prefix+'ref_n'] >= 3))
        df['holds'] &= enough & ((df[prefix+'edge']*df.side) > 1e-12)
    # A two-sided interaction has no tradable direction until estimated in training.
    df.loc[states & (df.early_edge.isna() | (df.early_edge.abs() < 1e-12)), 'beats_matched'] = False
    score = df[['holds','passes_cut','beats_matched']].astype(int).sum(axis=1)
    flip = (df.early_edge*df.side > 1e-12) & (df.late_edge*df.side < -1e-12)
    flip &= (df.early_n >= 3) & (df.late_n >= 3) & (~states | ((df.early_ref_n >= 3) & (df.late_ref_n >= 3)))
    reverse = flip | (df.edge*df.side < -1e-12)
    df['grade'] = np.select([~eligible, reverse, score.eq(3), score.eq(2)], ['C','D','A','B'], default='C')
    df['explanation'] = [explain(row) for row in df.to_dict('records')]
    for omit in CLASSES:
        keep = eligible & ~df.market.map({**ASSET, 'TU':'rates', 'TY':'rates', 'ES':'equity'}).eq(omit) & df.market.ne('BASKET')
        df['q_without_'+omit] = np.nan
        df.loc[keep,'q_without_'+omit] = bh(df.loc[keep,'p'])
    return df


FIELDS = ['n','ref_n','event','control','reference','reference_control','edge']


class Collector:
    def __init__(self):
        self.tests, self.thin, self.robust = [], [], []

    def evaluate(self, records, market, test, measure, x, b, z=None, fee=None, flag=None,
                 b_fee=None, quoted=None):
        """Each column is one news date. No cross-market pseudo-observations."""
        kind = int(records.kind.iloc[0])
        median = measure == 'median'
        assert records.date.is_unique and len(records)==x.shape[1] and b.shape==x.shape
        years = records.year.to_numpy()
        early = years < 2019
        periods = (np.ones_like(early), early, ~early)
        paired = np.isfinite(x) & np.isfinite(b)
        if flag is not None:
            paired &= np.isfinite(flag)
        two = flag is not None
        key = f'{kind:02}/{market}/{test}/{measure}'
        row = dict(id=key, kind=kind, market=market, test=test, measure=measure)
        live_x, live_b, live, state = x[0], b[0], paired[0], None if flag is None else flag[0]
        dates = records.date.to_numpy()
        if live.any():
            stats = statistic(x,b,paired,median,flag)
            row.update(dict(zip(FIELDS, [s[0] for s in stats[:-1]])))
            row.update(p=tail(stats[-1],two), usable_draws=int(np.isfinite(stats[-1][1:]).sum()))
        else:
            row.update(dict(zip(FIELDS, (0,0,NA,NA,NA,NA,NA))))
            row.update(p=NA, usable_draws=0)
        for scope, mask in zip(PERIODS, periods):
            prefix = '' if scope == 'all' else scope + '_'
            keep = live & mask
            if scope != 'all':
                vals = point(live_x,live_b,keep,median,state)
                row.update(dict(zip((prefix+k for k in FIELDS),vals)))
            if z is not None:
                cmask = keep if state is None else (keep & (state == 1))
                def mid(y):
                    return float(np.median(y[cmask])) if cmask.any() else NA
                row[prefix+'gross_z'] = mid(z)
                row[prefix+'cost_z'] = mid(fee)
                row[prefix+'net_z'] = mid(z-fee)
                row[prefix+'net_2cost_z'] = mid(z-2*fee)
                row[prefix+'control_cost_z'] = mid(b_fee) if b_fee is not None else NA
                row[prefix+'quoted_z'] = mid(quoted) if quoted is not None else NA
                if state is not None:
                    cmask = keep & (state == 0)
                    row[prefix+'ref_gross_z'] = mid(z)
                    row[prefix+'ref_cost_z'] = mid(fee)
                    row[prefix+'ref_net_z'] = mid(z-fee)
            if market in ('NEWS','BASKET'):
                continue
            for arm in ([None] if state is None else [1, 0]):
                valid = keep if arm is None else keep & (state == arm)
                n = int(valid.sum())
                if not 3 <= n <= 9:
                    continue
                thin_mask = paired & mask[None,:]
                if arm is not None:
                    thin_mask &= flag == arm
                raw = statistic(x,b,thin_mask,median)
                # The arm's own deviation from control, not the state interaction.
                values = raw[-1]
                points = [f'{dates[i]}={live_x[i]:.5g}/{live_b[i]:.5g}' for i in np.flatnonzero(valid)]
                def cases(v):
                    return '|'.join(f'{v[i]:.5g}' for i in np.flatnonzero(valid)) if v is not None else ''
                self.thin.append(dict(id=key,period=scope,arm='all' if arm is None else str(arm),
                                      n=n, dates_case_vs_baseline='|'.join(points),
                                      aligned_z=cases(z),cost_z=cases(fee),
                                      chance_one_sided=tail(values,False),chance_two_sided=tail(values,True),
                                      usable_draws=int(np.isfinite(values[1:]).sum()), status='description only'))
        side = -1 if two and row['early_edge'] < -1e-12 else 1
        row['side'] = side
        row['eligible'] = bool((row['n'] >= 5 and row['ref_n'] >= 5) if two else row['n'] >= 10)
        self.tests.append(row)
        best = best_years(live_x, live_b, live, years, side, state)
        rob = dict(id=key, removed_years='|'.join(str(y) for y in best))
        masks = {'drop_best': ~np.isin(years, best), 'drop_crises': ~np.isin(years,[2008,2020]),
                 'exact_clock': records.precision.eq('minute').to_numpy()}
        if kind in (5,6):
            masks['rates_only'] = records.unit.eq('bp').to_numpy()
            masks['votes_only'] = records.unit.eq('net hike votes').to_numpy()
        if kind == 11:
            masks['credit_poll'] = records.consensus.ne('').to_numpy()
        for k, mask in masks.items():
            a, r, v, w, _, _, edge = point(live_x,live_b,live & mask,median,state)
            rob.update({k+'_n':a, k+'_event':v, k+'_control':w, k+'_effect':edge})
            if two:
                rob[k+'_reference_n'] = r
        self.robust.append(rob)
