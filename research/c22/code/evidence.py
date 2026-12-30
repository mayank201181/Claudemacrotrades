"""Dated comparisons and break catalogue. No selection or changes to the frozen calls."""
import math
import numpy as np
import pandas as pd

from calendar_data import save
from design import NY, CORE, REVISED, RULES, NAMES
from replay import read
import lean_engine as eng

GROUP=eng.KEY+['run']


def walk():
    p=read('walk')
    p['year']=p.time_utc.dt.year
    p['season']=p.period.str[5:].astype(int)
    p['first']=p.year.le(2018)
    p['hit']=(p.surprise*p.lean).gt(0)
    return p


def splits(g):
    for part,h in [('full',g),('first',g[g.year<=2018]),('second',g[g.year>2018])]:
        yield part,h


def regimes(g,years=False):
    for name,h in splits(g):
        if len(h):
            yield name,h
    for name,h in [('through_2021',g[g.year<=2021]),('since_2022',g[g.year>2021]),
                   ('ex2020_21',g[~g.year.isin([2020,2021])])]:
        if len(h):
            yield name,h
    if years:
        for year,h in g.groupby('year'):
            yield str(year),h


def call_dates(h):
    if h.empty:
        return {}
    return dict(first_date=str(h.time_utc.min().date()),last_date=str(h.time_utc.max().date()))


def matched(p):
    keys=['release','benchmark','run','period']
    r=p[p.model.eq('repeat')][keys+['lean','correction','ready']].rename(
        columns={'lean':'rep','correction':'rep_corr','ready':'rep_ready'})
    f=p[p.ready&p.surprise.notna()].merge(r,on=keys,validate='many_to_one')
    f['aligned']=f.surprise*f.lean
    yearly,rows=[],[]
    for k,g in f.groupby(GROUP):
        attr=dict(zip(GROUP,k))
        for y,h in g.groupby('year'):
            s=h.surprise
            yearly.append({**attr,'year':y,**call_dates(h),**eng.metrics(h),
                      'up_n':(h.lean>0).sum(),'up_hits':((h.lean>0)&(s>0)).sum(),
                      'down_n':(h.lean<0).sum(),'down_hits':((h.lean<0)&(s<0)).sum()})
        for part,h in splits(g):
            for side in [0,1,-1]:
                d=h[h.lean.ne(0)] if side==0 else h[h.lean.eq(side)]
                s=d.surprise
                j=d[d.rep.ne(0)]
                y=j.surprise
                rows.append({**attr,'part':part,'side':side,**call_dates(d),'eligible':len(h),'n':len(d),
                    'hits':(d.aligned>0).sum(),'wrong':(d.aligned<0).sum(),'exact':(s==0).sum(),
                    'always_above':(s>0).sum(),'always_below':(s<0).sum(),
                    'big_right':(d.aligned>=d.sd).sum(),'big_wrong':(d.aligned<=-d.sd).sum(),
                    'mae_poll':s.abs().mean(),'mae_rule':(s-d.correction).abs().mean(),
                    'repeat_ready':d.rep_ready.sum(),'repeat_n':len(j),'repeat_hits':(j.rep*y>0).sum(),
                    'model_hits_both_active':(j.aligned>0).sum(),
                    'repeat_mae_on_rule_dates':(s-d.rep_corr).abs().mean(),
                    'avg_p':d.p.mean(),'brier':((d.p-d.hit.astype(int))**2).mean()})
    save(pd.DataFrame(rows),'directions')
    save(pd.DataFrame(yearly),'by_year')
    return pd.DataFrame(rows)


def breaks(p,d):
    # Strict comparison of both direction and MAE, with no threshold search.
    s=read('scores')
    df=d.merge(s[GROUP+['part','gain','mae_base','mae_adjusted']],on=GROUP+['part'],validate='many_to_one')
    df['net']=df.hits-df.wrong
    df['rate']=df.hits/df.n.replace(0,np.nan)
    df['gain']=df.gain.where(df.side.eq(0),df.mae_poll-df.mae_rule)
    idcols=GROUP+['side']
    df=df[idcols+['part','first_date','last_date','n','hits','wrong','exact','net','rate','gain']]
    z=df[df.part=='first'].drop(columns='part').merge(df[df.part=='second'].drop(columns='part'),
                                                on=idcols,suffixes=('_early','_late'))
    z['both_present']=z.n_early.gt(0)&z.n_late.gt(0)
    z['lower_hit_rate']=z.rate_late<z.rate_early
    z['smaller_mae_gain']=z.gain_late<z.gain_early
    z['lost_positive_gain']=(z.gain_early>0)&(z.gain_late<=0)
    z['lost_sign_edge']=(z.net_early>0)&(z.net_late<=0)&z.both_present
    z['lost_coverage']=z.n_early.gt(0)&z.n_late.eq(0)
    save(z,'breaks')
    # The scored panel supplies the full dates. Compact version for sign/MAE reversals.
    drops=z[(z.lost_sign_edge|z.lost_positive_gain|z.lost_coverage)&z.run.eq('all')&
            z.benchmark.eq('consensus')&~z.model.eq('unbiased')]
    rows=[]
    for r in drops.itertuples():
        x=p[p.release.eq(r.release)&p.model.eq(r.model)&p.run.eq(r.run)&p.benchmark.eq(r.benchmark)&
            p.lean.ne(0)&p.surprise.notna()]
        if r.side:
            x=x[x.lean.eq(r.side)]
        for part,h in splits(x):
            if part=='full':
                continue
            rows.append(dict(release=r.release,model=r.model,side=r.side,part=part,
                       lost_gain=r.lost_positive_gain,lost_sign=r.lost_sign_edge,lost_coverage=r.lost_coverage,
                       **{label:' '.join(h.loc[op,'time_utc'].dt.strftime('%Y-%m-%d')) for label,op in
                       [('right',h.surprise*h.lean>0),('wrong',h.surprise*h.lean<0),('exact',h.surprise==0)]}))
    save(pd.DataFrame(rows),'break_dates')


