"""D13b Item 1. Run python -B inputs.py then python -B oil.py.
D13 T01 price construction and half-gap convention, extended to dated checks.
"""
from decimal import Decimal, ROUND_CEILING
from functools import lru_cache
import io
import json
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from chart import chart
from inputs import OIL, C33, OLD, UKMTO, get, source, table, yahoo, receipt_keys

NY = 'America/New_York'
ONE = pd.Timedelta(days=1)
MON = pd.date_range('2005-01-03','2026-12-21',freq='W-MON',name='session')
ROLL = pd.read_csv(io.BytesIO(source('c33/roll_days.csv', C33)),parse_dates=['date','prior'])
EVENTS = table('data/oil_events.csv')
EVENTS.index = pd.to_datetime(EVENTS.pop('monday'))
SCAN = table('detail/t01_oil.csv')
SCAN.monday = pd.to_datetime(SCAN.monday)
QUOTES = table('detail/t01_quote_marks.csv')
QUOTES.monday = pd.to_datetime(QUOTES.monday)
LEG = {'Brent':'BZ=F', 'WTI':'CL=F','HO':'HO=F'}
CLOCKS = {'mon':0,'tue':1,'wed':2,'fri':4}
TICKER = 'FGHJKMNQUVXZ'
EPS = 1e-9


def save(q, name, index=True):
    q.to_csv(OIL / (name + '.csv'),index=index,float_format='%.8g', date_format='%Y-%m-%d')


def ordered(q):
    assert q.index.is_unique and q.index.is_monotonic_increasing
    return q


@lru_cache(None)
def old_prices():
    x = pd.read_csv(io.BytesIO(get(OLD,'old.csv')),parse_dates=['Date'],
                    date_format='%m/%d/%Y').set_index('Date').sort_index()
    return ordered(x[['Open','High','Low','Price']].set_axis(['open','high','low','close'],axis=1))


@lru_cache(None)
def series(asset):
    ticker = LEG.get(asset,asset)
    digits = 4 if ticker.startswith('HO') else 2
    x = yahoo(ticker).round(digits).copy()
    if asset == 'Brent':
        x = pd.concat([old_prices().loc[:'2011'], x.loc['2012':]],verify_integrity=True)
    x['adr'] = (x.high-x.low).where(x.high.ge(x.low)).rolling(20).mean()
    x['week'] = (100*(x.close/x.close.shift(5)-1)).where(x.close.rolling(6).count()==6)
    x['week_start'] = x.index.to_series().shift(5)
    h = yahoo(ticker,'1h').tz_convert(NY).round(digits)
    if asset == 'HO':
        # Conservative blackout, plus any month change. No estimated roll credit.
        rr = x.groupby(x.index.to_period('M')).tail(5).index
    else:
        rr = pd.DatetimeIndex(ROLL.loc[ROLL.market.eq(asset.upper()),'date'])
    return ordered(x),ordered(h),rr


def timestamp(date, hour):
    return (date + pd.Timedelta(hours=hour)).tz_localize(NY)


def annotate(y, name, field):
    a = y.loc[y.index.isin(EVENTS.index),field]
    s = SCAN.loc[SCAN.asset.eq(name)].set_index('monday')[field].reindex(a.index)
    np.testing.assert_allclose(a,s,rtol=1e-6,atol=1e-7,equal_nan=True)


def gaps(q):
    q['gap_pct'] = (100*(q.open/q.prior-1)).where(q.valid)
    for k in CLOCKS:
        q['kept_'+k] = ((q[k]-q.prior)/(q.open-q.prior).replace(0,np.nan)).where(q.gap_pct.notna())
    return q


