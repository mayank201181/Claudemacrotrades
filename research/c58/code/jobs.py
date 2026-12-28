"""Wage calendar, unemployment distribution, payroll tails. First vintages and prior clocks."""
from study import *

FLAGS=['initial_down','continuing_down','both_down','both_below']


def week(p):
    day=pd.Timestamp(p+'-12')
    return day+pd.Timedelta(days=(5-day.weekday())%7)


def wage(c,v,f):
    a=c[c.release.eq('AHE')].merge(v[['period','wage','prior_wage','unrounded_ahe','ahe_print']],on='period',
            how='left',validate='1:1')
    a['end']=a.period.map(week)
    a['start']=a.end-pd.Timedelta(days=6)
    a['prev_end']=[week(p) for p in prior(a.period)]
    assert (((a.end-a.prev_end).dt.days*5/7)==a.workdays).all()
    assert ((a.end.dt.day>=15)==a.fifteenth).all()
    a['short']=a.workdays.eq(20)&a.fifteenth.eq(0)
    valid=a.unrounded_ahe.notna()
    assert np.allclose(100*(a.wage[valid]/a.prior_wage[valid]-1),a.unrounded_ahe[valid])
    a['raw_error']=(a.unrounded_ahe-a.consensus).round(9)
    a['rounded']=np.floor(10*a.unrounded_ahe+.5+1e-10)/10
    a['disagree']=a.rounded.ne(a.actual)&valid
    a['created']=valid&(a.raw_error>=0)&(a.surprise<0)
    a['hidden']=valid&(a.raw_error<0)&(a.surprise>=0)
    a['gain']=np.abs(a.surprise)-np.abs(a.surprise+.05)
    keep='period time_utc year month actual consensus surprise workdays fifteenth start end prev_end short wage prior_wage unrounded_ahe raw_error rounded disagree created hidden gain'.split()
    save('D1_wages',a[keep])
    rows=[]
    for label,poll in [('both_and_other',None),('0.2',.2),('0.3',.3)]:
        b=a if poll is None else a[a.consensus==poll]
        for span,g in slices(b):
            for when in ['all','December']:
                d=g if when=='all' else g[g.month==12]
                for basis,field in [('published','surprise'),('cents','raw_error')]:
                    u=d[d[field].notna()]
                    treated=u[u.short]
                    others=u[~u.short]
                    misses=int((treated[field]<0).sum())
                    other=int((others[field]<0).sum())
                    table=[[misses,len(treated)-misses],[other,len(others)-other]]
                    test=hit=score=''
                    gain=(treated[field].abs()-(treated[field]+.05).abs()).round(9)
                    if poll is not None:
                        key=[label,span,when,basis]
                        if len(others):
                            test=f.add('D1',key+['vs_rest'],np.where(treated[field]<0,1,-1),treated.day,fisher=table)
                        hit=f.add('D1',key+['direction'],-treated[field],treated.day)
                        score=f.add('D1',key+['abs_error_gain'],gain,treated.day)
                    rows.append(dict(poll=label,span=span,sample=when,basis=basis,n=len(treated),miss=misses,
                        exact=int((treated[field]==0).sum()),rest_n=len(others),rest_miss=other,
                        rest_exact=int((others[field]==0).sum()),available_cents=treated.raw_error.count(),
                        created=treated.created.sum(),hidden=treated.hidden.sum(),gain=gain.mean(),
                        mae=treated[field].abs().mean(),mae_corrected=(treated[field]+.05).abs().mean(),
                        fisher_id=test,sign_id=hit,score_id=score))
    return save('D1_calendar',rows)


def paths(c,v):
    u=c[c.release=='U3'].copy()
    u=u[['period','time_utc','year','day','actual','consensus','surprise']+
        [k for k in u if ('_week_' in k and k.startswith(('initial','continuing')) and not k.endswith('revised'))]]
    h=v.set_index('period')
    for key in ['unrounded','unemployed_k','labor_force_k']:
        u[key]=u.period.map(h[key])
        u['prev_'+key]=pd.Series(prior(u.period),index=u.index).map(h[key])
    u['delta']=u.unrounded-u.prev_unrounded
    u['prev_release']=pd.Series(prior(u.period),index=u.index).map(h.time_utc)
    assert (u.dropna(subset='prev_release').prev_release<u.dropna(subset='prev_release').time_utc).all()
    u['week']=u.period.map(week).dt.strftime('%Y-%m-%d')
    weeks=read('c21/tables/weekly_claims',True)
    for code in ['initial','continuing']:
        data=weeks[weeks.type==code].set_index('week')
        assert data.index.is_unique
        t=u.week.map(utc(data.time_utc))
        valid=u[code+'_week_actual'].notna()
        assert (t[valid]<u[valid].time_utc).all()
        assert np.allclose(u.loc[valid,code+'_week_actual'],u.week.map(data.actual)[valid])
        u[code+'_utc']=t
        u[code+'_down']=u[code+'_week_delta']<0
    u['both_down']=u.initial_down&u.continuing_down
    u['both_below']=(u.initial_week_news<0)&(u.continuing_week_news<0)
    assert (u.unrounded.dropna().round(1)==u.actual[u.unrounded.notna()]).all()
    return save('D2_changes',u)


