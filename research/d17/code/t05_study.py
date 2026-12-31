"""D17 §5 | Run in research/d17. No forward market information after 30 Dec 2026."""
from __future__ import annotations
import exchange_calendars as xc
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from t05_signals import C, END, AUDIT, LINK, REG, RULES, H, write, form, rule_frame, frame, clock, calendar_frame

ERAS=('all','pre2010','post2009')
SPLITS={'trend':('AA','AB','BA','BB'),'w5':('up','down'),'w21':('up','down'),
        'vix_now':('high','low','unknown'),'vix_prior':('high','low','unknown'),
        'fed':('raising','other','unknown')}
SIGNALS=('primary','first_low','cross_low','early0')
MEASURES=('spx_up','vix_up','rv_under')
FIELDS=('n','spx_up','vix_up','rv_under','spx_up_pct','vix_up_pct','rv_under_pct',
        'spx_median_pct','vix_delta_median','rv_minus_vix_median')
ALL_FIELDS=(*FIELDS,'rv_median','vix_start_median','spx_close_median_pct','spx_mean_pct',
            'rv_minus_vix_mean','variance_gap_mean','vix_delta_mean')
CLOCK={'5':'next SPX open to T+5 close','10':'next SPX open to T+10 close',
       '21':'next SPX open to T+21 close','63':'next SPX open to T+63 close',
       '30cal':'next SPX open to last close through T+30 calendar days',
       '21delay':'T+1 close to T+22 close, 21 sessions'}

def horizons(x):
    planned=xc.get_calendar('XNYS',start='2026-12-15',end='2027-05-31').sessions
    calendar=x.index.append(planned[planned>END])
    assert calendar.is_unique and calendar.is_monotonic_increasing
    pos=np.arange(len(x))
    for h in H:
        origin=pos+int(h=='21delay')
        if h=='30cal':
            out=calendar.searchsorted(x.index+pd.Timedelta(days=30),side='right')-1
        elif h=='21delay':
            out=origin+21
        else:
            out=pos+int(h)
        yield h,calendar,origin,out

def sliced(x,cal,h,idx,start,out,entry_open,leg):
    """Return one observation per interval. Full and split legs share calendar indices."""
    assert (out>=start).all()
    back=pd.DataFrame(index=cal)
    back['spx']=x.spx
    back['vix']=x.vix
    back['open']=x.open
    s=back.spx.to_numpy()
    v=back.vix.to_numpy()
    o=back.open.to_numpy()
    # Assert complete historical paths up front. Beyond cutoff stays unmarked.
    assert x.spx.gt(0).all() and x.vix.gt(0).all() and x.open.gt(0).all()
    qv=np.r_[0.,np.cumsum(np.diff(np.log(s))**2)]
    valid=(out<len(x)) & (out>start)
    op=np.broadcast_to(entry_open,out.shape) & (out>start)
    entry=start+op.astype(int)
    px=np.where(op,o[entry],s[start])
    N=out-start
    # Keep zero first legs for a year-end signal. Neither a return nor a variance bet on that leg.
    start_v=v[start]
    delta=v[out]-start_v
    rv=100*np.sqrt(252*(qv[out]-qv[start])/np.where(N>0,N,np.nan))
    r=100*(s[out]/px-1)
    vec=pd.DataFrame(dict(date=cal[idx],h=h,leg=leg,vol_start=cal[start],
                          spx_start=cal[entry],spx_entry=np.where(op,'open','close'),
                          end=cal[out],sessions=N,
                          status=np.where(N==0,'zero',np.where(valid,'complete','pending')),
                          spx_entry_px=px,spx_end_px=s[out],spx_pct=r,
                          spx_close_pct=100*(s[out]/s[start]-1),
                          vix_start=start_v,vix_end=v[out],vix_delta=delta,rv=rv,
                          rv_minus_vix=rv-start_v,variance_gap=rv**2-start_v**2))
    if h=='30cal':
        # Additional clock diagnostic. Each year-leg variance contribution uses the same 30-day denominator.
        # Their sum is the full fixed-clock annualised variance. Never add the square roots.
        vec['calendar_variance_piece']=1e4*(365/30)*(qv[out]-qv[start])
        if leg=='full':
            vec['calendar_rv']=np.sqrt(vec.calendar_variance_piece)
            vec['calendar_gap']=vec.calendar_rv-start_v
    for name,a in [('spx_up',r>0),('vix_up',delta>0),('rv_under',rv<start_v)]:
        vec[name]=np.where(valid,a.astype(int),np.nan)
    return vec

