"""C45 descriptive event study. No price conditions can change a macro call.

Run without arguments to replay the checked-in changes. Use --bars only after
market_sources.py and the main study have built their inputs.
"""
from __future__ import annotations

import argparse
from functools import lru_cache

import numpy as np
import pandas as pd

from design import ZONE, I, T, save
from market_extra import companion_dates, extra

MIN = pd.Timedelta(minutes=1)
DAY = 1440*MIN
CUT = pd.Timestamp('2026-12-25T00:00Z')
EUR = ('es','fr','de','ea','ec')
KEY = ['release','period','time_utc']
GROUP = ['release','asset','horizon','unit']
HORIZONS = ('30m','60m','close','daily','ECB fix','DE midday','Spain reference','DE curve','FR TEC','CN curve','ID curve')
LOCAL = {**dict.fromkeys(EUR,'EUR'), 'kr':'KRW','cn':'CNH','id':'IDR','ph':'PHP','th':'THB',
         'jp':'JPY','ca':'CAD','ch':'CHF','au':'AUD'}


def table(name):
    return T/f'market_{name}.csv'


def utc(col):
    return pd.to_datetime(col,utc=True,format='mixed')


def inputs():
    e=pd.read_csv(I/'events.csv')
    e.time_utc=utc(e.time_utc)
    e=e[e.actual.notna() & e.time_utc.lt(CUT)].copy()
    e=e.loc[[r.time_utc.tz_convert(ZONE[r.release]).year>=2010 for r in e.itertuples()]]
    assert not e.duplicated(KEY).any()
    p=pd.read_csv(T/'packets.csv')
    for col in ('time_utc','states_utc','first_state_utc','leaders_utc'):
        p[col]=utc(p[col])
    e=e.merge(p[KEY+['unanimous3','all_annual','states_utc','first_state_utc','nfp','state_estimate','leaders_utc']],
              on=KEY,how='left',validate='one_to_one')
    w=pd.read_csv(T/'panel.csv')
    w=w[(w.run=='all') & w.benchmark.eq('consensus') & w.surprise.notna()].copy()
    w.time_utc=utc(w.time_utc)
    w.last_input_utc=utc(w.last_input_utc)
    w=w.merge(e[KEY],on=KEY,how='inner',validate='many_to_one')
    assert not w.duplicated(KEY+['model']).any()
    assert w.lean.isin([-1,0,1]).all()
    assert (w.last_input_utc.isna() | (w.last_input_utc<w.time_utc)).all()
    return e,w


@lru_cache(None)
def end_time(t,zone,hm):
    local=t.tz_convert(zone)
    day=local.tz_localize(None).normalize()
    hour,minute=map(int,hm.split(':'))
    cut=day+MIN*(60*hour+minute)
    if local.tz_localize(None)>=cut:
        cut+=DAY
    return cut.tz_localize(zone).tz_convert('UTC')


@lru_cache(None)
def short_drift(start,end,zone):
    if pd.isna(start) or not start<end:
        return False
    a,b=[v.tz_convert(zone).date() for v in (start,end)]
    return (b-a).days<=4 and np.busday_count(a,b)<=1


def exact(src,start,end,continuous=True):
    """Never move endpoints or assume an inactive price. Exclude rolls."""
    if pd.isna(start) or pd.isna(end) or not start<end:
        return np.nan
    p=src.p
    try:
        i=p.index.get_loc(start)
        j=p.index.get_loc(end)
    except KeyError:
        return np.nan
    if continuous and (j-i)*src.width*MIN!=end-start:
        return np.nan
    if src.contract is not None:
        contracts=src.contract.to_numpy(copy=False)[i:j+1]
        if (contracts!=contracts[0]).any():
            return np.nan
    return p.iat[j]-p.iat[i]