def bins(x,poll):
    printed=np.floor(10*np.asarray(x)+.5+1e-9)/10
    return np.array([(printed<poll).mean(),(printed==poll).mean(),(printed>poll).mean()])


def rates(u,poll=4.1,reference=None):
    live=u.iloc[-1]
    anchor=live.prev_unrounded if reference is None else reference
    results=[]
    for span,d in slices(u[u.delta.notna()]):
        for name in ['base',*FLAGS]:
            a=d if name=='base' else d[d[name]]
            sims=anchor+a.delta.to_numpy()
            draws=np.floor(10*sims+.5+1e-9)/10
            b,c,e=bins(sims,poll) if len(sims) else [None]*3
            results.append(dict(span=span,condition=name,n=len(a),lt40=(draws<4).sum(),
                   at40=(draws==4).sum(),at41=(draws==4.1).sum(),at42=(draws==4.2).sum(),gt42=(draws>4.2).sum(),
                   poll=poll,p_below=b,p_exact=c,p_above=e,median_change=a.delta.median(),
                   p10=a.delta.quantile(.1),p90=a.delta.quantile(.9)))
    return pd.DataFrame(results)


def scoring(rows,section,f):
    d=save(section+'_forecasts',rows)
    results=[]
    for (event,rule),g in d.groupby(['event','rule']):
        for span,a in slices(g):
            diff=(a.base_loss-a.loss).round(9)
            test=f.add(section,[event,rule,span,'brier'],diff,a.day)
            results.append(dict(event=event,rule=rule,span=span,n=len(a),improved=(diff>0).sum(),
                    ties=(diff==0).sum(),mean_base=a.base_loss.mean(),mean_model=a.loss.mean(),
                    gain=diff.mean(),id=test))
    return save(section+'_scores',results)


def unemployment(c,v,f):
    u=paths(c,v)
    live=u.iloc[-1]
    assert np.isclose(live.prev_unrounded,6868/170505*100)
    thresholds=[]
    for k in [4.,4.1,4.2]:
        lo=(k-.05)*live.prev_labor_force_k/100
        hi=(k+.05)*live.prev_labor_force_k/100
        thresholds.append(dict(bin=k,base_k=live.prev_unemployed_k,labour_k=live.prev_labor_force_k,
             lower_incl_k=lo-live.prev_unemployed_k,upper_excl_k=hi-live.prev_unemployed_k,
             first_integer_k=np.ceil(lo)-live.prev_unemployed_k,last_integer_k=np.ceil(hi)-1-live.prev_unemployed_k))
    save('D2_thresholds',thresholds)
    save('D2_distribution',rates(u,live.consensus))
    res=read('c21/tables/annual_resets',True).query("month==12").copy()
    res['year']=utc(res.time_utc).dt.year
    save('D2_resets',res)
    save('D2_reset_counts',[dict(span=span,n=len(s),up=(s.published_tenth_shift>0).sum(),
                         down=(s.published_tenth_shift<0).sum(),same=(s.published_tenth_shift==0).sum()) for span,s in slices(res)])
    out=[]
    for r in u[(u.year>=2010)&u.delta.notna()&u.consensus.notna()].itertuples():
        hist=u[(u.time_utc<r.time_utc)&u.delta.notna()]
        anchor=r.prev_unrounded
        baseline=bins(anchor+hist.delta,r.consensus)
        truth=np.eye(3)[int(np.sign(r.surprise))+1]
        for name in FLAGS:
            past=hist[hist[name]]
            if len(past)<12 or not getattr(r,name):
                continue
            model=bins(anchor+past.delta,r.consensus)
            out.append(dict(event='U3',day=r.day,year=r.year,period=r.period,rule=name,n=len(past),base_n=len(hist),
                     base_down=baseline[0],base_flat=baseline[1],base_up=baseline[2],down=model[0],flat=model[1],up=model[2],
                     base_loss=np.sum((baseline-truth)**2),loss=np.sum((model-truth)**2)))
    scoring(out,'D2',f)