def weekends(asset, clock='daily'):
    x,h,rr = series(asset)
    m = MON if asset in LEG else MON[MON.year>=2025]
    f = m-3*ONE
    q = pd.DataFrame(index=m)
    q['asset'],q['clock'],q['pre'] = asset,clock,f
    q['report'] = m.isin(EVENTS.index)
    q['prior'] = x.close.reindex(f).values
    q['adr'] = x.adr.reindex(f).values
    q['week'] = x.week.reindex(f).values
    q['week_start'] = x.week_start.reindex(f).values
    turn = q.week_start.dt.year.ne(f.year) & q.week_start.notna()
    dec = x.close.groupby(x.index.year).tail(1)
    dec.index = dec.index.year
    q['week_dec_date'] = pd.Series(x.index,index=x.index).groupby(x.index.year).max().reindex(
        q.week_start.dt.year).set_axis(m).where(turn)
    dec_px = dec.reindex(q.week_start.dt.year).set_axis(m).where(turn)
    q['week_to_dec_pct'] = 100*(dec_px/x.close.reindex(q.week_start).set_axis(m)-1)
    q['week_from_dec_pct'] = 100*(q.prior/dec_px-1)
    q['week_switch'] = rr.searchsorted(f,'right')!=rr.searchsorted(q.week_start,'right')
    q['ovx'] = yahoo('^OVX').close.reindex(f-ONE,method='ffill',tolerance=4*ONE).values
    q['daily_open'] = x.open.reindex(m)
    t = timestamp(m-ONE,18)
    q['hour_open'] = h.open.reindex(t).values
    q['hour_volume'] = h.volume.reindex(t).values
    q['hour_start_utc'] = t.tz_convert('UTC').strftime('%Y-%m-%dT%H:%MZ')
    # A front-end series can carry a different delivery at another frequency.
    # Conservative compatibility check, not a claim of delivery identity.
    q['hour_check'] = q.hour_volume.gt(0) & q.hour_open.between(x.low.reindex(m)-EPS,x.high.reindex(m)+EPS)
    for day in (f,m,m+ONE):
        bar = h.reindex(timestamp(day,14)).set_axis(m)
        close = x.close.reindex(day).set_axis(m)
        q['hour_check'] &= close.between(bar.low-EPS,bar.high+EPS)
    q['measure'] = 'daily'
    q['open'] = q.daily_open
    if clock != 'daily':
        use_hour = q.hour_open.gt(0)
        if clock == 'checked':
            use_hour &= q.hour_check
        if asset not in LEG:
            # Require an actual traded bar for named delivery analysis.
            use_hour &= q.hour_volume.gt(0)
        q.loc[use_hour,'measure'] = 'hour'
        q['open'] = q.hour_open.where(use_hour)
        if clock == 'best':
            q['open'] = q.open.fillna(q.daily_open)
    if asset == 'Brent' and clock=='best':
        key = pd.Timestamp('2019-09-16')
        eia = get('https://www.eia.gov/todayinenergy/detail.php?id=42675','eia42675.html')
        assert b'71.57' in eia
        q.loc[key,['measure','open']] = ['EIA ICE',71.57]
        # A coherent instrument for the exceptional observation, including ADR.
        alt = old_prices()
        pre = key - 3*ONE
        q.loc[key,'prior'] = alt.at[pre,'close']
        q.loc[key,'adr'] = (alt.high-alt.low).loc[:pre].tail(20).mean()
    q['valid'] = (f.year==m.year) & q.prior.gt(0) & q.open.gt(0)
    if asset not in LEG:
        q['valid'] &= x.volume.reindex(f).values>0
    if asset == 'HO':
        q['valid'] &= (~f.isin(rr)) & (f.month==m.month)
    q['switch_mon'] = m.isin(rr)
    q['switch_tue'] = (m+ONE).isin(rr)
    q['valid'] &= ~q.switch_mon
    known = q.valid.copy()
    for i, dates in enumerate([m+j*ONE for j in range(5)]):
        px = x.close.reindex(dates).set_axis(m)
        if asset=='Brent' and clock=='best':
            px.loc[key] = alt.at[key+i*ONE,'close']
        known &= px.gt(0) & (~dates.isin(rr)) & (dates.year==f.year)
        if asset == 'HO':
            known &= dates.month==f.month
        if asset not in LEG:
            known &= x.volume.reindex(dates).values>0
        if i in CLOCKS.values():
            k = next(k for k,v in CLOCKS.items() if v==i)
            q[k] = px.where(known)
    q = gaps(q)
    if asset in ('Brent','WTI') and clock=='daily':
        # Compare against the existing D13 event table, not just aggregate rates.
        test = q.rename(columns={'gap_pct':'gap'})
        annotate(test,asset,'gap')
        for k in ('mon','tue'):
            test[k] = (100*(q[k]/q.prior-1)).where(q[k].notna())
            # D13 can retain a close return with no opening price.
            compare = test[test.gap.notna()]
            annotate(compare,asset,k)
    return q


def keep_first(z, label='report'):
    # Consecutive qualifying weekends form one episode in 2026.
    z = z.sort_index().copy()
    dates = z.index[z[label] & (z.index.year==2026)]
    z['linked'] = z.index.isin(dates.intersection(dates+7*ONE))
    return z


