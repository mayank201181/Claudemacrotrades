"""D14 farm announcements. Run python -B code/t03.py from research/d14.

03_events is the frozen manual input, with 03_evidence and 03_sources as its audit trail.
All prices are read after checking the ledger and shipment coverage.
"""
import hashlib
import json
import math

import numpy as np
import pandas as pd

from common import ROOT, CACHE, DATES, CUT, get, yahoo
from markets import price
from paths import paths

OUT = ROOT / 'tables'
HASH = '72b34871f91ced96a53a4bbe62cac040d5ab7505f4f4b655d404a17cf09451f8'
FUT = ['ZS=F', 'ZM=F', 'ZC=F']
DIRECT = {'F02', 'F09', 'F11', 'F15', 'F19', 'F24', 'F34', 'F43'}
START = pd.Timestamp('2018-01-01')


def save(x, name):
    x.to_csv(OUT / f'03_{name}.csv', index=False, float_format='%.8g', date_format='%Y-%m-%d')


def shipments():
    urls = pd.read_csv(OUT/'03_sources.csv').set_index('key')

    def fetch(k):
        r = urls.loc[k]
        content = get(r.url, k)
        assert hashlib.sha256(content).hexdigest() == r.sha256
        return CACHE/k

    data = json.loads(fetch('agr_exportsales.json').read_text())
    alt = pd.read_csv(fetch('agr_esr.csv'), parse_dates=['week_ending_date'])
    alt = alt.query("country=='china' and commodity=='soybeans'").copy()
    alt = alt.loc[alt.marketing_year == (alt.week_ending_date.dt.year +
                                        (alt.week_ending_date.dt.month >= 9).astype(int))]
    alt = alt.set_index('week_ending_date').accumulated_exports / 1000
    assert alt.index.is_unique
    rows = []
    for name in ['soybeans', 'corn', 'wheat']:
        for season, curve in data[name]['data']['china']['curves'].items():
            rows.extend(dict(product=name, season=season, **row) for row in curve)
    full = pd.DataFrame(rows)
    full['date'] = pd.to_datetime(full.date)
    # Preserve negative new-season net sales before the shipment season opens, too.
    neg = full.loc[(full.date >= START) & (full.net_kmt < 0),
                   ['product','season','date','net_kmt','exp_kmt','acc_kmt','out_kmt']]
    save(neg.sort_values(['date','product']), 'negative_weeks')
    season_yr = full.date.dt.year - (full.date.dt.month < 9).astype(int)
    x = full[(full['product']=='soybeans') & (full.season.str[:4].astype(int)==season_yr)]
    x = x.set_index('date')[['season','acc_kmt','out_kmt','net_kmt','tot_kmt']].sort_index()
    assert x.index.is_unique and x.index.max() <= CUT
    assert pd.date_range('2017-09-01', x.index.max(), freq='W-THU').isin(x.index).all()
    x['alternate_kmt'] = alt
    x['check'] = np.select([x.alternate_kmt.isna(), abs(x.acc_kmt - x.alternate_kmt) > .051],
                           ['one source','disagree'], default='agree within rounding')
    save(x.loc['2017-09':].reset_index(), 'shipped')
    return x


def state(s, dates):
    """Latest nominal prior release, never carry the old crop into September."""
    dt = pd.DatetimeIndex(dates)
    latest = dt - pd.Timedelta(days=8)
    week = latest - pd.to_timedelta((latest.weekday-3)%7, unit='D')
    x = s.reindex(week).reset_index(drop=True)
    season = dt.year - (dt.month < 9).astype(int)
    ok = x.season.str[:4].astype(float).eq(season) & x.check.ne('disagree')
    q = pd.DataFrame(dict(month=dt.month, week=week, shipped_mt=(x.acc_kmt/1000).where(ok)))
    q['shipped'] = np.select([q.shipped_mt < 10, q.shipped_mt >= 10],
                             ['below10','atleast10'], default='unknown')
    return q


def iid(k, n, p):
    """One-sided binomial count under the pooled base frequency, descriptive only."""
    if n == 0 or not np.isfinite(p):
        return np.nan
    rng = range(k, n+1) if k >= p*n else range(k+1)
    return sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in rng)


def describe(a, b):
    x,y = a.dropna(),b.dropna()
    k, n, h, m = int((x>0).sum()),len(x),int((y>0).sum()),len(y)
    p = h/m if m else np.nan
    return dict(n=n, median_pct=x.median(), higher=k, higher_share=k/n if n else np.nan,
                lower=int((x<0).sum()), base_n=m, base_median_pct=y.median(), base_higher=h,
                base_higher_share=p, base_lower=int((y<0).sum()), iid_tail=iid(k,n,p))