def returns(x):
    panel={}
    legs=[]
    idx=np.arange(len(x))
    for h,cal,start,out in horizons(x):
        panel[h]=sliced(x,cal,h,idx,start,out,h!='21delay','full').set_index('date',drop=False)
        turn=pd.Series(np.arange(len(cal)),index=cal.year).groupby(level=0).max().loc[cal[start].year].to_numpy()
        crosses=turn<out
        for lo,hi,op,label in [(start,turn,h!='21delay','to_Dec'),(turn,out,False,'from_Dec')]:
            # A signal at the December close has its first actual entry in January.
            fill=(turn[crosses]==start[crosses]) & (h!='21delay') if label=='from_Dec' else op
            legs.append(sliced(x,cal,h,idx[crosses],lo[crosses],hi[crosses],fill,label))
    return panel,pd.concat(legs,ignore_index=True)

def arr(y):
    cols=('spx_pct','spx_close_pct','vix_start','vix_delta','rv','rv_minus_vix',
             'variance_gap',*MEASURES)
    if 'calendar_gap' in y:
        cols+=('calendar_gap',)
    return {k:y[k].to_numpy(dtype=float) for k in cols}

def metrics(raw,mask,full):
    z={k:r[mask] for k,r in raw.items()}
    n=len(z['spx_pct'])
    if n==0:
        return {k:0 if k in ('n',*MEASURES) else np.nan for k in (ALL_FIELDS if full else FIELDS)}
    out={'n':n}
    for name in MEASURES:
        out[name]=int(z[name].sum())
        out[name+'_pct']=100*out[name]/n
    out.update(spx_median_pct=np.median(z['spx_pct']),vix_delta_median=np.median(z['vix_delta']),
               rv_minus_vix_median=np.median(z['rv_minus_vix']))
    if full:
        if 'calendar_gap' in z:
            out.update(calendar_gap_median=np.median(z['calendar_gap']),
                       calendar_under_count=int((z['calendar_gap']<0).sum()))
        out.update(rv_median=np.median(z['rv']),vix_start_median=np.median(z['vix_start']),
                   spx_close_median_pct=np.median(z['spx_close_pct']),
                   spx_mean_pct=z['spx_pct'].mean(),rv_minus_vix_mean=z['rv_minus_vix'].mean(),
                   variance_gap_mean=z['variance_gap'].mean(),vix_delta_mean=z['vix_delta'].mean())
    return out

def compare(raw,a,b,full=False):
    assert not (a&~b).any()
    event=metrics(raw,a,full)
    base=metrics(raw,b,full)
    d=dict(event,**{'base_'+k:v for k,v in base.items()})
    return d

def era_mask(x,era):
    return np.ones(len(x),dtype=bool) if era=='all' else x.era.eq(era).to_numpy()

def layer_masks(z):
    """All comparisons use the same confirmation on both sides."""
    cols=(*LINK,*REG,'linked','regime')
    yield 'base','eligible','all',np.ones(len(z),dtype=bool)
    for name in cols:
        typ='linked' if name in LINK else ('regime' if name in REG else 'majority')
        for level in ('yes','no','unknown'):
            yield typ,name,level,z[name].eq(level).to_numpy()
    for label in ('linked','regime'):
        known=z[label].ne('unknown')
        for k in range(6):
            yield 'score',label+'_yes',str(k),(known & z[label+'_yes'].eq(k)).to_numpy()
    # Conditional on full data, then addition of each majority.
    complete=z.linked.ne('unknown')&z.regime.ne('unknown')
    a=z.linked.eq('yes')
    b=z.regime.eq('yes')
    for name,select in [('complete',complete),('linked',complete&a),
                        ('linked_then_regime',complete&a&b),('linked_then_weak_regime',complete&a&~b),
                        ('no_linked_then_regime',complete&~a&b),('neither',complete&~a&~b)]:
        yield 'joint',name,'all',select.to_numpy()