def observe(src,t,zone):
    """Observed intervals with a single common start and independent ends."""
    if src.width:
        if t not in src.p.index:
            return None
        x={'start':t,'pre60':exact(src,t-60*MIN,t)}
        for m in [30,60]:
            x[f'{m}m']=exact(src,t,t+m*MIN)
        if src.close:
            stop=end_time(t,*src.close)
            if stop-t<=DAY and stop in src.p.index:
                x.update(end=stop,close=exact(src,t,stop,False))
    else:
        i=src.p.index.searchsorted(t)
        if i<1 or i>=len(src.p):
            return None
        start,end=src.p.index[i-1:i+1]
        if not start<t<end or not short_drift(t,end,zone):
            return None
        if not short_drift(start,end,src.close[0]):
            return None
        x={'start':start,'end':end,src.tag:src.p.iat[i] if src.direct else exact(src,start,end,False)}
    return x if any(np.isfinite(x.get(h,np.nan)) for h in HORIZONS) else None


def controls(src,t,zone,banned,clocks,event):
    """First earlier non-overlapping valid date at the same local wall time."""
    local=t.tz_convert(zone).tz_localize(None)
    result={}
    needed={h for h in HORIZONS if np.isfinite(event.get(h,np.nan))}
    for days in range(1,8):
        d=local-days*DAY
        if d.date() in banned or d.dayofweek>=5:
            continue
        stamp=d.tz_localize(zone,ambiguous='NaT',nonexistent='NaT')
        if pd.isna(stamp):
            continue
        anchor=stamp.tz_convert('UTC')
        q=observe(src,anchor,zone)
        if not q:
            continue
        for h in list(needed):
            if not np.isfinite(q.get(h,np.nan)):
                continue
            end=anchor+int(h[:-1])*MIN if h in ('30m','60m') else q['end']
            if end>event['start']:
                continue
            j=clocks.searchsorted(q['start'])
            if j<len(clocks) and clocks[j]<end:
                continue
            result[h]=(q['start'],end,q[h])
            needed.remove(h)
        if not needed:
            break
    return result


def full_pre(src,u,stop):
    """Additional long drift ending strictly before any release reaction.

    Intraday uses the last completed grid at or before the input.
    Daily uses the first close on or after it and the last prior close.
    Never combine two contracts or compound implied yield changes.
    """
    if src.direct or u>=stop:
        return None
    if src.width:
        # A CFD may rebase to a new underlying contract over long spans.
        if src.asset=='Bund CFD' and not short_drift(u,stop,'Europe/Berlin'):
            return None
        start=u.floor(f'{src.width}min')
        kind='bar' if start==u else 'prior bar'
    else:
        i=src.p.index.searchsorted(u)
        if i>=len(src.p):
            return None
        start=src.p.index[i]
        if start!=u and not short_drift(u,start,src.close[0]):
            return None
        kind='daily'
    value=exact(src,start,stop,False)
    if np.isfinite(value):
        return dict(start=start,end=stop,kind=kind,change=value)
    return None