def payroll(c,f):
    d=c[c.release=='NFP'][['period','time_utc','year','day','actual','consensus','surprise']].copy()
    v=read('c21/tables/poll_range',True).query("release=='NFP'").set_index('period')
    # Proxy only. Preserve the same-clock published forecast field even when
    # the provider later displays a revised actual. No selection by realised print.
    quotes=read('c21/tables/crosscheck',True)
    quotes=quotes[quotes.release.eq('NFP')&quotes.minutes.eq(0)&quotes.consensus_alt.notna()].copy()
    quotes['kind']=quotes.source_alt.str.replace(r'-[0-9]{4}$','',regex=True).str.replace(
                     r'Investing-.+','Investing',regex=True)
    quotes['use']=~quotes.duplicated(['period','kind'])
    save('D3_vendors',quotes)
    medians=quotes[quotes.use].groupby('period').agg(lo=('consensus_alt','min'),
                  hi=('consensus_alt','max'),ff=('consensus','first'),peers=('kind','size'))
    q=medians[['lo','hi','ff']]
    d['range']=d.period.map((q.max(axis=1)-q.min(axis=1)).round(8))
    d['peers']=d.period.map(medians.peers)
    d['archived_range']=d.period.map(v['range'])
    d['median_before']=d['range'].shift().expanding(min_periods=12).median()
    d['spread']=np.where(d['range'].notna()&d.median_before.notna(),
             np.where(d['range']>d.median_before,'wide','narrow'),'')
    idx=d.set_index('period')
    for j in (1,2,3):
        key=(pd.PeriodIndex(d.period,freq='M')-j).astype(str)
        vals=idx.reindex(key)
        assert ((vals.time_utc.to_numpy()<d.time_utc.to_numpy())|vals.time_utc.isna().to_numpy()).all()
        d[f'lag{j}']=vals.actual.to_numpy()
    d['mean3']=(d.lag1+d.lag2+d.lag3)/3
    d['trend']=np.select([d.mean3<0,d.mean3<=100,d.mean3>100],['negative','0_100','over_100'],'')
    d['joint']=np.where((d.trend!='')&(d.spread!=''),d.trend+'_'+d.spread,'')
    d['negative']=(d.actual<0).astype(float).where(d.actual.notna())
    d['tail']=(d.surprise.abs()>75).astype(float).where(d.surprise.notna())
    save('D3_dates',d)
    rows=[]
    scored=[]
    for span,g in slices(d):
        for kind in ('all','trend','spread','joint'):
            for key,a in ([('all',g)] if kind=='all' else g[g[kind]!=''].groupby(kind)):
                rows.append(dict(span=span,variable=kind,bucket=key,n=a.negative.count(),negative=a.negative.sum(),
                      p_negative=a.negative.mean(),polled=a['tail'].count(),large=a['tail'].sum(),p_large=a['tail'].mean(),
                      median_abs=a.surprise.abs().median()))
    save('D3_tails',rows)
    for r in d[(d.year>=2010)&d.actual.notna()].itertuples():
        hist=d[d.time_utc<r.time_utc]
        for event in ('negative','tail'):
            obs=getattr(r,event)
            base=hist[event].dropna()
            if not np.isfinite(obs):
                continue
            for rule in ('trend','spread','joint'):
                key=getattr(r,rule)
                prior_cases=hist[hist[rule]==key][event].dropna()
                if key and len(prior_cases)>=12:
                    scored.append(dict(event=event,rule=rule,day=r.day,year=r.year,period=r.period,bucket=key,
                           n=len(prior_cases),base_n=len(base),base_p=base.mean(),p=prior_cases.mean(),outcome=obs,
                           base_loss=(base.mean()-obs)**2,loss=(prior_cases.mean()-obs)**2))
    scoring(scored,'D3',f)


def run():
    c=read('c21/tables/component_dates',True)
    c.time_utc=utc(c.time_utc)
    c['day']=c.time_utc.dt.strftime('%Y-%m-%d')
    v=read('c21/tables/prior_vintages',True).query("vintage=='first'").copy()
    v.time_utc=utc(v.time_utc)
    family=Family('jobs')
    wage(c,v,family)
    unemployment(c,v,family)
    payroll(c,family)
    family.finish()


if __name__=='__main__':
    run()