def thin(p):
    """Chance of the specific all-hit or all-wrong sign pattern, conditional on years.
    The only discovery decision remains the frozen, pooled right-tail q.
    """
    q=read('thin_cases')
    keys=eng.KEY+['case']
    pools=p[p.run.eq('all') & p.model.eq('unbiased') & p.surprise.notna()]
    pools=pools.assign(realized=np.sign(pools.surprise).astype(int))
    hist=pools.groupby(['release','benchmark','year','realized']).size().unstack(fill_value=0)
    cases=[]
    for k,g in q.groupby(keys):
        attr=dict(zip(keys,k))
        assert len(g)==g.n.iat[0] and g.right.sum()==g.hits.iat[0]
        chance=1.
        opposite=1.
        for year,h in g.groupby(g.time_utc.dt.year):
            a=hist.loc[k[0],k[1],year]
            n=a.sum()
            for m in (1,-1):
                proba=1.
                for sign in (-1,1):
                    need=(h.direction==sign).sum()
                    have=a[sign*m]
                    proba*=math.perm(int(have),int(need))
                proba/=math.perm(int(n),len(h))
                if m==1:
                    chance*=proba
                else:
                    opposite*=proba
        wrong=(g.direction*g.surprise<0).sum()
        cases.append({**attr,'n':len(g),'hits':g.right.sum(),'wrong':wrong,'ties':len(g)-g.right.sum()-wrong,
             'p_shuffle':g.p_shuffle.iat[0],'q':g.q.iat[0],'chance_all_hit':chance,'chance_all_opposite':opposite,
             'path':' '.join(f"{r.time_utc:%Y-%m-%d}{'+' if r.direction>0 else '-'}{'R' if r.right else ('E' if r.surprise==0 else 'W')}" for r in g.sort_values('time_utc').itertuples())})
    save(pd.DataFrame(cases),'thin_summary')


def pressure():
    """Single-input diagnostics on the predeclared pressure composite. No extra forecasts."""
    t,f=read('targets'),read('features')
    rows=[]
    for k in ['core_m','core_y']:
        target=t[t.release.eq(k)].reset_index(drop=True)
        year=target.time_utc.dt.year
        s=(target.actual-target.consensus).round(10)
        for version in ['dated','revised']:
            names=list(CORE) if version=='dated' else [REVISED.get(i,i) for i in CORE]
            rule=eng.Rule('pressure','value',tuple(names),2)
            x,_,ledger=eng._feature_panel(f,target,rule,pd.Timestamp('2026-12-26T15:52:51Z'))
            z=x.apply(eng.z,window=60)
            full=z.mean(axis=1).where(z.count(axis=1)>=2)
            for label,key in zip(CORE,names):
                other=z.drop(columns=key)
                omit=other.mean(axis=1).where(other.count(axis=1)>=2)
                a=pd.DataFrame(dict(year=year,s=s,time_utc=target.time_utc,component=z[key],full=full,omit=omit))
                a=a[a.year.ge(2010)&s.notna()]
                for part,h in splits(a):
                    v=h[h.component.notna()]
                    j=v.dropna(subset=['full','omit'])
                    def rho(g,col):
                        return g[col].corr(g.s) if len(g)>2 and g.s.std()>0 and g[col].std()>0 else np.nan
                    with_i,without=rho(j,'full'),rho(j,'omit')
                    rows.append(dict(release=k,version=version,series=label,field=key,part=part,
                           observed=int(x.loc[h.index,key].notna().sum()),standardized=len(v),**call_dates(v),
                           corr_z_surprise=rho(v,'component'),z_above=(v.component>0).sum(),
                           beats_if_z_above=((v.s>0)&(v.component>0)).sum(),z_below=(v.component<0).sum(),
                           misses_if_z_below=((v.s<0)&(v.component<0)).sum(),paired=len(j),
                           corr_with=with_i,corr_without=without,change=with_i-without))
    save(pd.DataFrame(rows),'pressure_components')


def vintage_pairs(p):
    rows=[]
    x=p[p.benchmark.eq('consensus')&p.run.eq('all')&p.surprise.notna()&p.ready]
    for alt in ['pressure_revised','food_revised','carry_revised','gas_unadjusted','cleveland_day26','atlanta_day26']:
        k=alt.split('_')[0]
        keys=['release','period','time_utc','surprise','year']
        z=x[x.model.eq(k)][keys+['lean','correction']].merge(x[x.model.eq(alt)][keys+['lean','correction']],on=keys,
                                              suffixes=('_ref','_alt'),validate='one_to_one')
        for release,g in z.groupby('release'):
            for part,h in splits(g):
                s=h.surprise
                rows.append(dict(release=release,reference=k,alternative=alt,part=part,matched=len(h),
                    ref_n=h.lean_ref.ne(0).sum(),alt_n=h.lean_alt.ne(0).sum(),same=(h.lean_ref*h.lean_alt==1).sum(),
                    opposite=(h.lean_ref*h.lean_alt==-1).sum(),ref_hits=(h.lean_ref*s>0).sum(),
                    alt_hits=(h.lean_alt*s>0).sum(),poll_mae=s.abs().mean(),ref_mae=(s-h.correction_ref).abs().mean(),
                    alt_mae=(s-h.correction_alt).abs().mean()))
    save(pd.DataFrame(rows),'matched_vintages')


def evidence():
    p=walk()
    d=matched(p)
    breaks(p,d)
    thin(p)
    pressure()
    vintage_pairs(p)


if __name__=='__main__':
    evidence()