def market_ledgers(e,w):
    from market_tapes import load_tapes
    tapes=load_tapes()
    quotes,drifts,states,full=[],[],[],[]
    active=w[w.lean.ne(0) & w.last_input_utc.notna()]
    anchors=active.groupby(KEY).last_input_utc.unique().to_dict()
    for code,g in e.groupby('release'):
        zone=ZONE[code]
        related=e[e.release.isin(EUR if code in EUR else [code])]
        times=pd.DatetimeIndex(related.time_utc).unique().sort_values()
        banned=set(times.tz_convert(zone).date)
        for row in g.itertuples():
            t=row.time_utc
            key=dict(release=code,period=row.period,time_utc=t)
            for src in tapes:
                if code not in src.releases or (src.width and row.market_ok!=1):
                    continue
                item=dict(**key,asset=src.asset,unit=src.unit,source=src.source)
                if code=='de' and src.width and src.asset in ('FGBL','FGBS','Bund CFD','EUR','EUR peers'):
                    b=row.states_utc
                    a=row.first_state_utc
                    if pd.notna(b) and pd.notna(a) and a<=b<t and short_drift(a,t,zone):
                        q=dict(**item,first_utc=a,batch_utc=b)
                        for label,u in [('first',a),('batch',b),('national',t)]:
                            for m in [30,60]:
                                if label=='national' or u+m*MIN<=t:
                                    q[f'{label}_{m}']=exact(src,u,u+m*MIN)
                        q['batch_to_pre']=exact(src,b,t)
                        q['first_to_pre']=exact(src,a,t)
                        if any(np.isfinite(q.get(k,np.nan)) for k in ['batch_30','batch_60','batch_to_pre']):
                            states.append(q)
                # A late PH sentinel means "known on the day" rather than
                # a 23:59 publication. Keep only the daily release-date mark.
                date_only=(row.market_ok!=1 and t.tz_convert(zone).strftime('%H:%M')=='23:59')
                stamp=t.tz_convert(zone).normalize().tz_convert('UTC') if date_only else t
                obs=observe(src,stamp,zone)
                if obs is None:
                    continue
                if date_only and obs['end'].tz_convert(zone).date()!=t.tz_convert(zone).date():
                    continue
                ctrl=controls(src,stamp,zone,banned,times,obs)
                for h in HORIZONS:
                    move=obs.get(h,np.nan)
                    if not np.isfinite(move):
                        continue
                    end=t+int(h[:-1])*MIN if h in ('30m','60m') else obs['end']
                    a,b,c=ctrl.get(h,(pd.NaT,pd.NaT,np.nan))
                    quotes.append(dict(**item,horizon=h,date_only=int(date_only),start=obs['start'],end=end,change=move,
                                       pre60=obs.get('pre60',np.nan),ordinary=c,control_start=a,control_end=b))
                stamps=set(anchors.get((code,row.period,t),[]))
                if pd.notna(row.leaders_utc):
                    stamps.add(row.leaders_utc)
                for u in sorted(stamps):
                    if src.width and short_drift(u,t,zone):
                        drift=exact(src,u,t,False)
                        if np.isfinite(drift):
                            drifts.append(dict(**item,last_input_utc=u,change=drift))
                    extra=full_pre(src,u,obs['start'])
                    if extra is not None:
                        full.append(dict(release=code,period=row.period,asset=src.asset,
                                         source=src.source,last_input_utc=u,**extra))
    windows=pd.DataFrame(quotes)
    # Prefer the shortest complete grid. No across-feed splice, no duplicate intervals.
    windows=windows.drop_duplicates(KEY+['asset','horizon'])
    save(windows.sort_values(KEY+['asset','horizon']),table('events'))
    save(pd.DataFrame(drifts).sort_values(KEY+['asset','last_input_utc','source']),table('drift'))
    save(pd.DataFrame(states).sort_values(['period','asset']),table('states'))
    save(pd.DataFrame(full).sort_values(['release','period','asset','source','last_input_utc']),table('full_drift'))


def load(e,w):
    d=pd.read_csv(table('events'))
    for field in ('time_utc','start','end','control_start','control_end'):
        d[field]=utc(d[field])
    precise=d.date_only.eq(0)
    assert (d.start<=d.time_utc).all() and (d.end>d.start).all()
    assert (d.end[precise]>d.time_utc[precise]).all()
    assert all(r.end.tz_convert(ZONE[r.release]).date()==r.time_utc.tz_convert(ZONE[r.release]).date()
               for r in d[~precise].itertuples())
    assert (d.end<CUT).all() and d.change.notna().all()
    assert ((d.control_end<=d.start)|d.ordinary.isna()).all()
    assert not d.duplicated(KEY+['asset','horizon']).any()
    d=d.merge(e.rename(columns={'source':'event_source'}),on=KEY,validate='many_to_one',how='left')
    assert d.actual.notna().all()
    for m in (30,60):
        z=d[d.horizon==f'{m}m']
        assert (z.end-z.time_utc==m*MIN).all() and z.market_ok.eq(1).all()
    assert d[d.horizon=='close'].market_ok.eq(1).all()
    d['polarity']=np.where(d.unit=='price bp',-1,1)
    d['surprise']=(d.actual-d.consensus).round(10)
    d['sign']=np.sign(d.surprise)
    d['sgt']=d.time_utc.dt.tz_convert('Asia/Singapore').dt.strftime('%Y-%m-%d')
    drift=pd.read_csv(table('drift')).rename(columns={'change':'pre'})
    for field in ['time_utc','last_input_utc']:
        drift[field]=utc(drift[field])
    assert all(short_drift(r.last_input_utc,r.time_utc,ZONE[r.release]) for r in drift.itertuples())
    y=d.merge(w[KEY+['model','lean','last_input_utc','surprise']],on=KEY,suffixes=('','_w'))
    assert np.allclose(y.surprise,y.surprise_w,atol=1e-7)
    y=y.merge(drift.drop(columns='unit'),on=KEY+['source','asset','last_input_utc'],how='left',validate='many_to_one')
    y['oriented']=y.change*y.lean*y.polarity
    y['pre_signed']=y.pre*y.lean*y.polarity
    y['hour_signed']=y.pre60*y.lean*y.polarity
    y['outcome']=y.sign*y.lean
    return d,y,drift


