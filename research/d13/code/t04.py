"""D13 topic 4. Daily US oil, Treasury and breakeven gaps.

Run python research/d13/code/t04.py. No fitted models or look-ahead filters.
The forward path freezes the starting scale and anchor. The trailing change
alone can seem to close a gap when an old price drops out of the window.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from common import CACHE as PUBLIC, tff, yahoo
from states import THRESH, nearest, panel
from t04_sources import CACHE, ROOT, SOURCES, eia, fed, load, treasury

os.environ.setdefault('MPLCONFIGDIR',str(CACHE/'mpl'))
OUT = ROOT / 'data'
DETAIL = ROOT / 'detail'
FIRST = pd.Timestamp('1990-01-01')
CUT = pd.Timestamp('2026-12-24')
FIELDS = ['wti', '10y', 'be', '2y', 'CAD', 'NOK', 'XLE']
REGIME = ['spx50','dxy50','y1050','flat','flatter','vixlow','movelow']
TICKERS = dict(spx='^GSPC',dxy='DX-Y.NYB',move='^MOVE',vix='^VIX',XLE='XLE',cl='CL=F')
LIMIT = 1.5
RESET = .75
WINDOW = 60


def export(frame, key):
    frame.to_csv(OUT/f't04_{key}.csv', index=False, date_format='%Y-%m-%d',
                 float_format='%.6g', lineterminator='\n')


def audit(name, series, source):
    marks = {d.strftime('%Y-%m-%d'): ('absent' if d not in series.index else
             'blank' if pd.isna(series.loc[d]) else f'{series.loc[d]:.7g}')
             for d in pd.date_range('2026-12-22', '2026-12-25')}
    assert series.index.is_unique and series.index.is_monotonic_increasing
    return dict(series=name, source=source, start=series.first_valid_index(),
                end=series.last_valid_index(), observed=series.count(),
                blanks=series.isna().sum(), **marks)


def inputs():
    data = {name:yahoo(sym).close for name,sym in TICKERS.items()}
    checks = [audit(name, data[name], sym) for name,sym in TICKERS.items()]
    hist = eia('cl1')
    checks.append(audit('wti_history', hist, 'EIA RCLC1'))
    paired = (data['cl'] - hist).abs().dropna()
    assert paired.size >= 5000 and paired.mean() < .01
    data['wti'] = data.pop('cl').round(2).combine_first(hist)
    # Treasury CSV starts in 1990. Use H.15 before then for the scale only.
    curves = treasury()
    h15 = fed('H15')
    early = {}
    for mat, code in (('2y','RIFLGFCY02_N.B'), ('10y','RIFLGFCY10_N.B')):
        checks.append(audit('warmup_'+mat, h15[code], 'Fed H.15 '+code))
        early[mat] = h15[code].loc['1985':'1989']
    for k in curves:
        checks.append(audit(k, curves[k], 'US Treasury par, 10y BE = nominal less TIPS'))
    # The entire Treasury row is blank on 2010-10-11. H.15 also marks no auction
    # curve that day. This is a bond holiday outside the joint trading calendar.
    absent = curves.index[curves['10y'].isna()]
    assert list(absent)==[pd.Timestamp('2010-10-11')] and h15['RIFLGFCY10_N.B'].reindex(absent).isna().all()
    warm = pd.DataFrame(early)
    curves = pd.concat([warm.loc[warm['10y'].notna()],curves.drop(index=absent)])
    for k in curves:
        data[k] = (100*curves[k]).round(7)
    # H.10 noon NY as primary. Preserve FX signs as USD per CAD/NOK.
    refs = pd.read_csv(load('fx.csv'), parse_dates=['TIME_PERIOD'])
    ref = refs.pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE')
    assert refs.OBS_STATUS.eq('A').eq(refs.OBS_VALUE.notna()).all()
    for sym in ref:
        checks.append(audit('ECB_'+sym,ref[sym],'ECB EXR daily 14:15 Frankfurt reference'))
    h10 = fed('H10')
    for k, code in [('CAD','RXI_N.B.CA'),('NOK','RXI_N.B.NO')]:
        primary = 1/h10[code]
        checks.append(audit('Fed_'+k, primary, 'Fed H.10 noon NY reciprocal '+code))
        data[k] = primary.combine_first(ref.USD/ref[k])
    dates = curves.index.intersection(data['spx'].index).sort_values()
    p = pd.DataFrame(data, index=dates).loc['1985':CUT]
    assert p.index[-1]==CUT and not p.loc['2026-12-22':].isna().any().any()
    for k in p:
        checks.append(audit('joint_'+k, p[k], 'joint S&P 500 and US Treasury dates'))
    cq = tff('043602')
    checks.append(audit('CFTC_TY',cq.net,'CFTC TFF 043602 public by NY date, not daily'))
    export(pd.DataFrame(checks), 'sources')
    receipts = []
    for name in SOURCES:
        if name in ('wti.xls','brent.xls'):
            continue
        receipts.append(dict(key=name,**json.loads((CACHE/name).with_suffix('.json').read_text())))
    for ticker in TICKERS.values():
        m = json.loads((PUBLIC/f'y_{ticker}_1d.json').read_text())
        receipts.append(dict(key=ticker,url=m['url'],fetched=m['accessed'],sha256=m['sha256'],bytes=m['size']))
    export(pd.DataFrame(receipts), 'receipts')
    issues = []
    for col in p:
        s = p[col].loc[max(p[col].first_valid_index(),FIRST):]
        for date in s.index[s.isna()]:
            issues.append(dict(date=date,series=col,reason='missing on joint calendar, no bridging'))
    export(pd.DataFrame(issues), 'holes')
    return p


def formation(p):
    x = p[FIELDS].copy()
    for k in ['CAD','NOK','XLE']:
        x[k] = 100*np.log(x[k])
    move = x.diff(WINDOW).where(x.rolling(WINDOW+1).count()==WINDOW+1)
    prior = move.shift().rolling(756, min_periods=63)
    sd = prior.std().replace(0, np.nan)
    z = (move-prior.mean())/sd
    return x,move,sd,z


def flags(p):
    slope = p['10y']-p['2y']
    diffs = pd.DataFrame({
        'spx50':p.spx-p.spx.rolling(50).mean(),
        'dxy50':p.dxy-p.dxy.rolling(50).mean(),
        'y1050':p['10y']-p['10y'].rolling(50).mean(),
        'flat':50-slope,
        'flatter':-slope.diff(63),
        'vixlow':p.vix.shift().rolling(252).median()-p.vix,
        'movelow':p.move.shift().rolling(252).median()-p.move})
    return diffs.gt(0).astype(float).where(diffs.notna())


def episodes(g):
    """One crossing per spell, with a 60-session exclusion from a selected row."""
    triggers = pd.Series(False,index=g.index)
    armed, last = True, -WINDOW-1
    prev = np.nan
    for i,(d,v) in enumerate(g.abs().items()):
        if v<=RESET:
            armed=True
        if (d>=FIRST and armed and i-last>WINDOW and prev<LIMIT<=v):
            triggers.iloc[i]=True
            armed,last=False,i
        prev=v
    assert (np.diff(np.flatnonzero(triggers))>WINDOW).all()
    return triggers


def meta_for(p,z,leg):
    a = pd.DataFrame(index=p.index)
    a['date']=a.index
    a['gap']=z.wti-z[leg]
    a['episode']=episodes(a.gap)
    a['oil_rich']=a.gap.gt(0)
    signs=np.sign(p.wti.diff(5)*p.spx.diff(5))
    a['proxy']=signs.map({1:'demand',-1:'supply'})
    linked=['2y','be' if leg=='10y' else '10y','CAD','NOK','XLE']
    oil_dist = z[linked].sub(z.wti,axis=0).abs()
    rate_dist = z[linked].sub(z[leg],axis=0).abs()
    near = (oil_dist<rate_dist).astype(float).where(oil_dist.notna()&rate_dist.notna())
    a['oil_votes']=near.sum(axis=1,min_count=len(linked))
    a['majority']=a.oil_votes.ge(3).astype(float).where(a.oil_votes.notna())
    reg=flags(p)
    assert reg.iloc[-1].notna().all()
    a[REGIME]=reg
    a['agree']=reg.eq(reg.iloc[-1]).sum(axis=1).where(reg.notna().all(axis=1))
    a['similar']=a.agree.ge(4).astype(float).where(a.agree.notna())
    for k in linked:
        a[k+'_near_oil']=near[k]
    return a


def leg_ranges(dates, start, end):
    """Inclusive endpoints. A crossing gets two independent legs sharing the turn."""
    if dates[start].year==dates[end].year:
        return [('same',start,end)]
    i = dates.searchsorted(pd.Timestamp(dates[start].year+1,1,1))-1
    assert start<=i<end
    return [('to_turn',start,i),('from_turn',i,end)]


def outcomes(x,sd,meta,leg):
    """Path accounting frozen at t. Only intact intervals can generate a hit.

    After the year turn, only still-open gaps enter the second-leg denominator.
    The share attributed to each side is measured from that leg's start.
    """
    rows=[]
    dates=x.index
    w=x.wti.to_numpy()
    r=x[leg].to_numpy()
    sw=sd.wti.to_numpy()
    sr=sd[leg].to_numpy()
    gaps=meta.gap.to_numpy()
    for t in np.flatnonzero((meta.index>=FIRST)&(meta.gap.abs()>1e-9)):
        sign = np.sign(gaps[t])
        # A gap formed today is an observation at t close. D0 documents the
        # mechanical selection, subsequent windows begin at that close.
        for h in [0,1,2,12,20,60]:
            if t+h>=len(dates):
                continue
            for part,a,b in leg_ranges(dates,t-1 if h==0 else t,t+h):
                if b<=a or not (np.isfinite(w[min(t,a):b+1]).all() and np.isfinite(r[min(t,a):b+1]).all()):
                    continue
                rec=dict(date=dates[t],h=h,part=part,start=dates[a],end=dates[b],sessions=b-a,
                         oil_usd=w[b]-w[a],rate_bp=r[b]-r[a])
                if h>0:
                    closed_before = sign*((r[t:a+1]-r[t])/sr[t]-(w[t:a+1]-w[t])/sw[t])
                    remaining=abs(gaps[t])-closed_before[-1]
                    oil=-sign*(w[a+1:b+1]-w[a])/sw[t]
                    rate=sign*(r[a+1:b+1]-r[a])/sr[t]
                    net=oil+rate
                    # Compare the displayed z-gap with actual moves at the
                    # entry scale. Preserve the sign of the original gap.
                    rec['rolling_start']=gaps[a]
                    rec['rolling_end']=gaps[b]
                    rec['fixed_start']=sign*remaining
                    rec['fixed_end']=sign*(remaining-net[-1])
                    if np.isfinite(gaps[a]) and np.isfinite(gaps[b]):
                        rec['optical']=int(abs(gaps[b])<=abs(gaps[a])/2 and net[-1]<0 and remaining>0)
                    open_at_start=closed_before.max()<abs(gaps[t])
                    if open_at_start:
                        hit=net>=remaining
                        rec['close']=int(hit.any())
                        rec['half']=int(net.max()>=remaining/2)
                        rec['oil_won']=rec['rate_won']=0
                        rec['tie']=0
                        if hit.any():
                            i=hit.argmax()
                            winner='oil_won' if oil[i]>rate[i] else 'rate_won' if oil[i]<rate[i] else 'tie'
                            rec[winner]=1
                            rec['first_close']=dates[a+i+1]
                            rec['days']=i+1
                            rec['oil_contribution']=oil[i]
                            rec['rate_contribution']=rate[i]
                        rec['remaining_start']=remaining
                        rec['net_convergence']=net[-1]
                    rec['eligible']=open_at_start
                rows.append(rec)
    q=pd.DataFrame(rows)
    assert (q.loc[q.close.notna(),'close']==q.loc[q.close.notna(),['oil_won','rate_won','tie']].sum(axis=1)).all()
    assert (q.start.dt.year.eq(q.end.dt.year) | q.part.eq('from_turn')).all()
    return q.join(meta.drop(columns='date'),on='date')


def pre_states(p,leg):
    """C12 states at last prior close. Rates use bp and volatility of daily bp."""
    frames={}
    for asset in ['wti',leg]:
        a=panel(p[asset], '043602' if asset=='10y' else None, early=False)
        if asset!='wti':
            x=p[asset]
            for k,h in [('week',5),('month',21)]:
                a[k]=x.diff(h).where(x.rolling(h+1).count()==h+1)
            rv=x.diff().rolling(20).std()*np.sqrt(252)
            a['rv']=rv/rv.shift().rolling(252).median().replace(0,np.nan)
        frames[asset]=a
    return frames


def current_buckets(meta):
    v=meta.iloc[-1]
    side=meta.oil_rich.eq(v.oil_rich)
    proxy=meta.proxy.eq(v.proxy)
    links=meta.majority.eq(v.majority)
    regime=meta.similar.eq(1)
    joint=meta.majority.notna() & meta.similar.notna() & meta.proxy.notna()
    episodes=meta.episode
    conds={'all dates':pd.Series(True,index=meta.index),
           'all wide dates':meta.gap.abs().ge(LIMIT),
           'episodes':episodes,
           'oil rich':episodes & meta.oil_rich,'oil cheap':episodes & ~meta.oil_rich,
           'supply':episodes & meta.proxy.eq('supply'),
           'demand':episodes & meta.proxy.eq('demand'),
           'A all complete':episodes & joint,
           'B + proxy':episodes & joint & proxy,
           'C + linked majority':episodes & joint & proxy & links,
           'D + regime majority':episodes & joint & proxy & links & regime,
           'E + signed gap':episodes & joint & proxy & links & regime & side,
           'all seven align':episodes & meta.agree.eq(7)}
    for k in list(REGIME)+[i for i in meta if i.endswith('_near_oil')]+['majority','similar']:
        for flag in [1,0]:
            conds[k+'='+str(flag)]=episodes & meta[k].eq(flag)
    return pd.DataFrame(conds)


def summarize(q,buckets,leg, *, after=False):
    """A row always includes unconditional and all qualifying-date benchmarks."""
    s=q.loc[q.date.dt.year.gt(2015)] if after else q
    tables=[]
    for (h,part), block in s.groupby(['h','part']):
        mask=buckets.reindex(block.date).set_axis(block.index)
        # Each column applies to a dated sample, with fresh denominators for closure.
        if h>0:
            stats=block[['close','half','oil_won','rate_won','tie','optical']].copy()
            stats['oil_up']=block.oil_usd.gt(0).astype(int)
            stats['rate_up']=block.rate_bp.gt(0).astype(int)
        else:
            stats=pd.DataFrame({'oil_up':block.oil_usd.gt(0).astype(int),'rate_up':block.rate_bp.gt(0).astype(int)})
        stats['oil_mean_usd']=block.oil_usd
        stats['rate_mean_bp']=block.rate_bp
        num=mask.to_numpy(dtype=float).T @ stats.fillna(0).to_numpy(dtype=float)
        den=mask.to_numpy(dtype=float).T @ stats.notna().to_numpy(dtype=float)
        mean=np.divide(num,den,out=np.full_like(num,np.nan),where=den>0)
        out=pd.DataFrame(mean,index=mask.columns,columns=stats.columns)
        out['n']=den[:,0].astype(int)
        out['price_n']=den[:,-1].astype(int)
        if h>0:
            out['hits']=num[:,0].astype(int)
            out['optical_n']=den[:,5].astype(int)
            out['optical_count']=num[:,5].astype(int)
        for k in [*stats.columns,'n','price_n']:
            out['base_'+k]=out.loc['all dates',k]
            out['wide_'+k]=out.loc['all wide dates',k]
        out['flag']=np.where(out.n.eq(0),'absent',np.where(out.n.le(10),'THIN',''))
        out['dates_if_thin']=''
        if h>0:
            from scipy.stats import binom
            cols=out.index[(out.n>0)&(out.n<=10)]
            for label in cols:
                matches=block.loc[mask[label]&block.close.notna(),'date']
                out.loc[label,'dates_if_thin']=' '.join(matches.dt.strftime('%Y-%m-%d'))
            hi=binom.sf(out.hits-1,out.n,out.base_close)
            lo=binom.cdf(out.hits,out.n,out.base_close)
            out['directional_tail_vs_base']=np.where(out.flag=='THIN',np.where(out.close>=out.base_close,hi,lo),np.nan)
            hi=binom.sf(out.hits-1,out.n,out.wide_close)
            lo=binom.cdf(out.hits,out.n,out.wide_close)
            out['directional_tail_vs_wide']=np.where(out.flag=='THIN',np.where(out.close>=out.wide_close,hi,lo),np.nan)
        out['leg']=leg
        out['since']=2016 if after else 1990
        out['h']=h
        out['part']=part
        tables.append(out.rename_axis('group').reset_index())
    return pd.concat(tables,ignore_index=True)


def state_buckets(pre,meta):
    masks={}
    for k,v in pre.items():
        before=v.shift(1)
        for col,th in THRESH.items():
            if col in ['net','pctile','change'] and k!='10y':
                continue
            if col in ['y2w','y2m'] and k!='wti':
                continue
            masks[f'{k} {col}>{th}']=meta.episode & before[col].gt(th)
            masks[f'{k} {col}<={th}']=meta.episode & before[col].le(th)
    return pd.DataFrame(masks)


def lead_scan(x,sd,metas):
    """Which series first moved half its own historical 60d SD?

    Equal observations across all seven series, split at each calendar turn.
    Simultaneous daily hits are co-leaders. No intraday timing claim.
    """
    dates=x.index
    arr=x.to_numpy()
    scale=sd.to_numpy()
    detailed=[]
    summary=[]
    for stage,left,right in [('formation',-60,0),('after20',0,20),('after60',0,60)]:
        groups={}
        for t in np.flatnonzero((dates>=FIRST)&(np.arange(len(x))+right<len(x))):
            for part,a,b in leg_ranges(dates,t+left,t+right):
                if b>a:
                    groups.setdefault(part,[]).append((t,a,b))
        for part,tuples in groups.items():
            records=[]
            for t,a,b in tuples:
                if not np.isfinite(scale[a,:]).all() or not np.isfinite(arr[a:b+1,:]).all():
                    continue
                dif=arr[a+1:b+1,:]-arr[a,:]
                hit=np.abs(dif)>=.5*scale[a,:]
                first=np.where(hit.any(axis=0),hit.argmax(axis=0)+1,np.nan)
                records.append([t,a,b,*first])
            if not records:
                continue
            panel0=pd.DataFrame(records,columns=['t','a','b',*FIELDS])
            panel0['stage']=stage
            panel0['part']=part
            panel0['date']=dates[panel0.t]
            panel0['start']=dates[panel0.a]
            panel0['end']=dates[panel0.b]
            for leg,m in metas.items():
                frame=panel0.loc[panel0.date.isin(m.index[m.gap.notna()])].copy()
                isep=frame.date.isin(m.index[m.episode])
                first=frame[FIELDS].min(axis=1)
                frame['leg']=leg
                detailed.append(frame.loc[isep].drop(columns=['t','a','b']))
                for key in FIELDS:
                    leaders=frame[key].eq(first)
                    summary.append(dict(leg=leg,stage=stage,part=part,asset=key,
                        n=int(isep.sum()),leaders=int(leaders[isep].sum()),lead_share=leaders[isep].mean(),
                        base_n=len(frame),base_leaders=int(leaders.sum()),base_share=leaders.mean(),
                        touched=frame.loc[isep,key].count(),base_touched=frame[key].count(),
                        median_day_if_touched=frame.loc[isep,key].median() if frame.loc[isep,key].notna().any() else np.nan,
                        base_median_day_if_touched=frame[key].median() if frame[key].notna().any() else np.nan,
                        flag='THIN' if 0<isep.sum()<=10 else ''))
    export(pd.concat(detailed,ignore_index=True),'leaders_by_date')
    out=pd.DataFrame(summary)
    export(out,'leaders')
    return out


def formation_legs(x,p,m,leg):
    """Show the year-end split of every formation move and pre-event run-up."""
    records=[]
    x=x.assign(spx=p.spx,curve=p['10y']-p['2y'])
    for t in np.flatnonzero(m.episode | (m.index==CUT)):
        for field,left,right in [('formation',t-60,t),('proxy',t-5,t),('slope',t-63,t),
                                 ('week_pre',t-6,t-1),('month_pre',t-22,t-1)]:
            for part,a,b in leg_ranges(x.index,left,right):
                delta=(x.iloc[b]-x.iloc[a]).where(x.iloc[a:b+1].notna().all())
                records.append(dict(leg=leg,date=x.index[t],measure=field,part=part,
                    start=x.index[a],end=x.index[b],sessions=b-a,**delta.to_dict()))
    return pd.DataFrame(records)


def nearest_rows(states,m,q,leg):
    """Match today's close to prior pre-episode closes, with completed outcomes."""
    out=[]
    complete=q.loc[(q.h==60)&q['part'].isin(['from_turn','same']) & q.episode]
    for key,values in states.items():
        prior=values.shift(1)
        for label,asof in [('today',CUT), ('last_trigger_pre',m.index[m.episode][-1]-pd.Timedelta(days=1))]:
            anchor=values.loc[:asof].index[-1]
            candidates=complete.loc[complete.end.le(anchor),'date']
            y=nearest(prior.loc[candidates],values.loc[anchor]).copy()
            y['pre']=m.index.to_series().shift(1).reindex(y.index)
            y['rank']=np.arange(len(y))+1
            y.index.name='date'
            records=q.loc[q.date.isin(y.index)].merge(y.reset_index(),on='date',validate='m:1')
            records['asset']=key
            records['leg']=leg
            records['target']=label
            records['as_of']=anchor
            out.append(records.sort_values(['rank','h','start']))
    return pd.concat(out,ignore_index=True)