def eligible(q, cut=1, end='tue', frac=.5, direction=1):
    valid = q.gap_pct.mul(direction).ge(cut-EPS) & q['kept_'+end].notna()
    z = keep_first(q[valid])
    z['hit'] = z['kept_'+end].ge(frac-EPS)
    return z


def counts(z):
    use = z[~z.linked]
    events,other = use[use.report],use[~use.report]
    return dict(hits=int(events.hit.sum()), n=len(events), controls_hit=int(other.hit.sum()),
                controls_n=len(other), all_hit=int(use.hit.sum()), all_n=len(use),
                linked=int(z.linked.sum()))


def score(r):
    if r['n']<2 or not r['controls_n']:
        return None
    return int(np.sign(r['hits']/r['n']-r['controls_hit']/r['controls_n']))


def term_extremes(path, anchor, side, adr, low, high, prefix):
    if not (np.isfinite([anchor,low,high]).all() and high>=low):
        return
    moves = [side*(low-anchor),side*(high-anchor),0.]
    for k,v in [('mae',min(moves)),('mfe',max(moves))]:
        path[prefix+k] = v
        path[prefix+k+'_adr'] = v/adr if adr>0 else np.nan


def excursions(row, day, terminal, side, start_hour=None):
    path = {}
    x,h,_ = series(row.asset)
    if row.measure=='EIA ICE':
        x = old_prices()
    seg = x.loc[day:terminal]
    if not pd.notna(row.open) or not row.valid or not row.adr>0 or seg.empty:
        return path
    if seg[['high','low']].notna().all().all() and (seg.high>=seg.low).all():
        lo,hi = min(row.open,seg.low.min()),max(row.open,seg.high.max())
        term_extremes(path,row.open,side,row.adr,lo,hi,'')
        term_extremes(path,row.prior,side,row.adr,lo,hi,'prior_')
    if row.measure=='hour':
        start = start_hour if start_hour is not None else timestamp(day-ONE,18)
        stop = timestamp(terminal,14)
        obs = h.loc[start:stop-pd.Timedelta(hours=1)]
        obs = obs[obs.high.notna() & obs.low.notna()]
        if not obs.empty and obs.index[0]==start and obs.index[-1]>=stop-pd.Timedelta(hours=1):
            px = x.loc[terminal,'close']
            lo,hi = min(px,obs.low.min()), max(px,obs.high.max())
            path['observed_hours'] = len(obs)
            term_extremes(path,row.open,side,row.adr,lo,hi,'observed_')
    return path


def cases(q, scenario, direction=1):
    z = eligible(q,direction=direction)
    vs = q[q.report].copy()
    vs['test'] = scenario
    vs['qualified'] = vs.index.isin(z.index)
    vs['linked'] = vs.index.isin(z.index[z.linked])
    vs['hit'] = z.hit.reindex(vs.index)
    vs['roll_component'] = np.where(vs.tue.notna(),0.,np.nan)
    vs['units'] = np.where(vs.asset.str.startswith('HO'),'USD/gal','USD/bbl')
    paths = {d:excursions(r,d,d+ONE,direction) for d,r in vs[vs.tue.notna()].iterrows()}
    vs = vs.join(pd.DataFrame.from_dict(paths,orient='index'))
    return vs,z


def peace_events():
    logs = pd.read_csv(io.BytesIO(source('c33/events.csv',C33)))
    p = logs.loc[logs.kind.eq(2) & logs.description.str.contains(
        r'truce|ceasefire|peace agreement|deal with Iran and authorises lifting',case=False)].copy()
    t = pd.to_datetime(p.date+'T'+p.time_utc,utc=True).dt.tz_convert(NY)
    minute = p.precision.eq('minute')
    ok = minute & (((t.dt.weekday==4)&(t.dt.hour*60+t.dt.minute>870)) |
                   (t.dt.weekday==5) | ((t.dt.weekday==6)&(t.dt.hour<18)))
    ok |= (p.precision=='date') & pd.to_datetime(p.date).dt.weekday.eq(5)
    p = p[ok].copy()
    additional = []
    for row in pd.read_csv(OIL/'peace_additions.csv').itertuples():
        day = pd.Timestamp(row.day)
        assert day.weekday()==5
        if day.year<2018:
            url = ('https://raw.githubusercontent.com/nixworks/wiki-raw/'
                   '96090c10f91c8c1be0c91201e217f4aef78f0989/data/'+day.strftime('%Y_%B_%-d.txt'))
        else:
            url = ('https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/'
                   'd3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/'+day.strftime('%Y/%m-%d.html.gz'))
        additional.append(dict(date=row.day,time_utc=None,precision='date',description=row.summary,
                               source=url,evidence='Saturday digest citing '+row.cited))
    p = pd.concat([p,pd.DataFrame(additional)],ignore_index=True)
    p.loc[p.precision=='date','time_utc'] = None
    p['session'] = pd.to_datetime(p.date) + pd.offsets.Week(weekday=0)
    p = p.sort_values('session')
    assert p.session.is_unique
    return p.set_index('session')[['date','time_utc','precision','description','source','evidence']]