def stats(z,name):
    v=z.dropna()
    return {name+'_n':len(v),name+'_med':v.median() if len(v) else np.nan,
            name+'_mean':v.mean() if len(v) else np.nan,
            name+'_abs':v.abs().median() if len(v) else np.nan}


def summary(d,y):
    base=[]
    for k,g in d.groupby(GROUP):
        row=dict(zip(GROUP,k))
        q=g[g.surprise.notna()]
        row.update(stats(q.change,'releases'))
        row.update(stats(q.ordinary,'control'))
        row.update(stats(q.change[q.ordinary.notna()],'matched'))
        for name,sgn in [('above',1),('below',-1),('tie',0)]:
            row.update(stats(q.change[q.sign.eq(sgn)],name))
        row.update(stats(g.change,'all_dates'))
        row.update(stats(g.change[g.surprise.isna()],'no_poll'))
        row['first']=g.sgt.min()
        row['last']=g.sgt.max()
        base.append(row)
    save(pd.DataFrame(base),table('summary'))
    rows=[]
    for key,all_dates in y.groupby(GROUP+['model']):
        row=dict(zip(GROUP+['model'],key))
        g=all_dates[all_dates.lean.ne(0)]
        row.update(stats(all_dates.change,'ordinary'))
        row.update(stats(all_dates.ordinary,'non_event'))
        row.update(stats(g.oriented,'calls'))
        row.update(stats(g.pre_signed,'pre'))
        row.update(stats(g.hour_signed,'hour'))
        for label,select in [('right',g.outcome>0),('wrong',g.outcome<0),('tie',g.outcome==0),
                             ('priced',g.pre_signed>0),('unpriced',g.pre_signed<=0),
                             ('hour_aligned',g.hour_signed>0),('hour_other',g.hour_signed<=0)]:
            row.update(stats(g.oriented[select],label))
        for label,sel in [('right',g.outcome>0),('wrong',g.outcome<0)]:
            z=g.loc[sel]
            row.update(stats(z.oriented-z.ordinary*z.lean*z.polarity,label+'_excess'))
            for tag,mask in [('aligned',z.pre_signed>0),('other',z.pre_signed<=0)]:
                row.update(stats(z.oriented[mask],label+'_'+tag))
        row['pre_aligned_n']=int((g.pre_signed>0).sum())
        row['pre_aligned']=row['pre_aligned_n']/row['pre_n'] if row['pre_n'] else np.nan
        row['prior_hour_aligned']=row['hour_aligned_n']/row['hour_n'] if row['hour_n'] else np.nan
        assert row['calls_n']==sum(row[f'{s}_n'] for s in ['right','wrong','tie'])
        assert row['pre_n']==row['priced_n']+row['unpriced_n']
        rows.append(row)
    full=pd.DataFrame(rows)
    save(full,table('leans'))
    chosen=[]
    for (release,model),g in full.groupby(['release','model']):
        expected=LOCAL[release]
        rank={'60m':0,'30m':1,'close':2,'ECB fix':3}
        q=g[(g.asset==expected)&g.horizon.isin(rank)].copy()
        if q.empty:
            continue
        q['order']=q.horizon.map(rank)
        # Coverage-only choice fixed before any outcomes. With no matched
        # calls still display ordinary windows, leaving comparisons null.
        q['missing']=q.calls_n.eq(0)
        chosen.append(q.sort_values(['missing','order']).iloc[0].drop(['missing','order']))
    save(pd.DataFrame(chosen),table('brief'))


