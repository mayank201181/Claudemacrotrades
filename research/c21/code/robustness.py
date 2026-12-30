"""Matched-survey, announcement-package and clock sensitivities, purely descriptive."""
from __future__ import annotations
from itertools import product
import numpy as np
import pandas as pd
from design import RULES
from sources import D,T,save

REF={k:v[0].name for k,v in RULES.items()}


def alternate(w):
    # Same numerical error against another archived calendar median. No
    # recomputed rule, decision or standardisation. Input timing stays fixed.
    c=pd.read_csv(T/'crosscheck.csv')
    c=c[c['check'].isin(['matched','poll'])&c.consensus_alt.notna()].copy()
    c['vendor']=c.source_alt.str.replace(r'-\d{4}$','',regex=True)
    c=c.drop_duplicates(['vendor','release','period'])
    rows=[]
    for (k,provider),g in c.groupby(['release','vendor']):
        use=w[(w.release==k)&w.model.eq(REF[k])&w.ready]
        z=use.merge(g[['period','consensus_alt']],on='period')
        for point,a in z.groupby('point'):
            orig=a.surprise
            alt=(a.actual-a.consensus_alt).round(8)
            rows.append(dict(release=k,vendor=provider,point=point,observations=len(a),n=(a.lean!=0).sum(),
                same_poll=(orig==alt).sum(),change_sign=(np.sign(orig)!=np.sign(alt)).sum(),
                reverse=(orig*alt<0).sum(),ff_hits=(orig*a.lean>0).sum(),other_hits=(alt*a.lean>0).sum(),
                poll_diff_med=(alt-orig).abs().median(),ff_mae=orig.abs().mean(),other_mae=alt.abs().mean(),
                ff_after=(orig-a.correction).abs().mean(),other_after=(alt-a.correction).abs().mean()))
    save(pd.DataFrame(rows),'poll_sensitivity')


def disagreements(w):
    j=pd.read_csv(T/'joint_dates.csv')
    e=pd.read_csv(D/'events.csv')
    f=e[e.release=='NFP'].set_index('time_utc')
    j['revision']=j.time_utc.map(f.revision)
    j['sd']=j.time_utc.map(w[(w.release=='NFP')&(w.point=='final')&(w.model=='news')].set_index('time_utc').sd)
    j['revised_signal']=j.NFP+j.revision
    for col in ['TU_m30','TY_m30','TU_m60','TY_m60','CMT2_close','CMT10_close']:
        j[col+'_nfp']=np.sign(j[col]*j.NFP)
    # A positive unemployment surprise offsets a positive NFP surprise.
    p=j[j.NFP*j.U3>0].copy()
    p['wage']=np.sign(p.AHE*p.NFP)
    p['change_sign']=p.revised_signal*p.NFP<=0
    p['big']=p.NFP.abs()>=p.sd
    save(p,'payroll_conflicts')
    rows=[]
    models=[]
    for tag,mask in [('all',j.year>=2010),('2010-18',j.year<=2018),('2019-26',j.year>=2019),
                     ('2019-26_ex2020_21',(j.year>=2019)&~j.year.isin([2020,2021])),
                     ('ex2020_21',~j.year.isin([2020,2021]))]:
        sub=p[p.index.isin(j.index[mask])]
        for col in ['TU_m30','TY_m30','TU_m60','TY_m60','CMT2_close','CMT10_close']:
            for case,keep in [('all',sub.NFP.notna()),('wage_with_NFP',sub.wage==1),
                              ('wage_exact',sub.wage==0),('wage_with_U3',sub.wage==-1),
                              ('no_other_us',~sub.other_60),('no_revision_reversal',sub.NFP*sub.revised_signal>0),
                              ('revision_reverses_or_offsets',sub.NFP*sub.revised_signal<=0),
                              ('big_NFP',sub.big),('ordinary_NFP',~sub.big)]:
                h=sub[keep].dropna(subset=[col])
                a=h[col+'_nfp']
                rows.append(dict(part=tag,asset_window=col,case=case,n=len(h),payrolls=(a>0).sum(),
                     unemployment=(a<0).sum(),zero=(a==0).sum(),median_vs_nfp=(h[col]*np.sign(h.NFP)).median()))
            # Fully contemporaneous response fit for interpretation, no
            # forecasting. Exceptional prints dominate unrestricted OLS.
            f=j[mask].dropna(subset=['NFP','U3','AHE','revision',col])
            X=np.column_stack((np.ones(len(f)),f.NFP/100,-f.U3/.1,f.AHE/.1,f.revision/100))
            beta=np.linalg.lstsq(X,f[col],rcond=None)[0]
            residual=f[col]-X@beta
            models.append(dict(part=tag,asset_window=col,n=len(f),intercept=beta[0],NFP_100k=beta[1],
               U3_down_0p1=beta[2],AHE_up_0p1=beta[3],revision_up_100k=beta[4],
               r_squared=1-(residual**2).sum()/((f[col]-f[col].mean())**2).sum()))
    save(pd.DataFrame(rows),'conflict_splits')
    save(pd.DataFrame(models),'response_slopes')