def recovery(x, y, begin, end, condition):
    def cnt(t):
        k = (t[begin]<0) & t[end].notna()
        if condition == 'below throughout':
            test = (t.d1 < 0) & (t.d2 < 0)
        elif condition == 'at least half':
            test = t[end] >= t[begin]*.5 - 1e-10
        elif condition == 'any bounce':
            test = t[end] > t[begin]
        else:
            test = t[end] >= 0
        return int((test & k).sum()), int(k.sum()), test & k
    k,n,f = cnt(x)
    h,m,_ = cnt(y)
    p = h/m if m else np.nan
    return dict(n=n, hits=k, share=k/n if n else np.nan, base_n=m, base_hits=h,
                base_share=p, iid_tail=iid(k,n,p), hit_ids=' '.join(x.id[f]))


def run():
    assert hashlib.sha256((OUT/'03_events.csv').read_bytes()).hexdigest() == HASH
    e = pd.read_csv(OUT/'03_events.csv', parse_dates=['date','news_date','brl_date'])
    assert e.news_date.is_monotonic_increasing and e.id.is_unique
    s = shipments()
    # The period checked here also covers all non-daily inputs used for the split.
    audits, results, buys, tables, turns = [], [], [], [], []

    def check(name, series):
        audits.append(dict(series=name, first=series.first_valid_index(), last=series.last_valid_index(),
                           **{str(t.date()): (series.at[t] if pd.notna(series.at[t]) else 'blank')
                              if t in series.index else 'absent' for t in DATES}))

    check('China soy shipped kt', s.acc_kmt)
    check('China soy shipped second source kt', s.alternate_kmt.dropna())
    h = yahoo('BRL=X', '1h').tz_convert('America/Sao_Paulo')
    br_open = h.loc[(h.index.hour==9) & (h.index.minute==0), 'open']
    br_open.index = br_open.index.tz_localize(None).normalize()
    check('USDBRL Sao Paulo 09 local', br_open)
    state_e = state(s, e.news_date)
    for sym in FUT + ['BRL=X']:
        br = sym == 'BRL=X'
        c = price(sym).loc['2017-12':CUT]
        o = br_open.reindex(c.index) if br else yahoo(sym).open.reindex(c.index)
        check(sym+' close', c)
        check(sym+' open', o)
        base = paths(c).loc[START:].reset_index(drop=True)
        i = base.d0_date
        base = base.join(state(s, i))
        base['asset'] = sym
        close_keys = ['d0','d1','d2']
        for j in [0,1]:
            k = f'o{j}'
            base[k+'_px'] = o.reindex(base[f'd{j}_date']).to_numpy()
            base[k+'_gap'] = (100*(base[k+'_px']/base.pre_px-1)).where(base[f'd{j}_px'].notna())
            for t in [j,j+1]:
                base[k+'_c'+str(t)] = 100*(base[f'd{t}_px']/base[k+'_px']-1)
        # Preserve a separate audit of all turn-straddling controls and event windows.
        for key in close_keys:
            for r in base[base[key+'_turn'].notna()].to_dict('records'):
                turns.append(dict(asset=sym, d0=r['d0_date'], entry='prior', exit=key, start=r['pre'],
                                  dec=r[key+'_turn'], end=r[key+'_date'],
                                  to_dec=r[key+'_dec'], from_dec=r[key+'_jan']))
        for j in [0,1]:
            start = base[f'd{j}_date']
            end = base[f'd{j+1}_date']
            t = base.loc[(start.dt.year != end.dt.year) & end.notna()]
            for r in t.to_dict('records'):
                turns.append(dict(asset=sym, d0=r['d0_date'], entry=f'o{j}', exit=f'd{j+1}',
                                  start=r[f'd{j}_date'], dec=r[f'd{j}_date'], end=r[f'd{j+1}_date'],
                                  to_dec=r[f'o{j}_c{j}'], from_dec=100*(r[f'd{j+1}_px']/r[f'd{j}_px']-1)))
        # Open gap across a year turn, with prior-year close as the split point.
        for j in [0,1]:
            t = base.loc[(base.pre.dt.year != base[f'd{j}_date'].dt.year) & base[f'd{j}_date'].notna()]
            for r in t.to_dict('records'):
                p = c.loc[r[f'd{j}_turn']]
                turns.append(dict(asset=sym, d0=r['d0_date'], entry='prior', exit=f'o{j}', start=r['pre'],
                                  dec=r[f'd{j}_turn'], end=r[f'd{j}_date'], to_dec=r[f'd{j}_dec'],
                                  from_dec=100*(r[f'o{j}_px']/p-1) if pd.notna(r[f'd{j}']) else np.nan))

        match = i.searchsorted(e.brl_date if br else e.date)
        assert (match < len(i)).all()
        x = base.iloc[match].reset_index(drop=True)
        x[state_e.columns] = state_e
        x = pd.concat([e[['id','group','news_date']],x],axis=1)
        # Daily open may pre-date daytime news. First new session O0 only after closure or weekend.
        roll = ((x.d0_date > e.news_date) | e.clock_ET.eq('late'))
        if br:
            # If timing is unknown, use the next 09:00 print. A timed early post
            # before 09 Sao Paulo allows the same-day local open.
            early = e.clock_ET.str.match('0[0-6]:')
            roll |= early
        x['first_open'] = np.where(roll,'O0','O1')
        for label, a, b in [('first_px','o0_px','o1_px'),('first_day','d0_date','d1_date'),
                            ('first_gap','o0_gap','o1_gap'),('first_to_same','o0_c0','o1_c1'),
                            ('first_to_next','o0_c1','o1_c2'),('same','d0','d1'),('next','d1','d2')]:
            x[label] = x[a].where(roll,x[b])
        x['clock_uncertain'] = e.clock_ET.eq('.') & (e.news_date.dt.weekday < 5)
        x['id'] = e.id
        tables.append(x)
        subsets = list(x.groupby('group',sort=False))
        subsets += [('direct', x[x.id.isin(DIRECT)]),
                    ('warning', x[x.group.eq('casualty') & ~x.id.isin(DIRECT)])]
        for g,q in subsets:
            groups = [('all','all',q,base)]
            for name in ['month','shipped','first_open']:
                for val, part in q.groupby(name):
                    controls = base if name=='first_open' else base[base[name]==val]
                    groups.append((name,val,part,controls))
            if not br:
                monday = q[q.first_open.eq('O0') & q.d0_date.dt.weekday.eq(0)]
                if len(monday):
                    groups.append(('reopen_Mon','O0',monday,base[base.d0_date.dt.weekday.eq(0)]))
            for name,val,part,pool in groups:
                tag = dict(asset=sym, group=g, split=name, value=val, ids=' '.join(part.id))
                if name in ('first_open','reopen_Mon'):
                    j = int(val[-1])
                    pairs = [('first_gap',f'o{j}_gap'),('first_to_same',f'o{j}_c{j}'),
                             ('first_to_next',f'o{j}_c{j+1}')]
                else:
                    pairs = [(k,k) for k in close_keys+['o0_gap','o0_c0','o0_c1','o1_c1','o1_c2']]
                for key,control in pairs:
                    stats = describe(part[key],pool[control])
                    results.append(dict(**tag,window=key,base_window=control,**stats))
                if sym!='ZS=F':
                    continue
                if name in ('first_open','reopen_Mon'):
                    tests = [(f'o{j}_gap',f'd{j}','full'),(f'o{j}_gap',f'd{j+1}','full')]
                else:
                    tests = [('d0',t,a) for t in ['d1','d2'] for a in ['full','at least half','any bounce']]
                    tests += [('d0','d2','below throughout'),('o0_gap','d0','full'),('o0_gap','d1','full')]
                for b,t,cond in tests:
                    buys.append(dict(**tag,negative=b,by=t,test=cond,**recovery(part,pool,b,t,cond)))
    events = pd.concat(tables,ignore_index=True)
    # Paths in the C12 panel must use the same D0 mappings and information cut.
    if (OUT/'03_state_paths.csv').exists():
        compare = pd.read_csv(OUT/'03_state_paths.csv')
        for sym in FUT + ['BRL=X']:
            ours = events[events.asset.eq(sym)]
            theirs = compare[compare.asset.eq(sym)]
            assert ours.d0_date.dt.strftime('%Y-%m-%d').tolist() == theirs.d0_date.tolist()
            for col in ['d0','d1','d2']:
                assert np.allclose(ours[col],theirs[col],equal_nan=True)
    save(events,'windows')
    save(pd.DataFrame(audits),'audit')
    save(pd.DataFrame(turns),'turns')
    save(pd.DataFrame(results),'returns')
    save(pd.DataFrame(buys),'buyback')


if __name__=='__main__':
    run()
