"""Mechanical thresholds and matched comparisons. These diagnostics never set a live call."""
import pandas as pd
import numpy as np

from replay import read
from calendar_data import save
from design import CUTOFF, RULES, NY
from evidence import walk,regimes
from run_lean import PERIOD
import lean_engine as eng


def signals():
    events,f,w=read('targets'),read('features'),walk()
    partial=read('gasoline').query('period==@PERIOD').iloc[0]
    gate=w[(w.period==PERIOD)&w.run.eq('all')&w.benchmark.eq('consensus')].set_index(['release','model'])
    rows=[]
    aggregates=[]
    for release,rules in RULES.items():
        t=events[events.release==release].reset_index(drop=True)
        for r in rules:
            if r.kind=='direct':
                continue
            a,c,_=eng._feature_panel(f,t,r,pd.Timestamp(CUTOFF))
            data=a if r.kind=='value' else a-c
            vals=data.iloc[-1]
            state=gate.loc[release,r.name]
            limit=2*state.rule_sd/state.sd
            score=data.apply(eng.z,window=60).iloc[-1]
            identified=score.notna().sum()
            waiting=0
            for name in r.inputs:
                mu=eng.prior(data[name],'mean').iloc[-1]
                width=eng.prior(data[name],'std').iloc[-1]
                delta=limit*width
                lo,hi=mu-delta,mu+delta
                late=name in ('ism_m','ism_s','nfib_plans','gas_sa','ppi_news','cpi_news') and width>0
                waiting+=int(late)
                def last(price):
                    return 4*partial.prior*(1+price/100)/partial.sa_over_nsa_growth-3*partial.average
                rows.append(dict(release=release,model=r.name,field=name,current=vals[name],
                     mean=mu,sd=width,z=score[name],counts_if_released=late,
                     below_if_solo_lt=lo if len(r.inputs)==1 else np.nan,
                     above_if_solo_gt=hi if len(r.inputs)==1 else np.nan,
                     last_week_below_lt=last(lo) if name=='gas_sa' else np.nan,
                     last_week_above_gt=last(hi) if name=='gas_sa' else np.nan))
            n=identified+waiting
            v=score.sum()
            if identified>=r.minimum:
                direction='above' if v>identified*limit else ('below' if v<-identified*limit else 'inside')
            else:
                direction='missing'
            aggregates.append(dict(release=release,model=r.name,known=identified,pending=waiting,
                  minimum=r.minimum,known_sum_z=v,known_mean_z=score.mean(),mean_z_barrier=limit,
                  if_poll_exists=direction,needed_mean_z_above=(n*limit-v)/waiting if waiting else np.nan,
                  needed_mean_z_below=(-n*limit-v)/waiting if waiting else np.nan))
    save(pd.DataFrame(rows),'component_thresholds')
    save(pd.DataFrame(aggregates),'pending_inputs')


def gas_coverage():
    """Audit effects of initialisation on the same unadjusted series, without a new test."""
    t=read('targets').query('release=="headline_m"')
    f=read('features')
    actual=read('eia_history')
    audit=actual.rename(columns={'raw':'actual'})[['period','time_utc','actual']].copy()
    audit['series']='gas_raw'
    audit['consensus']=np.nan
    r=eng.Rule('gas_unadjusted','value',('gas_raw',))
    rows=[]
    for label,h in [('verified',f[f.series.eq('gas_raw')]),('current_file_retrospective',audit)]:
        p,_=eng.walk(t,h,[r],as_of=CUTOFF,zone=NY)
        q=p[p.model.eq(r.name)&p.ready&p.surprise.notna()]
        for part,d in regimes(q):
            if part in ('full','first','second'):
                rows.append(dict(vintage=label,part=part,**eng.metrics(d)))
    save(pd.DataFrame(rows),'gas_coverage')


def paired_models():
    x=walk()
    s=x[(x.benchmark=='consensus')&(x.run=='all')&x.surprise.notna()]
    rows=[]
    for release,rules in RULES.items():
        p=s[s.release.eq(release)&s.model.eq(rules[0].name)]
        q=s[s.release.eq(release)&s.model.eq(rules[0].name+'_day26')]
        a=p[['period','year','time_utc','surprise','lean','ready','correction','raw']].merge(
          q[['period','lean','ready','correction','raw']],on='period',suffixes=('','_early'))
        a=a[a.ready&a.ready_early]
        for part,g in regimes(a):
            b=g[g.lean_early.ne(0)]
            flipped=b[b.lean_early*b.lean<0]
            rows.append(dict(release=release,part=part,matched=len(g),early_calls=len(b),
                  early_right=(b.lean_early*b.surprise>0).sum(),survived=(b.lean*b.lean_early>0).sum(),
                  faded=(b.lean==0).sum(),flipped=len(flipped),early_right_when_flipped=(flipped.lean_early*flipped.surprise>0).sum(),
                  final_n=(g.lean!=0).sum(),final_right=(g.lean*g.surprise>0).sum(),
                  gap_move_median_abs=((g.raw-g.raw_early)*4).abs().median(),
                  mae_early=(g.surprise-g.correction_early).abs().mean(),mae_final=(g.surprise-g.correction).abs().mean(),
                  mae_poll=g.surprise.abs().mean()))
    save(pd.DataFrame(rows),'day26_transition')