def weekdays():
    # Earliest warning in an overnight window. No use of an amended attack time.
    alerts = pd.DataFrame(json.loads(get(UKMTO,'alerts.json')))
    alerts = alerts[(alerts.type=='Attack') & ((alerts.vessel=='Tanker') |
                    (alerts.place=='Strait of Hormuz'))].sort_values('created')
    ts = pd.to_datetime(alerts.created,utc=True).dt.tz_convert(NY)
    by_day = {}
    for key,r in alerts.iterrows():
        t = ts[key].tz_localize(None)
        tod = t-t.normalize()
        if t.weekday() in range(4) and tod>pd.Timedelta(hours=14,minutes=30):
            d = t.normalize()+ONE
        elif t.weekday() in range(1,5) and tod<pd.Timedelta(hours=9):
            d = t.normalize()
        else:
            continue
        mark = max(d-pd.Timedelta(hours=6),t.floor('h')+pd.Timedelta(hours=1))
        a = by_day.setdefault(d,dict(hours=int((mark-d)/pd.Timedelta(hours=1)),
                                     reports=[], first_utc=r.created,source=UKMTO))
        a['reports'].append(str(r.n))
    x,h,rr = series('Brent')
    rows = []
    for d in pd.bdate_range('2026-02-03','2026-12-24'):
        if d.weekday()==0:
            continue
        for hour in ([by_day[d]['hours']] if d in by_day else sorted({a['hours'] for a in by_day.values()})):
            mark = timestamp(d,hour)
            pre = d-ONE
            info = by_day.get(d,{})
            r = dict(session=d,asset='Brent',report=d in by_day,hour=hour,
                     measured_utc=mark.tz_convert('UTC').isoformat(),measure='hour',
                     first_utc=info.get('first_utc'),warnings=' '.join(info.get('reports',[])),
                     pre=pre,source=info.get('source'),prior=x.close.get(pre,np.nan),
                     open=h.open.get(mark,np.nan),adr=x.adr.get(pre,np.nan),valid=False)
            i = x.index.searchsorted(d)
            if d in x.index and pre in x.index and i+2<len(x):
                end = x.index[i+2]
                good = (not rr.isin(x.index[i:i+3]).any() and end.year==pre.year and
                        end-d<=5*ONE and x.close.iloc[i:i+3].gt(0).all() and
                        r['prior']>0 and r['open']>0 and r['prior']!=r['open'])
                if good:
                    gap = r['open']-r['prior']
                    r.update(valid=True, end=end, gap_pct=100*gap/r['prior'], roll_component=0.)
                    for j in range(3):
                        r['d'+str(j)] = x.close.iloc[i+j]
                        r['kept'+str(j)] = (r['d'+str(j)]-r['prior'])/gap
                    if d in by_day:
                        r.update(excursions(pd.Series(r),d,end,1,mark))
            rows.append(r)
    df = pd.DataFrame(rows)
    df['qualified'] = df.gap_pct.ge(1-EPS)
    df['linked'] = False
    last = pd.Timestamp.min
    for i,r in df[df.report & df.qualified].iterrows():
        if r.session<=last:
            df.loc[i,'linked']=True
        else:
            last=r.end
    z = df[df.qualified & ~df.linked].copy()
    z['hit'] = z.kept2.ge(.5-EPS)
    obs = z[z.report]
    b = z[~z.report]
    grouped = b.groupby('hour').hit.agg(['sum','size','mean'])
    result = counts(z)
    result.update(second_settlement_hits=int(obs.kept1.ge(.5-EPS).sum()),
                  second_controls_hit=int(b.kept1.ge(.5-EPS).sum()))
    # One vote using per-hour non-report averages at the observed measurement hours.
    baseline = obs.hour.map(grouped['mean'])
    result['same_hour_control_rate'] = float(baseline.mean()) if len(obs) and baseline.notna().all() else None
    watch = df[df.report].copy()
    watch['control_hits'] = watch.hour.map(grouped['sum'])
    watch['control_n'] = watch.hour.map(grouped['size'])
    watch['hit_d2'] = watch.kept2.ge(.5-EPS).where(watch.qualified)
    save(watch,'weekday_reports',False)
    save(b[['session','hour','gap_pct','kept1','kept2','hit']],'weekday_comparators',False)
    return result


