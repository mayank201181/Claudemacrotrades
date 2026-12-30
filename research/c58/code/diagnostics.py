"""Coverage, source checks and deletion diagnostics. No new rules or fitted cutoffs."""
from study import *
from scipy.stats import fisher_exact


def german():
    import windows
    x=read('events')
    q=x[x.release.str.startswith('state_')&x.market_ok&x.actual.notna()].copy()
    q.time_utc=utc(q.time_utc)
    national=utc(x[x.release.eq('de')].set_index('period').time_utc)
    q=q[q.time_utc<q.period.map(national)].sort_values(['period','time_utc','release'])
    stamps=pd.DatetimeIndex(q.time_utc.unique()).sort_values()
    idx=read('tape_index')
    rows=[]
    daily=pd.read_parquet(windows.TS/'daily.parquet')
    for asset in EUAS:
        if asset in windows.DAILY:
            w=windows.daily_moves(asset,stamps,daily)
        else:
            w=windows.change(asset,idx[idx.asset==asset],stamps)
        rows.append(w)
    q['order']=q.groupby('period').cumcount()+1
    q['third_clock']=q.period.map(q[q.order.eq(3)].set_index('period').time_utc)
    q['third']=q.time_utc.eq(q.third_clock)
    p=q[['release','period','time_utc','actual','change','third']].merge(pd.concat(rows),on='time_utc')
    save('state_windows',p,True)
    p=p[p.third].drop_duplicates(['period','asset'])
    out=[]
    for asset,d in p.groupby('asset'):
        for k in HORIZONS+['pre']:
            z=d[k].dropna()
            out.append(dict(asset=asset,horizon=k,n=len(z),mean=z.mean(),median=z.median(),
                            positive=(z>0).sum(),zeros=(z==0).sum(),unit=UNITS[asset][0]))
    save('state_clocks',out)


def outage_reports():
    records=[]
    items=[
        ('2026-12-17','20261217214127606800','17个州','At least 17 states affected. Some online portals closed.'),
        ('2026-12-17','20261217224104655800','六个州','Estimates used for six states in the initial claims figure.'),
        ('2026-12-23','20261223215237070800','马里兰州、新泽西州、宾夕法尼亚州和得克萨斯州',
         'Maryland, New Jersey, Pennsylvania and Texas among at least 17 affected states.')]
    for day,code,check,note in items:
        p='claims/'+day+'.json'
        news=json.loads((M/p).read_text())
        hit,=[a for a in news['items'] if a['id']=='jin10:'+code]
        assert check in hit['summary'] and pd.Timestamp(hit['fetched_at'])<CUT
        records.append(dict(file=p,source=hit['source'],id=hit['id'],reported_sgt=hit['published_at'],
            captured_sgt=hit['fetched_at'],type='secondary report',claim=note))
    save('D4_reports',records)


def claims_thresholds():
    ref=read('D2_changes').query("period=='2026-12'").iloc[0]
    rows=[]
    for k in ('initial','continuing'):
        value=ref[k+'_week_actual']
        for cond,field in [('below_poll','news'),('below_previous_survey_week','delta')]:
            gap=ref[k+'_week_'+field]
            rows.append(dict(series=k,week=ref.week,released=ref[k+'_utc'],first_k=value,
                condition=cond,threshold_k=value-gap,addition_to_break_k=max(0,-gap)))
    save('D4_thresholds',rows)


def snapshots():
    x=read('A_pairs')
    x=x[x.release.isin(['ADP','AHE','NFP','M','JOLTS'])]
    rows=[]
    for label,v in x.groupby('comparison'):
        g=v[v.revision.ne(0)]
        for k,h in [('all',v),('same_final',v[v.final==v.archive]),*v.groupby('provider')]:
            a=h[h.revision.ne(0)]
            f=a.improvement if label=='closer' else a.carry
            rows.append(dict(question=label,sample=k,pairs=len(h),changed=len(a),win=(f>0).sum(),
                loss=(f<0).sum(),tie=(f==0).sum(),earliest=h.start.min(),latest=h.end.max(),
                median_interval=h.hours.median(),median_age=h.age_final.median(),same_as_archive=(h.final==h.archive).sum()))
    save('A_final_check',rows)