def add_chance(frames):
    # Exact Fisher-style hypergeometric label probability. Count every estimable cell,
    # including duplicate panels, to prevent a screen from overstating the evidence.
    m={k:pd.DataFrame(rows) for k,rows in frames.items()}
    tot=sum(int(((df.n>0)&(df.n<df.base_n)).sum()) for df in m.values())*len(MEASURES)
    for name,df in m.items():
        ok=(df.n>0)&(df.n<df.base_n)
        for field in MEASURES:
            f=df.loc[ok]
            rv=hypergeom(f.base_n.to_numpy(),f['base_'+field].to_numpy(),f.n.to_numpy())
            v=f[field].to_numpy()
            # Doubled smaller tail, including the observed count.
            p=np.minimum(1,2*np.minimum(rv.cdf(v),rv.sf(v-1)))
            df.loc[ok,field+'_p']=p
            df.loc[ok,field+'_adj']=np.minimum(1,p*tot)
        df['screen_tests']=tot
        df['support']=np.where(df.n.eq(0),'none',np.where(df.n.lt(10),'THIN','scan'))
        write(df,name)
    print('Adjusted comparisons',tot)

def within_cycle(y,z,selected,base):
    """One uniformly sampled post-low date per event cycle. Poisson-binomial tails."""
    result={'cycles':int(selected.sum())}
    for field in MEASURES:
        counts=y[field].to_numpy()[selected]
        if len(counts)==0:
            continue
        probs=[]
        for d in z.loc[selected,'cycle']:
            use=base & z.cycle.eq(d).to_numpy()
            probs.append(y[field].to_numpy()[use].mean())
        pmf=np.array([1.])
        for p in probs:
            pmf=np.convolve(pmf,[1-p,p])
        wins=int(counts.sum())
        result.update({field+'_wins':wins,field+'_observed_pct':100*counts.mean(),
                       field+'_cycle_base_pct':100*np.mean(probs),
                       field+'_two_tail_p':min(1.,2*min(sum(pmf[:wins+1]),sum(pmf[wins:])))})
    return result