def match(z,name='matched'):
    z = z[~z.linked].copy()
    cols = ['gap_pct','week','ovx']
    features = z[cols].copy()
    features[['gap_pct','ovx']] = np.log(features[['gap_pct','ovx']])
    features = features / features.std()
    out,check = [],{}
    for label,series_mask in [('pre-2026',z.index.year<2026),('2026',z.index.year==2026)]:
        cases,control = z[series_mask & z.report], z[series_mask & ~z.report]
        for d,r in cases.iterrows():
            delta = (features.loc[control.index] - features.loc[d]).dropna()
            row = dict(era=label,case=d,hit=int(r.hit),accepted=False,prior_week_roll=r.week_switch,
                       **{c:r[c] for c in cols})
            if not delta.empty:
                dist = np.sqrt((delta**2).sum(axis=1))
                twin = dist.idxmin()
                other = control.loc[twin]
                row.update(control=twin,control_hit=int(other.hit),distance=dist[twin],
                           accepted=bool(delta.loc[twin].abs().max()<=1.5),
                           control_week_roll=other.week_switch,
                           **{'control_'+c:other[c] for c in cols},
                           **{'delta_sd_'+c:delta.loc[twin,c] for c in cols})
            out.append(row)
        ok = [r for r in out if r['era']==label and r['accepted']]
        check[label] = dict(n=len(ok),hits=sum(r['hit'] for r in ok),
                            controls_hit=sum(r['control_hit'] for r in ok),
                            controls_unique=len({r['control'] for r in ok}))
    save(pd.DataFrame(out),name,False)
    return check


def fragile(frames):
    rows = []
    for clock,q in frames.items():
        for cut in (.5,.75,1,1.5,2,3):
            for end in CLOCKS:
                for frac in (.5,1):
                    z = eligible(q,cut,end,frac)
                    rows.append(dict(clock=clock,cut=cut,end=end,retention=frac,**counts(z)))
    save(pd.DataFrame(rows),'fragility',False)


def permute(z, seed, draws=100000, strata=False):
    """Shuffle a fixed event count across eligible weekends, not all dates."""
    rng = np.random.default_rng(seed)
    z = z[~z.linked]
    sim = np.zeros(draws,dtype=np.int32)
    for g in ([z[z.index.year<2026],z[z.index.year==2026]] if strata else [z]):
        n = int(g.report.sum())
        if not n:
            continue
        y = g.hit.to_numpy(dtype=np.int32)
        for start in range(0,draws,2000):
            size = min(2000,draws-start)
            priority = rng.random((size,len(g)))
            picked = np.argpartition(priority,n-1,axis=1)[:,:n]
            sim[start:start+size] += y[picked].sum(axis=1,dtype=np.int32)
    actual = int(z.loc[z.report,'hit'].sum())
    return float((1+(sim>=actual).sum())/(draws+1))


def split_masks(q):
    """D13 oil states are used only as labels on report weekends."""
    s = SCAN[SCAN.asset.eq(q.asset.iloc[0])].set_index('monday').reindex(q.index)
    masks = {'all':q.report}
    for k in ('week','month','ma50','ma200','y2w','y2m','rv','ovx','ovx_prior'):
        threshold = int(k in ('rv','ovx','ovx_prior'))
        masks[k+' high'] = s[k].gt(threshold)
        masks[k+' low'] = s[k].le(threshold)
    for k in ('confirmed','cut'):
        for flag in ('yes','no','unknown'):
            masks[k+' '+flag] = s[k].eq(flag)
    masks.update({'late Dec':s.dec.eq(True),'other':s.dec.eq(False),
                  'positive hour':s.hgap.gt(0),'negative hour':s.hgap.lt(0)})
    return masks