def decomposition(p,sd,z,m):
    t=m.index[m.episode][-1]
    n=p.index.get_loc(t)
    today=p.index.get_loc(CUT)
    assert today-n==12 and t.year==CUT.year
    d=pd.DataFrame(index=p.index[n:])
    d['wti_usd']=p.wti
    d['nominal_bp']=p['10y']
    d['rolling_gap']=m.gap
    d['oil_change']=(p.wti-p.wti[t])/sd.wti[t]
    d['yield_change']=-(p['10y']-p['10y'][t])/sd['10y'][t]
    d['fixed_gap']=m.gap[t]+d.oil_change+d.yield_change
    d['anchor_date']=p.index.to_series().shift(60)
    d['oil_anchor_usd']=p.wti.shift(60)
    d['yield_anchor_bp']=p['10y'].shift(60)
    d['roll_effect']=-(d.oil_anchor_usd-d.oil_anchor_usd[t])/sd.wti[t]+(d.yield_anchor_bp-d.yield_anchor_bp[t])/sd['10y'][t]
    d['recentering_and_scale']=d.rolling_gap-d.fixed_gap-d.roll_effect
    export(d.rename_axis('date').reset_index(),'december')
    return d


def build():
    p=inputs()
    x,move,sd,z=formation(p)
    metas={k:meta_for(p,z,k) for k in ['10y','be']}
    stats=[]
    paths=[]
    cases=[]
    near=[]
    form=[]
    for leg,m in metas.items():
        q=outcomes(x,sd,m,leg)
        pre=pre_states(p,leg)
        b=pd.concat([current_buckets(m),state_buckets(pre,m)],axis=1)
        odds=pd.concat([summarize(q,b,leg,after=a) for a in [False,True]])
        stats.append(odds)
        paths.append(q.loc[q.episode].assign(leg=leg))
        cases.append(pd.concat([m, z.add_prefix('z_'), sd.add_prefix('sd_'),
            *[v.shift(1).add_prefix(k+'_pre_') for k,v in pre.items()]],axis=1)
            .loc[m.episode | (m.index==CUT)].assign(leg=leg))
        near.append(nearest_rows(pre,m,q,leg))
        form.append(formation_legs(x,p,m,leg))
    events=pd.concat(cases,ignore_index=True)
    results=pd.concat(stats,ignore_index=True)
    # Keep zero denominators in the same-year tables to make absent splits visible.
    results=results.loc[results.n.gt(0)|results.part.eq('same')|results.group.isin(current_buckets(metas['10y']).columns[:13])].copy()
    results.loc[results.h.eq(0),'hits']=np.nan
    export(events,'episodes')
    export(pd.concat(paths,ignore_index=True),'paths')
    export(pd.concat(form,ignore_index=True),'formation')
    nbs=pd.concat(near,ignore_index=True)
    export(nbs,'nearest')
    # Keep narrow summary files. Tables retain the full two sets of base rates.
    cols=['leg','since','group','h','part','n','hits','close','base_n','base_close','wide_n','wide_close',
          'oil_won','base_oil_won','wide_oil_won','rate_won','base_rate_won','wide_rate_won',
          'half','base_half','wide_half','flag','dates_if_thin','directional_tail_vs_base','directional_tail_vs_wide']
    export(results.loc[results.h.isin([20,60]),cols],'odds')
    cols=['leg','since','group','h','part','price_n','base_price_n','wide_price_n',
          'oil_up','base_oil_up','wide_oil_up','rate_up','base_rate_up','wide_rate_up',
          'oil_mean_usd','base_oil_mean_usd','rate_mean_bp','base_rate_mean_bp','flag']
    export(results.loc[results.h.le(2),cols],'short')
    cols=['leg','since','group','h','part','optical_n','optical_count','optical','base_optical','wide_optical']
    export(results.loc[(results.h==12)&results.group.isin(['episodes','all dates','all wide dates']),cols],'optical')
    leaders=lead_scan(x,sd,metas)
    d=decomposition(p,sd,z,metas['10y'])
    assert not nbs.groupby(['asset','leg','target']).date.nunique().ne(5).any()
    assert (events.loc[events.episode,'gap'].abs()>=LIMIT).all()
    assert d.iloc[-1].fixed_gap<d.iloc[0].fixed_gap and d.iloc[-1].rolling_gap>d.iloc[0].rolling_gap
    print('Episodes',events[events.episode].groupby('leg').size().to_dict())
    print(results.loc[results.group.eq('episodes') & results.h.eq(12) & results.part.eq('same'),
              ['leg','since','optical_n','optical_count','base_optical','wide_optical']])
    assert results.loc[(results.group=='episodes')&(results.h==12)&(results.since==1990)&
                       (results.leg=='10y')&(results.part=='same'),'optical_count'].item()==1
    return p,events,results,nbs,leaders,d


if __name__=='__main__':
    from t04_chart import chart
    build()
    chart()
