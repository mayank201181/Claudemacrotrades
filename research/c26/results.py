"""Publish normalized paths, date-weighted absorption, convergence and rank tables."""
from __future__ import annotations

import json
import gzip
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from public import BARS, RAW, ROOT, REPO, NY_CUT, AS_OF, read
from definitions import CLASSES, STATES, UNIVERSE, EAST, ASIA_SOURCES, NY_SOURCES, WEST
from study import TABLES, export


def inventory(frame):
    """One daily inventory record per requested name, including clock caveats.

    A vendor range can contribute to OHLC coverage without passing the much
    stricter time and liquidity tests for a shock or response.
    """
    kinds = {'US2Y':'tvc','DE2Y':'inventory','DE10Y':'inventory','UK10Y':'inventory',
             'JP10Y':'inventory','DXY':'reference','KRW':'onshore','INR':'onshore',
             **dict.fromkeys(['IDR','PHP','TWD','MYR','THB','BRL'],'reference')}
    rows = []
    lookup = frame.set_index(['market','kind'])
    for name in UNIVERSE:
        kind = kinds.get(name,'daily')
        item = lookup.loc[name,kind]
        label = 'daily range'
        if kind in ('tvc','inventory','reference'):
            label = 'inventory only, use other clocks for analysis'
        if name == 'AU10Y':
            label = 'official close only, vendor OHLC failed overlap minimum'
        rows.append(dict(market=name, asset=CLASSES[name], base_name=name not in ('SOX','DXY'),
                         kind=kind, ohlc=item.ohlc, first_ohlc=item.first_ohlc, last_ohlc=item.last_ohlc,
                         clock=item.clock, scope=label, source=item.source))
    export(pd.DataFrame(rows), 'universe.csv')


def inputs():
    rows, rolls = [], []
    for path in sorted(BARS.glob('*/*.json')):
        rec = json.loads(path.read_bytes())
        name = rec['market']
        b = read(name, rec['kind'])
        rec.update(asset=CLASSES.get(name, 'state'), retrieved_utc='2026-12-26',
                   starts_used=int(b.usable.sum()) if 'usable' in b else rec['opens'])
        usable = b.open.notna() if 'usable' not in b else b.usable.eq(1)
        for stem, mask in [('open',usable), ('close',b.close.notna()),
                           ('ohlc',b[['open','high','low','close']].notna().all(axis=1))]:
            rec['first_'+stem] = b.index[mask].min()
            rec['last_'+stem] = b.index[mask].max()
        rows.append(rec)
        if 'roll' in b:
            kind = 'estimated first new leg, night link dropped'
            if name == 'JGB_F':
                kind = 'identified new contract, no overnight link'
            if name == 'US2_F':
                kind = 'possible switch date, intraday only on all dates'
            if name == 'BUND_F':
                kind = 'possible switch date, remove inter-hour jumps'
            for day in b.index[b['roll'].eq(1)]:
                rolls.append({'market': name, 'date': day, 'rule': kind})
    frame = pd.DataFrame(rows)
    export(frame, 'markets.csv')
    inventory(frame)
    export(pd.DataFrame(rolls), 'roll_days.csv')
    # Publish provenance, not bytes. Include only the allowlisted data
    # used by the pipeline. Exploratory coverage probes are not a source.
    manifest = []
    recorded = {url for rec in (ROOT/'receipts').glob('*.json') for url in json.loads(rec.read_bytes())}
    for path in sorted(RAW.glob('*/*.json')):
        m = json.loads(path.read_bytes())
        if not all(k in m for k in ('url', 'sha256', 'utc')):
            continue
        url = m['url']
        if url not in recorded:
            continue
        manifest.append(m)
    for p in sorted((ROOT/'c13'/'yahoo'/AS_OF).glob('*-1h.json.gz')):
        symbol = p.name.removesuffix('-1h.json.gz')
        url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + symbol + '?interval=1h&range=729d'
        manifest.append(dict(url=url, sha256=sha256(gzip.decompress(p.read_bytes())).hexdigest(),
                             utc=pd.Timestamp(p.stat().st_mtime, unit='s', tz='UTC').isoformat()))
    export(pd.DataFrame(manifest).sort_values('url'), 'retrievals.csv.gz')
    for filename in ['fx/fx_shift.csv', 'fx/fx_spread.csv', 'fx/twd_open_checks.csv', 'rates/checks.csv', 'rates/inventory_checks.csv']:
        p = ROOT / filename
        export(pd.read_csv(p), 'rate_checks.csv' if p.name == 'checks.csv' else p.name)
    export(pd.read_csv(ROOT / 'repeated_bars.csv'), 'repeated_bars.csv')
    export(pd.read_csv(ROOT / 'vix_dates.csv'), 'vix_dates.csv')
    calendar = pd.read_csv(ROOT / 'local_events.csv')
    counts = calendar.groupby(['country', 'source']).day.agg(first='min', last='max', dates='nunique')
    export(counts.reset_index(), 'news_sources.csv')