def search(frames, observed, draws=20000):
    """Common random permutations, keeping label overlaps within the same risk set.

    Conditional family focuses on retention and direction in the two oils.
    The separate full adjustment prices the choices beyond this family.
    """
    rng = np.random.default_rng(20261227013)
    cells,unique = [], {}
    for asset,q in frames.items():
        splits = split_masks(q)
        for label, mask in [('nonzero',q.gap_pct.abs()>EPS), ('up',q.gap_pct>0),
                            ('down',q.gap_pct<0), ('abs05',q.gap_pct.abs()>=.5-EPS),
                            ('up1',q.gap_pct>=1-EPS)]:
            for era, subset in [('all',mask),('pre',mask & (q.index.year<2026)),
                                ('2026',mask & (q.index.year==2026))]:
                for horizon in ('mon','tue','wed'):
                    a = keep_first(q[subset & q['kept_'+horizon].notna()])
                    a = a[~a.linked]
                    if a.report.sum()<1:
                        continue
                    universe = tuple(MON.get_indexer(a.index))
                    outcomes = {'rise':a[horizon]>a.prior}
                    if horizon!='wed':
                        outcomes['half'] = a['kept_'+horizon].ge(.5-EPS)
                    for split,flag in splits.items():
                        # Follow D13's split counts without introducing a new
                        # high-dimensional interaction scan.
                        if split!='all' and (era!='all' or label!='nonzero'):
                            continue
                        cond = (a.report & flag.reindex(a.index)).values
                        n = int(cond.sum())
                        if n<1 or n>=len(a):
                            continue
                        for metric,y in outcomes.items():
                            K = int(y.sum())
                            if K in (0,len(a)):
                                continue
                            vals = np.arange(n+1)
                            tail = np.minimum(hypergeom.sf(vals-1,len(a),K,n),
                                              hypergeom.cdf(vals,len(a),K,n))
                            unique.setdefault(universe,[]).append((np.where(cond)[0],y.to_numpy(),tail))
                            cells.append(dict(asset=asset,label=label,era=era,horizon=horizon,
                                              split=split,metric=metric,n=n,base_n=len(a)))
    save(pd.DataFrame(cells),'search_family',False)
    minp = np.ones(draws)
    for start in range(0,draws,500):
        k = min(500,draws-start)
        order = np.argsort(rng.random((k,len(MON))),axis=1)
        for universe,caseset in unique.items():
            rank = np.full(len(MON),-1,dtype=np.int32)
            rank[list(universe)] = np.arange(len(universe))
            sample = rank[order]
            sample = sample[sample>=0].reshape(k,len(universe))
            for pos,y,tail in caseset:
                hits = y[sample[:,pos]].sum(axis=1)
                minp[start:start+k] = np.minimum(minp[start:start+k],tail[hits])
    return (float((1+(minp<=observed+1e-12).sum())/(draws+1)),len(cells))


def inference(daily,wti,best):
    z = eligible(daily)
    c = counts(z)
    exact = float(hypergeom.sf(c['hits']-1,c['all_n'],c['all_hit'],c['n']))
    raw = permute(z,20261227011)
    joint,choices = search({'Brent':daily,'WTI':wti},exact)
    repeat = permute(z,20261227012)
    d = pd.concat([table('detail/t01_splits.csv'),table('detail/t01_quote_splits.csv')])
    valid = d.loc[(d.n>0) & (d.n<d.base_n)]
    family = len(valid)*2
    return dict(raw_p=raw,exact_p=exact,repeat_p=repeat,
                conditional_search_p=joint,conditional_cells=choices,all_tests=family,
                search_p=min(1.,family*repeat), by_era_p=permute(z,20261227014,strata=True),
                alternative_clock_p=permute(eligible(best),20261227015),
                ungrouped_p=permute(z.assign(linked=False),20261227016))