def robustness():
    c=read('C_dates').query("release=='M_prices' and rule=='commodities' and year>=2010 and right==right").copy()
    d=read('C_dates').query("release=='M_prices' and rule=='district'").set_index('period')
    c['other']=c.period.map(d.vote)
    c['aligned']=np.where(c.other.isna()|c.other.eq(0),'no_vote',np.where(c.vote.eq(c.other),'agree','disagree'))
    c['steel']=c.legs.str.contains('steel')
    c['support']=c.right.gt(0)
    rows=[]
    for span,g in slices(c):
        for k,v in [('all',g),*g.groupby('aligned'),*g.groupby('steel')]:
            y=v.sort_values('gain',ascending=False)
            rows.append(dict(span=span,coverage=k,n=len(v),right=v.support.sum(),gain=v.gain.mean(),
                 gain_drop1=y.iloc[1:].gain.mean(),gain_drop2=y.iloc[2:].gain.mean(),mean_signed=(v.vote*v.surprise).mean()))
    save('C_support',rows)
    # Descriptive attribution of the same 169 archived commodity calls.
    # No new signal, altered direction, selection criterion or significance test.
    prices=read('market_events').query("release=='M_prices' and asset in ('TY','TU','EURUSD')")
    z=c[['period','vote','other','aligned','right']].merge(prices,on='period',validate='1:m')
    z['net']=z.vote*z.polarity*z.m60-z.cost
    z['ordinary']=z.vote*z.polarity*z.c_m60-z.cost
    save('C_price_windows',z[['period','day','year','aligned','vote','other','right','surprise','asset',
                               'unit','cost','polarity','m60','net','control','c_m60','ordinary']])
    out=[]
    for span,a in slices(z):
        for (group,asset),g in a.groupby(['aligned','asset']):
            v=g.dropna(subset=['net']).sort_values(['net','day'])
            w=v.dropna(subset=['ordinary'])
            won=v[v.right>0]
            lost=v[v.right<0]
            out.append(dict(span=span,coverage=group,asset=asset,unit=UNITS[asset][0],
                n=len(v),positive=(v.net>0).sum(),mean=v.net.mean(),median=v.net.median(),
                correct=len(won),mean_correct=won.net.mean(),incorrect=len(lost),mean_incorrect=lost.net.mean(),
                paired=len(w),common_mean=w.net.mean(),ordinary_mean=w.ordinary.mean(),
                worst_two='|'.join(v.day.iloc[:2]),mean_without_worst_two=v.net.iloc[2:].mean(),
                best_two='|'.join(v.day.iloc[-2:]),mean_without_best_two=v.net.iloc[:-2].mean()))
    save('C_price_response',out)
    z=read('D1_calendar').dropna(subset=['fisher_id'])
    out=[]
    for r in z.itertuples():
        row=dict(id=r.fisher_id,poll=r.poll,span=r.span,sample=r.sample,basis=r.basis)
        for n in [0,1,2]:
            ps=[]
            for a in range(n+1):
                b=n-a
                if a<=r.miss and b<=r.rest_n-r.rest_miss and r.n>a and r.rest_n>b:
                    ps.append(fisher_exact([[r.miss-a,r.n-r.miss],[r.rest_miss,r.rest_n-r.rest_miss-b]],
                                       alternative='greater').pvalue)
            row['worst_drop'+str(n)]=max(ps) if ps else None
        out.append(row)
    save('D1_deletions',out)


def supplements():
    z=read('market_events')
    fe=read('F2_pairs').query("span=='all'")
    d=z.set_index(['release','day','asset'])
    details=[]
    for pair in fe.itertuples():
        rel=pair.release
        for asset in (EUAS if rel in EU else USAS):
            p=(rel,pair.miss,asset)
            q=(rel,pair.beat,asset)
            if p not in d.index or q not in d.index:
                continue
            mi=d.loc[p]
            be=d.loc[q]
            r=dict(release=rel,state=pair.state,size=pair.size,miss=pair.miss,beat=pair.beat,
                   asset=asset,gap=pair.gap)
            for k in HORIZONS:
                r[k]=abs(mi[k])-abs(be[k])
                r['paired_'+k]=round(r[k]-abs(mi['c_'+k])+abs(be['c_'+k]),9)
            details.append(r)
    save('F2_differences',details,True)
    # Duplicate price packets never create independent euro evidence.
    cross=read('cross_dates').query("asset=='EURGBP'")
    b=z[z.release.eq('ec') & z.asset.eq('EURGBP')].merge(cross[['time_utc','m15_other','follow_close_other','follow_next_other']],on='time_utc',how='left')
    b['exact_late_ex20']=b['size'].eq('exact')&b.year.ge(2019)&~b.year.isin([2020,2021])
    out=b[['period','day','year','size','surprise','m15','follow_close','follow_next','c_follow_close','m15_other',
           'follow_close_other','follow_next_other','exact_late_ex20']]
    save('F3_EURGBP',out)
    tests=read('tests')
    f=read('family').iloc[0]
    tab=tests.groupby('section').agg(tests=('id','size'),passes=('pass10','sum'),min_p=('p','min'),min_q=('q','min'),
                                      mean_reversals=('fragile_mean','sum'))
    tab['pass_reversals']=tests[tests.pass10].groupby('section').fragile_mean.sum().reindex(tab.index,fill_value=0)
    # How many would no longer clear the original BH frontier after deleting one or two?
    # Keep the original frontier fixed. This is sensitivity, not an additional selection.
    cut=tests.loc[tests.pass10,'p'].max()
    for n in [1,2]:
        p=tests['p_drop'+str(n)].fillna(tests.id.map(read('D1_deletions').set_index('id')['worst_drop'+str(n)]))
        ids=tests.pass10&p.gt(cut)
        tab['lost_drop'+str(n)]=tests[ids].groupby('section').size().reindex(tab.index,fill_value=0)
    tab['frontier']=cut
    save('family_detail',tab.reset_index())
    assert tab.tests.sum()==f.tests and tab.passes.sum()==f.passes


if __name__=='__main__':
    import sys
    if '--raw' in sys.argv:
        german()
        outage_reports()
    claims_thresholds()
    snapshots()
    robustness()
    supplements()
