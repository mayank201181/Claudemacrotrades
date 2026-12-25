"""D11b confirmation. See plan.md for the frozen decision and inference conventions."""
from io import BytesIO
import json
from math import ceil
import numpy as np
import pandas as pd
from lxml import html

from markets import zn, d11_nearby, other_changes, yahoo
from positions import cohort, threshold, START, CLOCK, reports
from sources import ROOT, CACHE, CODES, D11, git_file, verify

H = (1,3,5,10,15,20)
FEATURES = ['prior5','prior20','prior60','ma_dist']


def stats(x):
    x = np.array(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    return dict(n=n, hits=int((x < 0).sum()), rate=float((x < 0).mean()) if n else None,
                median=float(np.median(x)) if n else None)


def mark(x, lag=1):
    """lag=0 demands an exact publication settlement, lag=1 is strictly later."""
    z = zn()
    v = x.reset_index(drop=True).copy()
    pos = z.index.searchsorted(v.release, side='right') if lag else z.index.get_indexer(v.release)
    pos = np.where((pos >= 0) & (pos < len(z)), pos, -1)
    def take(column, idx):
        return pd.Series(column.array.take(idx, allow_fill=True), index=v.index)
    days = z.index.to_series()
    v['i'] = pos
    v['entry'] = take(days, pos)
    pre = z.index.searchsorted(v.release,side='left')-1
    v['prior_date'] = take(days, pre)
    for f in FEATURES:
        v[f] = take(z[f],pre)
    for h in H:
        end = np.where((pos >= 0) & (pos+h < len(z)),pos+h,-1)
        v['p'+str(h)] = take(z.px,end)-take(z.px,pos)
        if h == 10:
            v['exit'] = take(days,end)
            v['bp'] = (100*(take(z['yield'],end)-take(z['yield'],pos))).round(4)
            v['entry_mark'] = take(z.mark,pos)
            v['exit_mark'] = take(z.mark,end)
            v['entry_contract'] = take(z.contract,pos)
            v['exit_contract'] = take(z.contract,end)
            v['switches'] = take(z.switch.astype(float).cumsum(),end)-take(z.switch.astype(float).cumsum(),pos)
    return v


def original():
    """Rebuild the D11 nearby benchmark; keep two holes, just as in t02.follow()."""
    x = cohort()
    old = pd.read_csv(BytesIO(git_file(D11, 't02_positions.csv')), parse_dates=['holdings'],
                      index_col='holdings').loc[x.index]
    for units, name in [('share','scaled'),('contracts','contracts')]:
        trial = cohort(units=units)
        for field in ('first','record'):
            np.testing.assert_array_equal(trial[field], old[name+'_'+field].to_numpy())
    p = d11_nearby()
    move = (p.shift(-10)-p).where(p.rolling(11).count().shift(-10).eq(11))
    raw = move.reindex(x.release).to_numpy()
    assert (stats(raw)['hits'],stats(raw)['n']) == (416,817)
    assert (stats(raw[x['first']])['hits'],int(x['first'].sum())) == (7,8)
    return dict(events=stats(raw[x['first']]), base=stats(raw))


def summary(v):
    x = v[v['first']]
    return dict(events=stats(x.p10), base=stats(v.p10), yield_up=stats(-x.bp),
                base_yield_up=stats(-v.bp), pending=int(x.p10.isna().sum()))


def peer_moves(v):
    """Keep ZN as the frozen outcome; also test the future whose report triggered."""
    x = v.copy()
    x['own'] = np.nan
    for sym, group in x.groupby('symbol'):
        d = other_changes(sym,zn().index)
        move = d.rolling(10).sum().shift(-10)
        x.loc[group.index,'own'] = move.reindex(group.entry).to_numpy()
    return x


def pool(events, original_events):
    """Connected components of overlapping ten-session windows, with deterministic ties."""
    x = events.copy()
    x['priority'] = x.symbol.map({k:i for i,k in enumerate(CODES)})
    x = x.sort_values(['i','release','priority','held']).reset_index(drop=True)
    valid = x.p10.notna()
    x['cluster'] = x.i.diff().gt(10).cumsum()+1
    x.loc[~valid,'cluster'] = pd.NA
    x['leader'] = valid & ~x.cluster.duplicated()
    near = (np.abs(x.i.to_numpy()[:,None]-original_events.i.to_numpy()) <= 10).any(axis=1)
    x['overlap_d11'] = pd.Series(near).groupby(x.cluster).transform('max').eq(True)
    return x.drop(columns='priority')


def fresh(main):
    groups, findings = [], {}
    for sym in CODES:
        trial = cohort(sym,early=True)
        if sym != 'ZN':
            trial = pd.concat([trial,cohort(sym)])
        if trial.empty:
            raise ValueError('Empty cohort '+sym)
        v = peer_moves(mark(trial))
        x = v[v['first']].copy()
        x['sample'] = 'early' if sym == 'ZN' else 'peer'
        findings[sym] = dict(**summary(v), own=stats(x.own), own_base=stats(v.own),
                             reports=len(v), early_starts=int((~x.public).sum()),
                             start=v.release.min(), end=v.release.max())
        groups.append(x)
    all_fresh = pool(pd.concat(groups,ignore_index=True),main)
    for name, mask in [('all_starts',all_fresh.p10.notna()), ('pooled',all_fresh.leader),
                       ('unshared',all_fresh.leader & ~all_fresh.overlap_d11),
                       ('public_unshared',all_fresh.leader & ~all_fresh.overlap_d11 & all_fresh.public)]:
        x = all_fresh[mask]
        findings[name] = dict(events=stats(x.p10),own=stats(x.own),yield_up=stats(-x.bp))
    return all_fresh, findings


def controls(trial):
    """Match pre-release states, never the intervening return or subsequent outcomes."""
    events = trial[trial['first'] & trial.p10.notna()]
    overlap = (np.abs(trial.i.to_numpy()[:,None]-events.i.to_numpy()) <= 10).any(axis=1)
    eligible = trial[~trial.record & ~overlap & trial.p10.notna()].dropna(subset=FEATURES)
    scale = eligible[FEATURES].std()
    rows, trends, annual = [], [], []
    for _, ev in events.iterrows():
        assert ev.prior_date < ev.release and ev[FEATURES].notna().all()
        same = eligible[np.sign(eligible.ma_dist) == np.sign(ev.ma_dist)]
        distance = ((same[FEATURES]-ev[FEATURES].astype(float))/scale).pow(2).sum(axis=1)**.5
        match = same.loc[distance.sort_values(kind='stable').index[:5]]
        year = eligible[eligible.release.dt.year.eq(ev.release.year)]
        assert len(match) == 5 and len(year)
        rows.append(dict(held=ev.held, release=ev.release, actual=ev.p10,
                         match=stats(match.p10), year=stats(year.p10),
                         dates=' '.join(match.release.dt.strftime('%Y-%m-%d')),
                         max_dist=distance.loc[match.index].max(),
                         outmatch=ev.p10-match.p10.median(), outyear=ev.p10-year.p10.median()))
        trends.extend(match.p10)
        annual.append(year)
    t = pd.DataFrame(rows)
    y = pd.concat(annual).drop_duplicates('held')
    return dict(rows=rows, trend=stats(trends), year_unique=stats(y.p10),
                yr_rate=np.mean([r['year']['rate'] for r in rows]),
                trend_diff=stats(t.outmatch), year_diff=stats(t.outyear),
                unique_matches=len(set(' '.join(t.dates).split())))


def shifted(arms, start, reference=0):
    """Rotate a whole event calendar by a common session offset. No fabricated end/start P&L.

    All arms see the SAME displacement. Reject a displacement for the entire
    family if an endpoint is censored. Repeat complete random permutations
    to meet the draw count without claiming more independent phases.
    """
    series = zn().px
    left = int(series.index.searchsorted(start,side='right'))
    length = len(series)-left
    choices = np.arange(length)
    valid = np.ones(length,dtype=bool)
    outcomes = []
    real = {}
    for label, days, h in arms:
        assert len(days) > 0 and days.min() >= left
        joint = (series.shift(-h)-series).to_numpy()[left:]
        matrix = joint[(choices[:,None]+days-left)%length]
        real[label] = stats(matrix[0])
        assert real[label]['n'] == len(days)
        valid &= np.isfinite(matrix).all(axis=1)
        outcomes.append(matrix)
    assert valid[0]
    population = np.flatnonzero(valid)
    rng = np.random.default_rng(20261225)
    offsets = np.concatenate([rng.permutation(population) for _ in range(ceil(10000/len(population)))])
    assert len(offsets) >= 10000
    observed = real[arms[reference][0]]
    at_least = []
    for a in outcomes:
        x = a[offsets]
        down = (x<0).sum(axis=1)*observed['n'] >= observed['hits']*x.shape[1]
        strong = np.median(x,axis=1) <= observed['median']
        at_least.append((down,strong,down & strong))
    hit, med, both = np.array(at_least).transpose(1,0,2)
    return dict(observed=observed, arms=real, draws=len(offsets), distinct=len(population),
                total=length, hit=hit[reference].mean(), median=med[reference].mean(),
                joint=both[reference].mean(), any_hit=hit.any(axis=0).mean(),
                any_median=med.any(axis=0).mean(), any_joint=both.any(axis=0).mean(),
                count=int(both[reference].sum()), any_count=int(both.any(axis=0).sum()))


def chance(main, extra):
    arms = []
    for units in ['share','contracts']:
        trial = main if units == 'share' else mark(cohort(units=units))
        for h in [10,5,20]:
            subsample = trial[trial['first'] & trial['p'+str(h)].notna()]
            arms.append((units+str(h),subsample.i.to_numpy(),h))
    out = {'frozen':shifted(arms[:1],START), 'family':shifted(arms,START)}
    for kind, ok in [('pooled',extra.leader), ('unshared',extra.leader & ~extra.overlap_d11),
                     ('public_unshared',extra.leader & ~extra.overlap_d11 & extra.public)]:
        rows = extra[ok]
        if len(rows):
            first = '2009-06-01' if kind != 'public_unshared' else START
            out[kind] = shifted([(kind,rows.i.to_numpy(),10)],first)
    return out


def fragility(main):
    rows = []
    for years in (2,3,4,5):
        for gap in (8,12,26):
            grid = mark(cohort(years=years,gap=gap))
            x = grid[grid['first']]
            rows.append(dict(label=f'{years}y / {gap}w', **{str(h):stats(x['p'+str(h)]) for h in H}))
    x = main[main['first']]
    for idx, r in x.iterrows():
        rest = x.drop(idx)
        rows.append(dict(label=f'Omit {r.release:%Y-%m-%d}', **{str(h):stats(rest['p'+str(h)]) for h in H}))
    return rows


def excursion(row):
    z = zn()
    if pd.isna(row.p10):
        return {}
    w = z.iloc[row.i+1:row.i+11]
    a = z.iloc[row.i]
    assert len(w) == 10 and w.index[-1] == row.exit
    path_method = 'adjusted'
    path_move = row.p10
    price = a.px
    # If liquid-delivery ranges are unavailable, hold the *same* dated
    # nearby throughout the entire path and disclose its endpoint separately.
    # Both complete windows are safely ahead of expiry. No substituted P&L
    # enters any signal, matched comparison, chance calculation or grade.
    if w[['high','low']].isna().any().any():
        deliveries = {'2023-02-27': '2023H', '2023-11-14': '2023Z'}
        delivery = deliveries[row.entry.strftime('%Y-%m-%d')]
        raw = yahoo('ZN').reindex(z.index[row.i-20:row.i+11])
        assert raw[['close','high','low']].notna().all().all()
        assert raw.index[-1] < pd.Timestamp('2023-03-17' if delivery=='2023H' else '2023-12-15')
        price = raw.close.iloc[20]
        w = raw.iloc[21:].assign(px=raw.close.iloc[21:])
        path_method = 'single_'+delivery
        path_move = w.px.iloc[-1] - price
    up, down = w.high-price, price-w.low
    def touch(s):
        return s[s>=a.atr].index.min()
    u, d = touch(up), touch(down)
    hi, lo = max(0.,up.max()),max(0.,down.max())
    first = 'neither' if pd.isna(u) and pd.isna(d) else (
        'same bar' if u == d else ('up' if pd.isna(d) or u < d else 'down'))
    full = bool(np.isfinite(a.atr) and up.notna().all() and down.notna().all())
    return dict(atr=a.atr, path_method=path_method, path_move=path_move,
                native_tr_bars=int(z.tr_source.iloc[row.i-19:row.i+1].eq('Yahoo_native').sum()),
                mae=hi, mfe=lo, mae_atr=hi/a.atr, mfe_atr=lo/a.atr,
                mae_day=up.idxmax() if hi else pd.NaT, mfe_day=down.idxmax() if lo else pd.NaT,
                first_touch=first if full else 'incomplete', up_date=u, down_date=d, complete=full,
                atr_bars=int(z.tr.iloc[row.i-19:row.i+1].count()), path_bars=int(up.count()),
                settle_mae=max(0.,(w.px-price).max()), settle_mfe=max(0.,(price-w.px).max()))


def schedule():
    """D11 FF calendar in New York time plus actual quarterly Treasury statements."""
    ff = pd.read_csv(CACHE/'ff.csv', names=['time','ccy','impact','series','value','forecast','last'],
                     low_memory=False)
    tags = {'Non-Farm Employment Change':'Payrolls', 'CPI m/m':'CPI', 'FOMC Statement':'FOMC'}
    ff = ff[ff.ccy.eq('USD') & ff.series.isin(tags)].copy()
    ff['date'] = pd.to_datetime(ff.time, utc=True).dt.tz_convert(CLOCK).dt.tz_localize(None).dt.normalize()
    releases = [(r.date,tags[r.series],r.value,r.forecast,'ff.csv') for r in ff.itertuples()]
    bls = pd.read_csv(CACHE/'bls_calendar.csv',parse_dates=['date'])
    for event, title in [('cpi','CPI'),('empsit','Payrolls')]:
        dates = set(bls.loc[bls.event.eq(event),'date'])
        ff_days = {d for d,n,*_ in releases if n==title and min(dates)<=d<=max(dates)}
        assert ff_days <= dates
        for day in sorted(dates-ff_days):
            releases.append((day,title,None,None,'bls_calendar.csv'))
    for p in sorted(CACHE.glob('qra_*.html')):
        stamp = html.fromstring(p.read_bytes()).xpath('//time/@datetime')[0]
        releases.append((pd.Timestamp(stamp[:10]),'Refunding',None,None,p.name))
    return sorted(releases,key=lambda r:r[0])


def explain(row, news):
    if pd.isna(row.p10):
        return {}
    z = zn()
    hits, drivers, before, stamps = [],[],[],[]
    sessions = {}
    for day, name, value, forecast, source in news:
        if not row.release <= day <= row.exit:
            continue
        if day == pd.Timestamp('2020-03-15'):
            name = 'emergency FOMC (15 Mar, Sunday)'
            day = pd.Timestamp('2020-03-16')
        if day <= row.entry:
            before.append(f'{day:%Y-%m-%d} {name}')
            continue
        assert day in z.index
        if pd.notna(value) and pd.notna(forecast):
            name += f' ({value} vs {forecast})'
        sessions.setdefault(day, []).append(name)
        stamps.append(source)
    for day, names in sessions.items():
        change = z.delta.at[day]
        event = ' + '.join(names)
        hits.append(f'{day:%Y-%m-%d} {event} {change:+.6f}')
        if row.p10 and change/row.p10 > .5:
            drivers.append(f'{day:%Y-%m-%d} {event} {change/row.p10:.1%}')
    return dict(news=' | '.join(hits), majority=' | '.join(drivers),
                already_priced=' | '.join(before), news_sources=' | '.join(stamps))


def grade(tests):
    old = tests['next']['events']
    fresh_stats = tests['fresh']['unshared']['events']
    if not fresh_stats['n']:
        return 'C'
    if fresh_stats['rate'] < .5 and fresh_stats['median'] > 0:
        return 'D'
    holds = old['rate'] > max(.5, tests['next']['base']['rate']) and old['median'] < 0
    confirms = fresh_stats['rate'] > .5 and fresh_stats['median'] < 0
    if not holds or not confirms:
        return 'C'
    trend = tests['controls']
    beats = old['rate'] > trend['trend']['rate'] and trend['trend_diff']['median'] < 0
    good = tests['chance']['family']['any_joint'] < .05 and tests['chance']['unshared']['joint'] < .05
    return 'A' if beats and good else 'B'


def serial(obj):
    if isinstance(obj,pd.Timestamp):
        return obj.strftime('%Y-%m-%d')
    if isinstance(obj,np.generic):
        return obj.item()
    raise TypeError(repr(obj))


def run():
    verify()
    results = {'scan':original()}
    trial = cohort()
    pub = mark(trial,0)
    main = mark(trial)
    results['pub'] = summary(pub)
    results['next'] = summary(main)
    primary = main[main['first']].copy()
    primary['sample'] = 'scan'
    primary['own'] = primary.p10
    extra, results['fresh'] = fresh(primary)
    results['controls'] = controls(main)
    # Extend the same comparison to every ledger row. These rows do not
    # change the preregistered D11 grade gate or its comparison set.
    comparisons = [pd.DataFrame(results['controls']['rows']).assign(symbol='ZN')]
    for symbol in CODES:
        universe = cohort(symbol, early=True)
        if symbol != 'ZN':
            universe = pd.concat([universe, cohort(symbol)])
        rows = controls(mark(universe))['rows']
        comparisons.append(pd.DataFrame(rows).assign(symbol=symbol))
    results['chance'] = chance(main,extra)
    results['fragility'] = fragility(main)
    ledger = pd.concat([primary,extra],ignore_index=True)
    p = mark(ledger,0)
    ledger['pub_move'] = p.p10
    ledger['pub_bp'] = p.bp
    ledger['pub_exit'] = p.exit
    paths = pd.DataFrame([excursion(r) for r in ledger.itertuples()])
    news = schedule()
    why = pd.DataFrame([explain(r,news) for r in ledger.itertuples()])
    results['threshold'] = threshold()
    results['grade'] = grade(results)
    ledger = pd.concat([ledger,paths,why],axis=1)
    assert ledger.complete.all()
    ledger['hit'] = ledger.p10 < 0
    ledger['independent'] = ledger.leader.eq(True) & ~ledger.overlap_d11.eq(True)
    ledger['own_hit'] = ledger.own.lt(0).astype('boolean').where(ledger.own.notna())
    ledger['own_source'] = 'Yahoo, same delivery'
    ledger.loc[ledger.symbol.eq('ZN'),'own_source'] = 'ZN adjusted'
    ledger.loc[ledger.symbol.isin(['ZF','ZT']) & ledger.entry.dt.year.lt(2019),'own_source'] = 'SRF'
    ledger.loc[ledger.symbol.eq('ZB') & ledger.entry.dt.month.isin([3,6,9,12]),'own_source'] = 'Yuan active'
    ledger.loc[ledger.symbol.eq('UB') & ledger.entry.dt.month.eq(6),'own_source'] = 'Stooq UL'
    ledger.loc[ledger.own.isna(),'own_source'] = 'unverified roll, excluded'
    ledger['cluster'] = ledger.cluster.astype('Int64')
    comparison = pd.concat(comparisons, ignore_index=True)
    for group, prefix in [('match','matched'),('year','year')]:
        for field in ['hits','n','median']:
            comparison[prefix+'_'+field] = comparison[group].map(lambda x: x[field])
    ledger = ledger.merge(comparison.drop(columns=['release','actual','match','year']),
                          on=['symbol','held'],how='left',validate='one_to_one')
    assert ledger.matched_n.eq(5).all() and ledger.year_n.gt(0).all()
    # The first full lookback is on the holdings clock, not the publication clock.
    reports_start = {k: reports(k).index[reports(k).eligible][0] for k in CODES}
    ledger['left_edge'] = [
        r.held.to_period('W-SUN').ordinal -
        (reports_start[r.symbol].to_period('W-SUN').ordinal) < 12
        for r in ledger.itertuples()
    ]
    leading = ['sample','symbol','code','held','release','public','left_edge','entry','exit',
               'p10','hit','bp','own','own_hit','cluster','leader','overlap_d11','independent']
    ledger = ledger[leading + [c for c in ledger.columns if c not in leading]]
    ledger.drop(columns=['i','record','first','eligible','blocked']).to_csv(
        ROOT/'events.csv',index=False,date_format='%Y-%m-%d',float_format='%.12g',lineterminator='\n')
    (CACHE/'tests.json').write_text(json.dumps(results,default=serial,indent=2,allow_nan=False)+'\n')
    print('D11b grade', results['grade'])
    return results,ledger


if __name__ == '__main__':
    run()