def named_front(q):
    """Check archive availability and explicitly label estimated contract codes."""
    x,_,_=series('WTI')
    eia = pd.read_excel(io.BytesIO(get('https://www.eia.gov/dnav/pet/hist_xls/RCLC1d.xls',
                                        'RCLC1.xls')),sheet_name=1,header=2,index_col='Date').iloc[:,0]
    expiry_dates = pd.DatetimeIndex(ROLL.loc[ROLL.market.eq('WTI'),'date'])
    rows = []
    for d,r in q[q.report].iterrows():
        # Incoming WTI delivery is two months after roll-calendar month.
        month = expiry_dates[expiry_dates.searchsorted(r.pre,'right')-1].to_period('M')+2
        sym = f'CL{TICKER[month.month-1]}{month.year%100:02d}.NYM'
        days = [r.pre,d,d+ONE]
        same = eia.reindex(days).sub(x.close.reindex(days)).abs().le(.0051).all()
        row = dict(session=d,estimated_front=sym,roll_mon=r.switch_mon,roll_tue=r.switch_tue,
                   daily_gap=r.gap_pct,daily_kept=r.kept_tue,official_EIA_f1_all3_match=bool(same))
        name = OIL/'.cache/public'/('y_'+sym+'_1d')
        if name.exists():
            exact = yahoo(sym)
            same = exact.reindex(days).close.sub(x.close.reindex(days)).abs().le(.0051).all()
            row['expiry_prices_match'] = bool(same)
            row['named_status'] = 'available' if exact.close.reindex(days).notna().all() else 'incomplete'
        else:
            row['named_status'] = 'download failed' if name.with_suffix(name.suffix+'.err').exists() else 'not attempted'
        rows.append(row)
    save(pd.DataFrame(rows),'wti_deliveries',False)


def roll_audit():
    rows = []
    for asset in ('Brent','WTI'):
        x,_,_ = series(asset)
        if asset=='WTI':
            curves = [pd.read_excel(io.BytesIO(get(f'https://www.eia.gov/dnav/pet/hist_xls/RCLC{i}d.xls',
                                  f'RCLC{i}.xls')),sheet_name=1,header=2,index_col='Date').iloc[:,0]
                      for i in (1,2)]
        for d in EVENTS.index:
            f = d-3*ONE
            for entry in ROLL[(ROLL.market==asset.upper()) & (ROLL.date>f) & (ROLL.date<=d+ONE)].itertuples():
                bridge = np.nan
                src = 'missing paired prices'
                if asset=='WTI' and entry.prior in curves[0].index and entry.prior in curves[1].index:
                    bridge = curves[1].get(entry.prior) - curves[0].get(entry.prior)
                    src = 'EIA F2 less F1, prior close'
                incoming = 'CLG27.NYM' if asset=='WTI' else 'BZG27.NYM'
                if entry.date in (pd.Timestamp('2026-12-01'),pd.Timestamp('2026-12-22')):
                    bridge = yahoo(incoming).close.get(entry.prior,np.nan)-x.close.get(entry.prior,np.nan)
                    src = f'{incoming} less front, prior close'
                gross = x.close.get(d+ONE,np.nan)-x.close.get(f,np.nan)
                rows.append(dict(asset=asset,session=d,switch=entry.date,prior=entry.prior,
                                 gross_usd_bbl=gross,roll_usd_bbl=bridge,
                                 move_ex_roll_usd_bbl=gross-bridge,source=src))
    save(pd.DataFrame(rows),'excluded_rolls',False)


def today():
    rows=[]
    for name in ('BZG27.NYM','BZH27.NYM','CLG27.NYM','CLH27.NYM','HOF27.NYM','HOG27.NYM'):
        f = yahoo(name)
        stamp = pd.Timestamp('2026-12-24')
        digits = 4 if name.startswith('HO') else 2
        val = Decimal(str(round(float(f.at[stamp,'close']),digits)))
        trigger = val*Decimal('1.01') if name.startswith('BZ') else None
        first = trigger.quantize(Decimal('.01'),rounding=ROUND_CEILING) if trigger else None
        assert f.at[stamp,'volume']>0
        rows.append(dict(symbol=name,session=stamp,close=val,one_percent=trigger,first_cent=first,
                         volume=f.at[stamp,'volume'],url=f.attrs['url']))
    save(pd.DataFrame(rows),'christmas',False)


def source_receipts():
    """Only price and report inputs requested by this step, regardless of cache history."""
    receipts = []
    cache = OIL / '.cache/public'
    for key in sorted(receipt_keys()):
        receipt = cache / (key + '.json')
        if not receipt.is_file():
            receipt = cache / (key + '.err')
        rec = json.loads(receipt.read_text())
        assert rec['url'].startswith('https://')
        receipts.append(dict(label=key,**rec))
    save(pd.DataFrame(receipts),'sources',False)