def load_cases():
    key = pd.read_csv(TABLES / 'coverage.csv')
    d = pd.read_csv(TABLES / 'events.csv.gz', low_memory=False)
    d = d.merge(key[['pid', 'direction', 'source', 'target', 'lane', 'kind', 'mode']], on='pid', validate='m:1')
    for col in ['event', 'receipt', 'end1', 'end4', 'end5']:
        d[col] = pd.to_datetime(d[col])
    for c in ['large', 'under', 'over', 'broken', 'opposite', 'holiday']:
        d[c] = d[c].eq(True)
    return d


def split(d, endpoint):
    yield 'all', d
    yield 'to18', d.loc[d[endpoint] < '2019-01-01']
    yield 'from19', d.loc[d.event >= '2019-01-01']


def states(d):
    yield 'all', d
    for state, col, val in zip(STATES[1:], ['vix']*2+['move']*2+['corr']*2, [1, 0]*3, strict=True):
        yield state, d.loc[d[col] == val]


def projected(d):
    z = d.copy()
    for col in ['gap', 'ny17', 'day', 'total', 'next1', 'next4', 'next5', 'after', 'after5', 'session']:
        z[col + '_z'] = z.side*z[col]
    z['five'] = z.gap_z + z.after_z
    z['day_cost'] = z.target_cost.where(z.day_z.notna())
    z['day_net'] = z.day_z - z.target_cost
    z['after_net'] = z.after_z - z.target_cost
    z['day_win'] = z.day_net.gt(0).where(z.day_net.notna()).astype(float)
    z['beta_abs'] = z.beta.abs()
    z['expected'] = z.pred.abs()
    z['full'] = z.gap_z + z.day_z
    z['extra'] = z.gap_z + z.after5_z
    z['carry'] = z.holiday.astype(float)
    z['raw_gap'] = np.sign(z.shock)*z.gap
    z['raw_day'] = np.sign(z.shock)*z.day
    z['raw_total'] = np.sign(z.shock)*z.total
    z['raw_next'] = np.sign(z.shock)*z.next1
    z['raw_next5'] = np.sign(z.shock)*z.next5
    z['no_beta'] = z['beta'].isna().astype(int)
    return z


def ratio(a, b):
    return a.divide(b.where(b.abs() > 1e-9))