def packets(d,y,drift):
    z=d[d.release.isin(['ea','ec']) & d.unanimous3.isin([-1,1])].copy()
    z['last_input_utc']=z.leaders_utc
    z=z.merge(drift.drop(columns='unit'),on=KEY+['asset','source','last_input_utc'],how='left',validate='many_to_one')
    event_fields=KEY+['asset','source','horizon','unit','unanimous3','all_annual','surprise','last_input_utc',
                      'pre','pre60','change','ordinary']
    save(z[event_fields],table('euro_unanimous'))
    for name,subset in [('euro',z),('euro_annual',z[z.all_annual.eq(True)])]:
        results=[]
        for key,g in subset[subset.surprise.notna()].groupby(GROUP+['unanimous3']):
            out=dict(zip(GROUP+['unanimous3'],key))
            out.update(stats(g.change,'raw'))
            out.update(stats(g.pre,'pre'))
            out.update(stats(g.pre60,'pre60'))
            out.update(stats(g.ordinary,'control'))
            out.update(stats(g.change[g.sign==g.unanimous3],'confirmed'))
            out.update(stats(g.change[g.sign!=g.unanimous3],'not_confirmed'))
            out['up_n']=int(g.change.gt(0).sum())
            out['down_n']=int(g.change.lt(0).sum())
            results.append(out)
        save(pd.DataFrame(results),table(name))
    # National and third-state clocks are separate information sets.
    st=pd.read_csv(table('states'))
    st.time_utc=utc(st.time_utc)
    states=y[(y.release=='de')&(y.model=='states')][KEY+['surprise','lean','state_estimate','consensus']]
    st=st.merge(states.drop_duplicates(KEY),on=KEY,how='left',validate='many_to_one')
    st['raw_state_gap']=st.state_estimate-st.consensus
    st['state_side']=np.sign(st.raw_state_gap.round(10))
    save(st,table('state_dates'))
    batches=[]
    for asset,g in st.groupby('asset'):
        pol=-1 if asset in ('FGBL','FGBS','Bund CFD') else 1
        for name,s in [('state_gap',g.state_side),('call',g.lean),('actual',np.sign(g.surprise))]:
            for m in [30,60]:
                marks=[f'batch_{m}',f'national_{m}','batch_to_pre']
                z=g[g[marks].notna().all(axis=1)&s.isin([-1,1])]
                sig=s.loc[z.index]*pol
                out=dict(asset=asset,sign=name,minutes=m,unit=g.unit.iloc[0])
                for col in [f'first_{m}',*marks]:
                    out.update(stats(z[col]*sig,col.split('_')[0] if col!='batch_to_pre' else 'to_pre'))
                out['state_larger_n']=int((z[marks[0]].abs()>z[marks[1]].abs()).sum())
                batches.append(out)
    save(pd.DataFrame(batches),table('state_comparison'))
    ca=d[d.release.eq('ca')&d.surprise.notna()].copy()
    ca['nfp_state']=np.select([ca.nfp.isna(),ca.nfp.eq(0),ca.sign.eq(0),ca.sign.eq(np.sign(ca.nfp))],
                              ['not matched','NFP exact','Canada exact','same sign'],default='opposed')
    save(ca[KEY+['asset','source','horizon','unit','surprise','nfp','nfp_state','change']],table('canada_dates'))
    groups=[]
    for key,g in ca.groupby(GROUP+['nfp_state']):
        out=dict(zip(GROUP+['nfp_state'],key))
        out.update(stats(g.change,'raw'))
        out.update(stats((g.change*g.sign*g.polarity).where(g.sign.ne(0)),'canada_signed'))
        groups.append(out)
    save(pd.DataFrame(groups),table('canada'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bars',action='store_true',help='Rebuild market windows from public sources')
    args=parser.parse_args()
    e,w=inputs()
    if args.bars:
        market_ledgers(e,w)
        companion_dates(e,table('news'))
    d,y,drift=load(e,w)
    summary(d,y)
    packets(d,y,drift)
    extra(e,d,y,GROUP,stats,table)


if __name__=='__main__':
    main()
