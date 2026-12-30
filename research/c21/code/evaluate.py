"""C20 forecast scoring at two cutoffs. Pool all tests once, including revisions."""
from __future__ import annotations
from collections import defaultdict
import numpy as np
import pandas as pd
from design import RULES,LIVE,DRAWS,walk,grade,engine,placebo,masks,selections,cutoff26
from negative import negative_tests
from sources import D,T,save

K=['release','point','run','model']
SIDE={1:'above',0:'both',-1:'below'}


def panel(events,features):
    out=[]
    for early in (False,True):
        for exclude in ((),(2020,2021)):
            p,log=walk(events,features,early=early,exclude=exclude)
            log=log[~log.model.str.endswith('_revised')].copy()
            log['clock_ok']=log.clock.isin(['exact','headline'])
            log['variable']=log.clock.ne('calendar')
            assert (log.time_utc<log.time_utc_target).all()
            # A bound at the end of day is safe for forecasts, never an
            # intraday drift origin. Do not substitute an older exact input.
            last=log[log.variable].groupby(['release','model','period']).time_utc.transform('max')
            final=log[log.variable & log.time_utc.eq(last)].copy()
            final=final.groupby(['release','model','period']).agg(last_input=('time_utc','max'),
                 precise=('clock_ok','all'),origin=('series',lambda x:'+'.join(sorted(x)))).reset_index()
            p=p.merge(final,on=['release','model','period'],how='left',validate='m:1')
            # Repeat uses the previous event. Season also updates when that
            # month's previous year's error becomes known.
            before=events[['release','period','time_utc']].copy()
            before['old']=before.groupby('release').time_utc.shift()
            p=p.merge(before[['release','period','old']],on=['release','period'],validate='m:1')
            match=p.model.eq('repeat') & p.raw.notna()
            p.loc[match,'last_input']=p.loc[match,'old']
            p.loc[match,'precise']=True
            p.loc[match,'origin']='prior_surprise'
            if not early and not exclude:
                ledger=log[['release','model','period','series','time_utc','time_utc_target','actual','source',
                           'reference','clock']].copy()
                ledger['by_26th']=[r.time_utc<=cutoff26(r.period,r.release) for r in ledger.itertuples()]
                save(ledger,'input_clocks')
            out.append(p)
    return pd.concat(out,ignore_index=True)


def plus(g):
    res=engine.metrics(g)
    choose=g.lean.ne(0)
    s=g.surprise
    res.update(n_above=int((g.lean==1).sum()),hits_above=int(((g.lean==1)&(s>0)).sum()),
               n_below=int((g.lean==-1).sum()),hits_below=int(((g.lean==-1)&(s<0)).sum()),
               release_first=g.time_utc.min(),release_last=g.time_utc.max(),
               mae_gain_called=res['mae_base_called']-res['mae_adjusted_called'])
    return res


def comparisons(g,r):
    c=g[g.lean!=0]
    def count(h,side):
        return int((side*h.surprise>0).sum())
    match=c[['period','surprise','lean','correction']].merge(
        r[['period','ready','lean','correction','prior_surprise']],on='period',suffixes=('','_rep'))
    both=match[match.ready & match.lean_rep.ne(0)]
    raw=match[match.prior_surprise.notna() & match.prior_surprise.ne(0)]
    return dict(n=len(c),hits=count(c,c.lean),always_above=count(c,1),always_below=count(c,-1),
        exact=(c.surprise==0).sum(),paired_repeat_n=len(both),paired_hits=count(both,both.lean),
        paired_repeat_hits=count(both,both.lean_rep),paired_base=both.surprise.abs().mean(),
        paired_mae=(both.surprise-both.correction).abs().mean(),
        paired_repeat_mae=(both.surprise-both.correction_rep).abs().mean(),
        raw_repeat_n=len(raw),raw_hits=count(raw,raw.lean),raw_repeat_hits=count(raw,raw.prior_surprise))