def response(d, key):
    # Numerators and denominators always use the same paths.
    g = d.groupby(key, sort=False, observed=True)
    out = g.agg(dates=('event','nunique'), carry=('carry','sum'), no_beta=('no_beta','sum'),
                raw_gap_n=('raw_gap','count'), raw_gap=('raw_gap','mean'), raw_day_n=('raw_day','count'),
                raw_day=('raw_day','mean'),raw_total_n=('raw_total','count'),raw_total=('raw_total','mean'),
                raw_next_n=('raw_next','count'),raw_next=('raw_next','mean'),
                raw_next5_n=('raw_next5','count'),raw_next5=('raw_next5','mean'), beta_abs=('beta_abs','mean'), expected=('expected','mean'),
                close_n=('total_z','count'), close_z=('total_z','mean'), ny17_n=('ny17_z','count'),
                ny17_z=('ny17_z','mean'), gap_n=('gap_z','count'), gap_z=('gap_z','mean'),
                day_n=('day_z','count'), day_z=('day_z','mean'), cost_z=('day_cost','mean'),
                day_net=('day_net','mean'), day_hit=('day_win','mean'),
                next_n=('next1_z','count'), next_z=('next1_z','mean'),
                next5_n=('next5_z','count'), next5_z=('next5_z','mean'),
                open_plus5_n=('after5_z','count'), open_plus5_z=('after5_z','mean'))
    for end, leg, suffix in [('full','day_z','day'), ('five','after_z','five'), ('extra','after5_z','plus5')]:
        matched = d.loc[d[end].notna()].groupby(key, observed=True, sort=False)
        out[suffix + '_paired'] = matched.size()
        out[suffix + '_total'] = matched[end].mean()
        out[suffix + '_gap'] = matched.gap_z.mean()
        out[suffix + '_post'] = matched[leg].mean()
        out[suffix + '_cost'] = matched.target_cost.mean()
        out[suffix + '_net'] = out[suffix + '_post'] - out[suffix + '_cost']
        out[suffix + '_open_fraction'] = ratio(out[suffix + '_gap'], out[suffix + '_total'])
        out[suffix + '_weak'] = (out[suffix + '_total'] < .1) | (out[suffix + '_paired'].fillna(0) < 20)
    out['direction'] = np.select([out.day_z > 0, out.day_z < 0, out.day_z == 0],
                                 ['continues', 'fades', 'flat'], default='unobserved')
    return out.reset_index()


def convergence(d):
    """A hit is a closed or signed-through residual, observed in completed sessions."""
    z = d.copy()
    z['miss'] = z.residual.abs()
    z['toward'] = np.sign(-z.residual)
    z['target_day'] = z.toward*z.day
    z['target_net'] = z.target_day-z.target_cost
    z['fixed5'] = (z.target_part >= z.miss).where(z.target_part.notna()).astype(float)
    z['gap_day'] = z.miss - z.target_day
    z['gap5'] = z.miss-z.source_part-z.target_part
    z['source_net'] = -z.toward*np.sign(z.beta)*z.source5 - z.source_cost
    z['target5_net'] = z.target_part-z.target_cost
    z['target_first'] = (z.first_cross == 1).where(z.first_cross.notna()).astype(float)
    z['source_first'] = (z.first_cross == 2).where(z.first_cross.notna()).astype(float)
    z['hit5'] = (z.first_cross > 0).where(z.first_cross.notna()).astype(float)
    z['still_open'] = z.first_cross.eq(0).where(z.first_cross.notna()).astype(float)
    return z


def summarize_gap(x, groups):
    out = x.groupby(groups, sort=False, observed=True).agg(
        n=('event', 'nunique'), expected=('expected','mean'), miss=('miss','mean'),
        day_n=('hit0','count'), hit_day=('hit0','mean'), target_day=('target_day','mean'),
        day_net=('target_net','mean'), day_remaining=('gap_day','mean'),
        resolved_n=('hit5','count'), hit5=('hit5','mean'), target_first=('target_first','mean'),
        source_first=('source_first','mean'), still_open=('still_open','mean'),
        first_target_part=('target_at_hit','mean'), first_source_part=('source_at_hit','mean'),
        fixed_target5=('fixed5','mean'), target5_n=('target_part','count'), target5=('target_part','mean'),
        target5_net=('target5_net','mean'), source5_n=('source_part','count'), source5=('source_part','mean'),
        source5_net=('source_net','mean'), remaining5=('gap5','mean'))
    return out.reset_index()