def gdp_distortion():
    x=walk()
    d=x[x.benchmark.eq('consensus')&x.model.eq('atlanta')&x.surprise.notna()&x.raw.notna()].copy()
    z=d[d.run.eq('all')][['period','time_utc','surprise','raw','sd','rule_sd','ready','lean','correction']].copy()
    z['gap']=4*z.raw
    z['barrier']=2*z.rule_sd
    z['mae_saved']=z.surprise.abs()-(z.surprise-z.correction).abs()
    e=d[d.run.ne('all')][['period','lean','rule_sd','correction']].rename(columns={'lean':'ex_lean',
                                        'rule_sd':'ex_width','correction':'ex_correction'})
    z=z.merge(e,on='period',how='left')
    z['ex_barrier']=2*z.ex_width
    z['ex_mae_saved']=z.surprise.abs()-(z.surprise-z.ex_correction).abs()
    save(z,'atlanta_gate')


def simultaneous():
    x=walk()
    p=x[x.benchmark.eq('consensus')&x.run.eq('all')&x.model.eq('unbiased')&x.surprise.notna()]
    key=p.pivot(index='time_utc',columns='release',values='surprise')
    q=read('market_events')
    a=read('event_calendar').set_index('time_utc')
    k=key.join(a)
    save(k.reset_index(),'release_packets')
    # Cross-packet attribution. The focal sign is the actual surprise here.
    rows=[]
    for target,other in [('core_m','headline_m'),('headline_m','core_m'),('pce_m','gdp'),('gdp','pce_m')]:
        b=x[x.release.eq(target)&x.model.eq(RULES[target][0].name)&x.run.eq('all')&
            x.benchmark.eq('consensus')&x.lean.ne(0)&x.surprise.notna()].copy()
        b['other']=b.time_utc.map(k[other])
        b['condition']=np.select([b.other.isna(),b.other.eq(0),b.lean*b.other>0],
                             ['no other','other exact','other supports call'],default='other against call')
        b['result']=np.select([b.surprise*b.lean>0,b.surprise*b.lean<0],['right','wrong'],default='exact')
        for asset in ['TU','TY','DX','USDJPY','SP500']:
            d=b.merge(q[q.asset==asset],on='time_utc')
            d['move']=d.lean*d.m30*(-1 if asset in ['TU','TY'] or (asset=='SP500' and target!='gdp') else 1)
            for (cond,res),g in d.groupby(['condition','result']):
                rows.append(dict(release=target,other=other,asset=asset,condition=cond,result=res,n=g.move.count(),
                                 median=g.move.median(),mean=g.move.mean(),positive=g.move.gt(0).sum()))
    save(pd.DataFrame(rows),'co_release')


def build():
    signals()
    paired_models()
    gdp_distortion()
    gas_coverage()
    simultaneous()
    split_paths()



def split_paths():
    """Exact all-right or all-wrong pattern frequencies for fixed reporting windows.
    These describe the counts. No new search, forecast, grade or q is derived.
    """
    import math
    x=walk()
    x=x[x.surprise.notna()&x.benchmark.eq('consensus')]
    out=[]
    for (k,model,run),z in x.groupby(['release','model','run']):
        if model=='unbiased':
            continue
        for part,h in [('first',z[z.year<=2018]),('second',z[z.year>=2019]),
                       ('through_2021',z[z.year<=2021]),('since_2022',z[z.year>=2022])]+list(z.groupby('year')):
            for side in [0,1,-1]:
                a=h[h.lean.ne(0)] if not side else h[h.lean.eq(side)]
                if len(a)<3:
                    continue
                hits=int((a.lean*a.surprise>0).sum())
                wrong=int((a.lean*a.surprise<0).sum())
                if max(hits,wrong)!=len(a):
                    continue
                chance=1.
                for y,g in a.groupby('year'):
                    pool=h[h.year.eq(y)].surprise
                    goal=1 if hits else -1
                    numer=1
                    for s in [-1,1]:
                        numer*=math.perm(int((pool*s*goal>0).sum()),int((g.lean==s).sum()))
                    chance*=numer/math.perm(len(pool),len(g))
                out.append(dict(release=k,model=model,run=run,part=part,side=side,n=len(a),hits=hits,wrong=wrong,
                             chance_of_pattern=chance,path=' '.join(f"{r.time_utc:%Y-%m-%d}{'+' if r.lean>0 else '-'}" for r in a.itertuples())))
    save(pd.DataFrame(out),'split_paths')


if __name__=='__main__':
    build()