def score(p,events):
    tests=negative_tests(events)
    stats,compar,by_year,thin,cal,by_dir,cal_month=[],[],[],[],[],[],[]
    repeat={k:g for k,g in p[p.model=='repeat'].groupby(K[:3])}
    for key,data in p.groupby(K):
        labels=dict(zip(K,key))
        group=data[data.year.ge(2010)&data.surprise.notna()].sort_values('time_utc')
        g=group[group.ready].copy()
        for part,keep in masks(g).items():
            h=g.loc[keep]
            stats.append({**labels,'part':part,**plus(h)})
            if key[-1]=='unbiased':
                continue
            compar.append({**labels,'part':part,**comparisons(h,repeat[key[:3]])})
            for side in (-1,1):
                d=h[h.lean==side]
                by_dir.append({**labels,'part':part,'direction':SIDE[side],**engine.metrics(d)})
        for year,h in g.groupby('year'):
            by_year.append({**labels,'year':year,**plus(h)})
        for month,h in g.groupby('season'):
            cal_month.append({**labels,'month':month,**plus(h)})
        for side in (-1,1):
            d=g[g.lean==side]
            for name,h in [('all',d),('below_45',d[d.p<.45]),('45_to_55',d[d.p.between(.45,.55)]),
                           ('over_55',d[d.p>.55])]:
                if len(h):
                    cal.append({**labels,'direction':SIDE[side],'band':name,**engine.metrics(h)})
        choices=selections(group)
        if choices:
            prob=placebo(group,choices)
            for (case,v),ps in zip(choices.items(),prob):
                cut=group[v.ne(0)]
                tests.append({**labels,'case':case,'n':len(cut),'hits':(cut.lean*cut.surprise>0).sum(),
                              'p_shuffle':ps})
                if case!='full' or len(cut)<=10:
                    for r in cut.itertuples():
                        thin.append({**labels,'case':case,'period':r.period,'time_utc':r.time_utc,
                                     'direction':SIDE[r.lean],'actual':r.actual,'consensus':r.consensus,
                                     'surprise':r.surprise,'right':int(r.lean*r.surprise>0)})
    from extra_tests import extra,price_cells
    checks,contexts=extra(p)
    px,sub=price_cells()
    tests.extend(px)
    thin.extend(sub)
    tests.extend(checks)
    thin.extend(contexts)
    tests=pd.DataFrame(tests)
    tests['draws']=DRAWS
    tests['q']=engine.benjamini_hochberg(tests.p_shuffle)
    tests['pass_10pct']=tests.q<=.10
    dates=pd.DataFrame(thin).merge(tests,on=K+['case'],validate='m:1')
    stats=pd.DataFrame(stats)
    graded=[]
    for key,g in stats.groupby(K):
        lab=dict(zip(K,key))
        row=g.set_index('part')
        test=tests[(tests[K]==list(key)).all(axis=1)&(tests.case=='full')]
        q=test.q.iloc[0] if len(test) else np.nan
        pv=test.p_shuffle.iloc[0] if len(test) else np.nan
        a,b,c=row.loc['full'],row.loc['2010-18'],row.loc['2019-26']
        gr,why=grade(a,b,c,q) if key[-1]!='unbiased' else ('C','unbiased control')
        graded.append({**lab,'grade':gr,'why':why,'p_shuffle':pv,'q':q,'early_gain':b.gain,'late_gain':c.gain,
                       'early_n':b.n,'early_hits':b.hits,'late_n':c.n,'late_hits':c.hits,
                       'early_rate':b.hit_rate,'late_rate':c.hit_rate,
                       'hit_break':b.hit_rate>.5 and c.hit_rate<=.5,
                       'mae_break':b.gain>0 and c.gain<=0,'early_last':b.release_last,
                       'late_first':c.release_first,**a.drop(labels=K).to_dict()})
    grades=pd.DataFrame(graded)
    save(stats,'scores')
    save(grades,'grades')
    save(grades[grades.hit_break|grades.mae_break],'breaks')
    save(pd.DataFrame(compar),'comparisons')
    save(pd.DataFrame(by_year),'by_year')
    save(pd.DataFrame(cal_month),'by_month')
    save(pd.DataFrame(by_dir),'directions')
    save(dates,'thin_cases')
    save(tests,'placebo')
    save(pd.DataFrame(cal),'calibration')
    return grades


def run():
    events=pd.read_csv(D/'events.csv',parse_dates=['time_utc'])
    inputs=pd.read_csv(D/'features.csv')
    p=panel(events,inputs)
    cols=K+['period','time_utc','actual','consensus','surprise','sd','raw','rule_sd','ready','lean','correction',
            'p','prior_calls','hit','components','unanimous','last_input','precise','origin','year','season']
    save(p.loc[p.year>=2010,cols],'walk')
    g=score(p,events)
    today=p[p.period==p.release.map(LIVE)].copy()
    today=today.merge(g[K+['grade','q','why','n','hits','n_above','hits_above','n_below','hits_below']],on=K)
    today['gate']=today.rule_sd*.5
    save(today[cols+['gate','grade','q','why','n','hits','n_above','hits_above','n_below','hits_below']],'today')
    print(today[(today.run=='all')&(today.point=='day26')&~today.model.str.endswith('_revised')][
        ['release','model','raw','gate','lean','p','grade','n','hits','q']].to_string(index=False))


if __name__=='__main__':
    run()