def main():
    x=form()
    panels,leg=returns(x)
    rules={r:rule_frame(x,r) for r in RULES}
    for rule,z in rules.items():
        for f in (*SIGNALS,'below'):
            x[rule+'_'+f]=z[f]
    # Literal calendar check added after the trading-year screen. Hold dates fixed if
    # and only if every trigger is the same. Otherwise all outcomes must be rebuilt.
    literal=clock(*calendar_frame(frame()))
    other={r:rule_frame(literal,r) for r in RULES}
    saved=[]
    for r,v in other.items():
        assert v.index[v.primary].equals(x.index[x[r+'_primary']])
        saved.append(v.loc[v.primary,['rule','date','cycle','peak_date','peak_spx','low_date','low_spx',
                                      'low_dd','age','vix','cut','med']])
    write(pd.concat(saved),'calendar_check')
    case=x[[r+'_'+f for r in RULES for f in SIGNALS]].any(axis=1)
    # The close of the candidate low itself is in the funnel, even if immediately superseded.
    write(x[x.age.between(0,10)],'candidates')
    write(x.loc[x.index.intersection(AUDIT)],'monitor')
    draft=pd.concat([z.loc[z[list(SIGNALS)].any(axis=1)] for z in rules.values()]).sort_index()
    write(draft,'cases')
    cycle=[]
    for key,g in x[x.age.between(0,10)].groupby('cycle'):
        row=dict(cycle=key,fresh_lows=int(g.age.eq(0).sum()),latest_low=g.low_date.iloc[-1],
                 candidate_dates=int(g.eligible.sum()),last_in_grid=g.index[-1])
        for r in RULES:
            d=g[g[r+'_primary']]
            row[r+'_first']=d.index[0] if len(d) else pd.NaT
            row[r+'_triggered_lows']=int(g[r+'_first_low'].sum())
        cycle.append(row)
    write(pd.DataFrame(cycle),'cycles')
    d=np.where(case & (x.index>=pd.Timestamp('2026-12-01')))[0]
    live=sliced(x,x.index,'through_cut',d,d,np.full(len(d),len(x)-1),True,'through_cut')
    write(live,'live')
    kw=['date','low_date','cycle','eligible',*[r+'_'+f for r in RULES for f in SIGNALS]]
    windows=pd.concat([p.loc[case] for p in panels.values()],ignore_index=True)
    write(windows.merge(x[kw].reset_index(drop=True),on='date',how='left',validate='many_to_one'),'windows')
    write(leg.merge(x[kw].reset_index(drop=True),on='date',how='left',validate='many_to_one'),'legs')
    out={name:[] for name in ('summary','splits','layers','turns','alternatives')}
    cycles=[]
    for rule,z in rules.items():
        primary=z.primary.to_numpy()
        eligible=z.eligible.to_numpy()
        known=z.known.to_numpy()
        below=z.below.to_numpy()
        cuts=list(layer_masks(z))
        for h,y in panels.items():
            raw=arr(y)
            finished=y.status.eq('complete').to_numpy()
            for era in ERAS:
                common=era_mask(z,era)&finished&known
                fields=dict(rule=rule,era=era,h=h,window=CLOCK[h])
                event=primary&common
                for fac,pool in [('all',common),('post_low',common&eligible),('below',common&below)]:
                    out['summary'].append(dict(fields,base=fac,**compare(raw,event,pool,True)))
                v=other[rule]
                pool=era_mask(v,era)&finished&v.known.to_numpy()&v.eligible.to_numpy()
                out['alternatives'].append(dict(fields,case_rule='calendar12',base='post_low_calendar12',
                                                 **compare(raw,pool&v.primary.to_numpy(),pool,True)))
                for sig in SIGNALS[1:]:
                    pool=common&(z.age.between(0,10).to_numpy() if sig=='early0' else eligible)
                    out['alternatives'].append(dict(fields,case_rule=sig,base='post_low_including0' if sig=='early0' else 'post_low',
                                                     **compare(raw,pool&z[sig].to_numpy(),pool,True)))
                for axis,values in SPLITS.items():
                    for val in values:
                        pool=common&z[axis].eq(val).to_numpy()
                        out['splits'].append(dict(fields,axis=axis,bucket=val,base='all_in_bucket',
                                                  **compare(raw,pool&primary,pool)))
                for typ,key,level,filt in cuts:
                    pool=common&eligible&filt
                    out['layers'].append(dict(fields,layer=typ,flag=key,bucket=level,base='post_low_in_bucket',
                                              **compare(raw,pool&primary,pool)))
                cycles.append(dict(fields,**within_cycle(y,z,event,common&eligible)))
            for ls,label in leg.loc[leg.h.eq(h)].groupby('leg'):
                r=label.set_index('date',drop=False).reindex(z.index)
                sample=r.status.eq('complete').to_numpy()
                vals=arr(r)
                for era in ERAS:
                    b=era_mask(z,era)&known&sample
                    out['turns'].append(dict(rule=rule,era=era,h=h,window=CLOCK[h],leg=ls,
                                             base='all_crossing',**compare(vals,b&primary,b,True)))
    add_chance(out)
    zz=pd.DataFrame(cycles)
    for key in MEASURES:
        zz[key+'_conservative_adj']=(zz[key+'_two_tail_p']*len(zz)*3).clip(upper=1)
    write(zz,'within_cycle')
    print(draft[['rule','cycle','low_date','age','vix','cut','primary']].to_string(index=False))

if __name__=='__main__':
    main()