def run():
    b = weekends('Brent')
    w = weekends('WTI')
    early = weekends('Brent','best')
    assert len(EVENTS)==78 and EVENTS.index.is_unique
    zz = eligible(b)
    assert (zz.report.sum(),zz[zz.report].hit.sum(),len(zz),zz.hit.sum())==(10,9,55,26)
    save(EVENTS.rename_axis('session'),'attacks')
    report_ledger, denominators, tests = [],[],{}
    def test(frame,key,side=1):
        q,z = cases(frame,key,side)
        report_ledger.append(q)
        denominators.append(z.assign(test=key))
        tests[key] = counts(z)
        return z
    a = test(b,'D13 Brent')
    test(early,'Dated Brent')
    test(weekends('Brent','hour'),'Brent hourly only')
    test(weekends('Brent','checked'),'Brent compatible hours')
    test(w,'D13 WTI')
    test(weekends('WTI','best'),'Dated WTI')
    test(weekends('CLG27.NYM','hour'),'CLG27 fixed')
    test(weekends('CLH27.NYM','hour'),'CLH27 fixed')
    for sym, start, stop in [('CLQ26.NYM','2026-06-23','2026-07-21'),
                             ('CLZ26.NYM','2026-10-21','2026-11-20')]:
        named = weekends(sym,'hour')
        named = named[(named.pre>=start) & (named.index+ONE<=pd.Timestamp(stop))]
        test(named,sym+' front')
    test(weekends('HO','best'),'Heating oil')
    test(weekends('HO','checked'),'Heating oil compatible hours')
    test(weekends('HOF27.NYM','hour'),'HOF27 fixed')
    peace = peace_events()
    backup = early.copy()
    backup['attack'] = backup.report
    backup['report'] = backup.index.isin(peace.index)
    test(backup,'Ceasefire',-1)
    # Progress and a cancelled strike are peace news without a declared
    # agreement. Keep separate from the stricter fresh count.
    wide = backup.copy()
    wide.loc[pd.to_datetime(['2026-05-25','2026-08-03']),'report'] = True
    test(wide,'Ceasefire incl progress',-1)
    save(peace.join(backup[['attack','gap_pct','kept_tue','measure']]),'ceasefires')
    tests['Weekday'] = weekdays()
    z = tests['Weekday']
    votes = {k:score(tests[k]) for k in ('Heating oil','Ceasefire')}
    tape = OIL.parent / 'wti_stats.json'
    if tape.exists():
        named = json.loads(tape.read_text())
        tests['Named WTI'] = dict(hits=named['hits'], n=named['n'],
                                  controls_hit=named['base_hits'], controls_n=named['base_n'])
        votes['Named WTI'] = named['vote']
        assert votes['Named WTI']==score(tests['Named WTI'])
    else:
        print('Pending named WTI. Rerun once ../wti_stats.json exists.')
        votes['Named WTI'] = None
    rate = z['same_hour_control_rate']
    votes['Weekday'] = int(np.sign(z['hits']/z['n']-rate)) if z['n']>=2 and rate is not None else None
    use = [v for v in votes.values() if v is not None]
    status = 'unresolved'
    if not tape.exists():
        status = 'pending'
    elif len(use)>=2:
        if use.count(1)>len(use)/2:
            status = 'agree'
        if use.count(-1)>len(use)/2:
            status = 'reverse'
    merged = pd.concat(report_ledger).rename_axis('session')
    save(merged,'paths')
    chart(merged,OIL/'opening.svg')
    save(pd.concat(denominators).rename_axis('session'),'eligible_gaps')
    q = QUOTES[QUOTES.asset.eq('Brent quotes')].set_index('monday')
    audit = b[b.report][['prior','daily_open','hour_open','hour_volume','gap_pct','kept_tue','tue']].join(
        early[['prior','measure','open','gap_pct','kept_tue','tue']],rsuffix='_dated').join(
        q[['first_utc','delay_min','first']])
    audit['hour_check'] = b.hour_check
    save(audit,'opening_check')
    named_front(w)
    roll_audit()
    pv = inference(b,w,early)
    checks = match(a)
    dated_checks = match(eligible(early),'matched_dated')
    matched = all(r['n']>0 and r['hits']>r['controls_hit'] for r in checks.values())
    fragile({'D13':b,'dated':early})
    today()
    source_receipts()
    final = dict(**pv,fresh=status,matched=matched,tests=tests,votes=votes,matching=checks,matching_dated=dated_checks)
    (OIL/'stats.json').write_text(json.dumps(final,indent=2,allow_nan=False)+'\n')
    print(json.dumps(final,indent=2,allow_nan=False))


if __name__ == '__main__':
    run()