def sample_tag(f, state, sample, **kwargs):
    f['state'] = state
    f['sample'] = sample
    for k, v in kwargs.items():
        f[k] = v
    return f


def ranks(z):
    rows = []
    for pool, subset in [('direct', z.lane.eq('direct')), ('timed', z.lane.isin(['direct', 'proxy']))]:
        full = z.loc[subset & z.five.notna()]
        for state, sub in states(full):
            for sample, x in split(sub, 'end4'):
                if x.empty:
                    continue
                # One source-cluster vote per calendar date within each target.
                agg = x.groupby(['target','event'])[['gap_z','after_z','five','after_net']].mean()
                ans = agg.groupby('target').mean()
                ans['dates'] = agg.groupby('target').size()
                ans['rows'] = x.groupby('target').size()
                ans['late'] = ratio(ans.after_z, ans.five)
                ans['open_fraction'] = ratio(ans.gap_z, ans.five)
                valid = (ans.dates >= 20) & (ans.five >= .10)
                ans['rank'] = ans.late.where(valid).rank(ascending=False, method='min')
                rows.append(sample_tag(ans.sort_values('rank').reset_index(), state, sample, pool=pool))
    result = pd.concat(rows, ignore_index=True)
    history = []
    for (pool, state), x in result.groupby(['pool', 'state']):
        wide = x.pivot(index='target', columns='sample', values='rank').reindex(columns=['to18','from19']).dropna()
        rho = spearmanr(wide.to18, wide.from19).statistic if len(wide) >= 3 else np.nan
        history.append(dict(pool=pool,state=state,common=len(wide),spearman=rho,
                            same_order=bool(wide.sort_values('to18').from19.is_monotonic_increasing) if len(wide)>=2 else None))
    export(result, 'late.csv')
    export(pd.DataFrame(history), 'rank_stability.csv')


def synchronous(z):
    both = z.loc[z.sync_part.notna() & z.day.notna()].copy()
    if both.empty:
        return
    r = convergence(both)
    r['sync_hit'] = (r.target_day + r.sync_part >= r.miss).astype(float)
    r['leader_target'] = ((r.sync_hit == 1) & (r.target_day > r.sync_part)).astype(float)
    r['leader_source'] = ((r.sync_hit == 1) & (r.target_day < r.sync_part)).astype(float)
    out = []
    for group in ['under','over','broken']:
        for sample, v in split(r.loc[r[group]], 'receipt'):
            for source, x in [('ALL',v), *v.groupby('source')]:
                if not len(x):
                    continue
                dates = x.groupby('event')[['target_day','sync_part','hit0','sync_hit',
                                             'leader_target','leader_source']].mean()
                out.append(dict(group=group,sample=sample,source=source,n=len(dates),rows=len(x),
                                **dates.mean().to_dict()))
    export(pd.DataFrame(out), 'synchronous.csv')