def activity(w):
    rows=[]
    # Preserve every directional crossing of the half-sample hit or loss hurdle.
    for keys,g in w[(w.lean!=0)&w.ready].groupby(['release','point','model','lean']):
        a=g[g.year<=2018]
        b=g[g.year>=2019]
        if a.empty or b.empty:
            continue
        def success(f):
            return int((f.surprise*f.lean>0).sum())
        def gain(f):
            return (f.surprise.abs()-(f.surprise-f.correction).abs()).mean()
        rows.append(dict(release=keys[0],point=keys[1],model=keys[2],direction=keys[3],
             early_n=len(a),early_hits=success(a),late_n=len(b),late_hits=success(b),
             early_gain=gain(a),late_gain=gain(b),first=a.time_utc.min(),early_last=a.time_utc.max(),
             late_first=b.time_utc.min(),last=b.time_utc.max(),
             hit_break=2*success(a)>len(a) and 2*success(b)<=len(b),mae_break=gain(a)>0 and gain(b)<=0))
    save(pd.DataFrame(rows),'direction_breaks')
    b=w[(w.model==w.release.map(REF))&w.ready].copy()
    # Distinguish excluding pandemic outcomes from purging both history and outcomes.
    b['gain']=b.surprise.abs()-(b.surprise-b.correction).abs()
    b['right']=b.lean*b.surprise>0
    b['called']=b.lean!=0
    b['threshold']=.5*b.rule_sd
    b['era']=np.select([b.year<=2018,b.year.eq(2019),b.year.between(2020,2021),b.year.between(2022,2024)],
                       ['2010-18','2019','2020-21','2022-24'],'2025-26')
    x=b.groupby(['release','model','point','era']).agg(eligible=('called','size'),calls=('called','sum'),
       hits=('right','sum'),gain=('gain','mean'),median_gate=('threshold','median'),
       avg_gate=('threshold','mean'),median_sd=('sd','median')).reset_index()
    save(x,'scale_by_era')
    big=w[(w.lean!=0)&(w.surprise.abs()>=w.sd)&~w.model.str.endswith('_revised')]
    save(big[['release','point','model','period','time_utc','actual','consensus','surprise',
              'sd','correction','lean','hit']],'large_calls')


def negatives():
    z=pd.read_csv(T/'negative_cases.csv')
    v=pd.read_csv(T/'payroll_vintages.csv')
    a=pd.read_csv(D/'alfred.csv')
    f=a[~a['query'].str.startswith('final') & a.series.eq('PAYEMS')]
    # Confirm the unscheduled October first and its January revision from
    # consecutive releases. The November outcome has a simultaneous clock.
    r=f.pivot(index='vintage',columns='period',values='value')
    values=r.loc[['2025-12-16','2026-01-09'],['2025-09-01','2025-10-01']]
    first,second=(values.iloc[:,1]-values.iloc[:,0]).tolist()
    if not np.isfinite(second):
        second=v.loc[v.period=='2025-10','philly_third'].item()
    assert first==-105 and second==-173
    late=dict(period='2025-10',time_utc='2025-12-16 13:30:00+00:00',actual=first,
        in_recession=0,next_period='2025-11',next_time_utc='2025-12-16 13:30:00+00:00',next_actual=64,
        next_consensus=51,next_surprise=13,next_in_recession=0,second=second,first_revision=second-first,
        status='joint first, no independent October poll or next-release lead',
        alfred_first=first,philly_second=first,philly_third=second,revision_utc='2026-01-09 13:30:00+00:00')
    z['revision_utc']=z.next_time_utc
    z['forward_eligible']=z.status.eq('observed')
    all_cases=pd.concat([z,pd.DataFrame([{**late,'forward_eligible':False}])],ignore_index=True).sort_values('period')
    save(all_cases,'negative_all')
    agg=[]
    archive=pd.read_csv(T/'negative_pre_archive.csv')
    for code,d in [('vintage_only',archive),('timed_from_2007',z),('add_concurrent',all_cases)]:
        for name,keep in [('all',pd.Series(True,index=d.index)),('outside',d.recession.eq(0) if code=='vintage_only'
                                    else d.in_recession.eq(0))]:
            g=d[keep]
            x=(g.revision if code=='vintage_only' else g.first_revision).dropna()
            s=g.next_surprise.dropna() if code!='vintage_only' else pd.Series(dtype=float)
            agg.append(dict(sample=code,group=name,n=len(g),revision_n=len(x),revised_up=(x>0).sum(),
                        revised_down=(x<0).sum(),unchanged=(x==0).sum(),median_revision=x.median(),
                        paired_n=len(s),beat=(s>0).sum(),miss=(s<0).sum(),median_surprise=s.median() if len(s) else np.nan))
    save(pd.DataFrame(agg),'negative_coverage')


def run():
    w=pd.read_csv(T/'walk.csv')
    w=w[w.run.eq('all')&w.surprise.notna()]
    alternate(w)
    disagreements(w)
    activity(w)
    negatives()


if __name__=='__main__':
    run()