def delayed_entry(z):
    # Compare identical receiving dates, with a separate all-usable-hour line.
    keys = ['source', 'target', 'event', 'receipt']
    raw = z.loc[z.lane.isin(['direct','proxy','par']) & z.day_z.notna(), keys + ['gap_z','day_z','day_net']]
    late = z.loc[z.lane.eq('hour') & z.day_z.notna(), keys + ['gap_z','day_z','day_net']]
    if late.empty:
        return
    x = late.merge(raw, on=keys, how='left', validate='1:1', suffixes=('_hour','_start'))
    x['first_hour_z'] = x.gap_z_hour - x.gap_z_start
    x['matched_open'] = x.day_z_start.notna()
    lines = []
    for label, v in [('same dates', x.loc[x.matched_open]), ('all hours', x.drop(columns=['day_z_start','gap_z_start','day_net_start','first_hour_z']))]:
        for target, grp in [('ALL', v), *v.groupby('target')]:
            if not len(grp):
                continue
            by_date = grp.drop(columns='matched_open').groupby('event').mean(numeric_only=True)
            lines.append(dict(sample=label, target=target, n=len(by_date), rows=len(grp),
                              first=by_date.index.min(), last=by_date.index.max(), **by_date.mean().to_dict()))
    export(pd.DataFrame(lines), 'first_hour.csv')
    paired = x.loc[x.matched_open]
    result = paired.groupby(['source','target']).agg(
        dates=('event','nunique'),first=('event','min'),last=('event','max'),
        gap=('gap_z_start','mean'),gap_hour=('gap_z_hour','mean'),
        day=('day_z_start','mean'),day_net=('day_net_start','mean'),
        first_hour=('first_hour_z','mean'),remaining=('day_z_hour','mean'),
        remaining_net=('day_net_hour','mean')).reset_index()
    result['cost'] = result.day - result.day_net
    export(result,'hour_pairs.csv',10)


def tables():
    d = load_cases()
    z = projected(d.loc[d.direction == 'east'])
    ranks(z)
    delayed_entry(z)
    synchronous(z)
    frames, gaps, pooled, dates = [], [], [], []
    for state, subs in states(z):
        for sample, x in split(subs, 'end5'):
            if x.empty:
                continue
            frames.append(sample_tag(response(x,'pid'),state,sample))
        # Explicitly conditioned attribution, including both definitions of a news day.
        sub = convergence(subs.loc[(subs.large | subs.broken) & subs.lane.isin(
            ['direct','proxy','par','local','kl'])])
        arms = {'under': sub.under, 'over': sub.over, 'broken': sub.broken, 'opposite': sub.opposite,
                'news': sub.broken & sub.news.eq(1), 'quiet': sub.broken & sub.news.eq(0),
                'unknown': sub.broken & sub.news.eq(-1), 'known': sub.broken & sub.known.eq(1),
                'unflagged': sub.broken & sub.known.eq(0)}
        for name, subset in arms.items():
            for sample, x in split(sub.loc[subset], 'end5'):
                if x.empty:
                    continue
                gaps.append(sample_tag(summarize_gap(x, 'pid'), state, sample, group=name))
                for pool, qualifying in [('direct',['direct']),('timed',['direct','proxy'])]:
                    selected = x.loc[x.lane.isin(qualifying)]
                    if not len(selected):
                        continue
                    avg = selected.groupby('event').mean(numeric_only=True).reset_index()
                    avg['pool'] = pool
                    row = summarize_gap(avg, 'pool')
                    pooled.append(sample_tag(row, state, sample, group=name))
    export(pd.concat(frames, ignore_index=True), 'responses.csv.gz')
    export(pd.concat(gaps, ignore_index=True), 'convergence.csv.gz')
    export(pd.concat(pooled, ignore_index=True), 'gap_pools.csv')
    for lane, chosen in [('direct',['direct']), ('timed',['direct','proxy'])]:
        for state, sub in states(z.loc[z.lane.isin(chosen) & z.five.notna()]):
            for sample, events in split(sub,'end4'):
                for scope in ['all','equities','FX','rates']:
                    group = events if scope == 'all' else events.loc[events.target.map(CLASSES) == scope]
                    if group.empty:
                        continue
                    avg = group.groupby('event')[['gap_z','day_z','total_z','after_z','five','after_net','day_net']].mean()
                    rec = avg.mean().to_dict()
                    rec.update(pool=lane, state=state, sample=sample, targets=scope, n=len(avg),
                               opening_share=rec['gap_z']/rec['five'] if abs(rec['five'])>1e-9 else np.nan,
                               day_share=rec['gap_z']/rec['total_z'] if abs(rec['total_z'])>1e-9 else np.nan)
                    dates.append(rec)
    export(pd.DataFrame(dates), 'absorption.csv')


if __name__ == '__main__':
    inputs()
    tables()
