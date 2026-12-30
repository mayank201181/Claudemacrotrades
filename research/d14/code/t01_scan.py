"""D14 claims tabulations. The calendar is frozen independently in t01_calendar.py."""
import json
from hashlib import sha256
import numpy as np
import pandas as pd
from common import get
from t01_calendar import W, D, DAY, releases, save, RADAR

TAIL = [
 ('ff10','f78160bc8e8d25888dbe542bd02d068f16a1eb7c','ff_147027'),
 ('ff17','467fd17662287c016770f130c9bfde927bab3226','ff_147028')]
NOTICES = [
 ('md','https://raw.githubusercontent.com/recursiveduck/National-Threats-Local-Realities/595fc7e8a23559d33870daed7e36c6531f574e2e/README.md','2026-12-22'),
 ('ks','https://raw.githubusercontent.com/recursiveduck/cyber-incident-reference-guide/3b6e8ae52eedd01e3fc5a26fd26f0d5e653ff89c/README.md','Kansas Unemployment Insurance Intrusion'),
 ('2013','https://www.federalreserve.gov/monetarypolicy/fomcminutes20131030.htm','spillover effects from the government shutdown'),
 ('2019','https://www.federalreserve.gov/monetarypolicy/fomcminutes20190130.htm','shutdown')]
METRICS=['initial_claims','continued_claims']

def surprises():
    f=pd.read_csv(D/'01_events.csv',parse_dates=['date','week']).fillna({'flags':'','season':''})
    r=releases()
    assert f.date.equals(r.date)
    rec=[]
    for name,sha,key in TAIL:
        url='https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/'+sha+'/output/forexfactory_21days.json'
        b=get(url,name+'.json')
        rec.append([name,url,sha256(b).hexdigest()])
        row,=[a for a in json.loads(b)['events'] if a['id']==key]
        assert row['country']=='USD' and row['title']=='Unemployment Claims'
        r.loc[r.date.eq(row['date']),['actual','cons','prev','source']]=[row['actual'],row['consensus'],row['previous'],key]
    for name,url,phrase in NOTICES:
        b=get(url,'01_'+name+'.txt')
        assert phrase.lower() in b.decode().lower(),name
        rec.append([name,url,sha256(b).hexdigest()])
    save(pd.DataFrame(rec,columns=['source','url','sha256']),'supplement')
    for key in ('actual','cons','prev'):
        f[key]=r[key].astype(str).str.rstrip('Kk').astype(float)
    f['source']=r.source
    f['revision']=(f.prev.shift(-1)-f.actual).where(f.date.diff().shift(-1).dt.days.between(6,8))
    f['surprise']=f.actual-f.cons
    tv=pd.read_csv(W/'tv.csv')
    cc=tv[tv.title.eq('Continuing Jobless Claims')&tv.actual.notna()].copy()
    cc['date']=pd.to_datetime(cc.date.str[:10])
    assert cc.date.is_unique and cc.scale.eq('K').all()
    f=f.merge(cc[['date','actual','forecast']].rename(columns={'actual':'cc_actual','forecast':'cc_cons'}),how='left',on='date',validate='1:1')
    f['cc_surprise']=f.cc_actual-f.cc_cons
    for prefix in ['','cc_']:
        dif=f[prefix+'surprise']
        left=f.date.searchsorted(f.date-pd.DateOffset(years=3))
        hist=[dif.iloc[j:i].dropna() for i,j in enumerate(left)]
        f[prefix+'prior_n']=[len(h) for h in hist]
        f[prefix+'sd']=[h.std() if len(h)>=12 else np.nan for h in hist]
        f[prefix+'z']=dif/f[prefix+'sd'].replace(0,np.nan)
    assert f.surprise.isna().sum()==1
    save(f,'releases')
    return f

def vintages(f):
    v=pd.read_parquet(W/'vintages.parquet')
    c=pd.read_csv(D/'01_cases.csv',parse_dates=['date'])
    v=v.rename(columns={'release_date':'date'})
    # Quality exception: parser dates the January 2018 print on a Wednesday and weeks on a Friday.
    # Keep this single unmatched vintage separate and do not move it onto another date.
    save(v[~v.date.isin(f.date)&v.status.eq('estimated')].drop(columns=['source_sha256']),'unmatched')
    v=v[v.date.isin(f.date)].copy()
    # ETA539 later-vintage state evidence before the DOL vintage parser starts.
    # The California / Nevada window is fixed by the proxy roster.
    eta=pd.read_parquet(W/'eta539_snapshot.parquet')
    frames=[]
    for state in ['CA','NV']:
        item=eta.loc[eta.state.eq(state)].sort_values('week_ending').copy()
        for col in METRICS:
            item[col+'_change']=item[col].diff().where(item.week_ending.diff().dt.days.eq(7))
        subset=f[f['flags'].str.contains('pgrade proxy')][['date','week','surprise','z','revision']].copy()
        frames.append(subset.merge(item[['state','week_ending',*METRICS,'initial_claims_change','continued_claims_change']],left_on='week',right_on='week_ending',how='left'))
    save(pd.concat(frames,ignore_index=True),'2013_snapshot')
    comparisons=[]
    for metric in METRICS:
        w=v[v.metric.eq(metric)].copy()
        a=w[w.status.ne('revised')].copy().drop(columns=['source_sha256','source_table','metric'])
        p=w[w.status.eq('revised')][['state','date','week_ending','value']]
        a=a.merge(p.rename(columns={'value':'prior_revised','week_ending':'prior_week'}),on=['state','date'],how='left',validate='1:1')
        a['change_nsa']=a.value-a.prior_revised
        a=a.merge(p.rename(columns={'date':'revision_date','value':'next_revised'}),on=['state','week_ending'],how='left',validate='1:1')
        a['revision_nsa']=(a.next_revised-a.value).where((a.revision_date-a.date).dt.days.between(6,8))
        b=a[a.revision_nsa.notna()].copy()
        for mask,label in [(b.status.eq('estimated'),'estimated'),(b.status.eq('advance'),'advance'),(b.event_note.notna(),'hurricane note')]:
            comp=b.loc[mask,'revision_nsa']
            comparisons.append([metric,label,len(comp),int(comp.gt(0).sum()),comp.median(),comp.abs().median(),
                                len(b),int(b.revision_nsa.gt(0).sum()),b.revision_nsa.median(),b.revision_nsa.abs().median()])
        flagged=c.merge(a,how='left',on=['date','state'],validate='m:1').merge(f[['date','actual','cons','surprise','z','revision','cc_actual','cc_cons','cc_surprise','cc_z']],how='left',on='date',validate='m:1')
        save(flagged,'cases_'+metric)
        if metric==METRICS[0]:
            first=a[(a.date.eq('2026-12-10')) & a.state.isin(['MD','ME','KS','MO','NJ','TX','VA'])]
            print('last available state file',first[['state','value','prior_revised','change_nsa']].to_string(index=False))
            save(a[a.date.ge('2026-12-03')],'latest_initial')
        else:save(a[a.date.ge('2026-12-03')],'latest_continued')
    save(pd.DataFrame(comparisons,columns=['series','sample','n','up','median','abs_median','all_n','all_up','all_median','all_abs_median']),'revision_stats')

def scenarios():
    # Use the final Saturday of December, then contiguous Saturdays. Reindex each 53-area cross-section.
    eta=pd.read_parquet(W/'eta539_snapshot.parquet')
    assert eta.week_ending.max()==pd.Timestamp('2026-12-05')
    tv=pd.read_csv(W/'tv.csv')
    ic,=tv.loc[tv.date.str.startswith('2026-12-31')&tv.title.eq('Initial Jobless Claims'),'forecast']
    cc,=tv.loc[tv.date.str.startswith('2026-12-23')&tv.title.eq('Continuing Jobless Claims'),'actual']
    scenarios={'MD':['MD'],'ME':['ME'],'KS':['KS'],'MD+ME':['MD','ME'],'MD+KS':['MD','KS'],'MD+ME+KS':['MD','ME','KS']}
    # Mechanical state-size sensitivity for the current news inventory only.
    scenarios.update({code:[code] for code in ['MO','NJ','TX','VA']})
    scenarios['MD+MO+NJ+TX+KS']=['MD','MO','NJ','TX','KS']
    # Updated live exposure arithmetic only. This leaves the dated disruption study frozen.
    for code in ['CT','GA','MS','WI','PA','MI','LA','CO','SC','NY','UT','SD','TN']:
        scenarios[code]=[code]
    for k in ['MD+CT','MD+KS+CT','MD+ME+KS+CT','MD+ME+KS+CT+MS']:
        scenarios[k]=k.split('+')
    out=[]
    for metric,pivot in zip(METRICS,[ic,cc]):
        wide=eta.pivot(index='week_ending',columns='state',values=metric)
        assert wide.shape[1]==53
        for yr in range(2009,2026):
            end=pd.Timestamp(yr,12,31)
            end-=DAY*((end.weekday()-5)%7)
            for offset in range(-3,5):
                date=end+7*offset*DAY
                target=pd.Timestamp('2026-12-26')+7*(offset+(metric=='continued_claims'))*DAY
                actual_date=target+(4 if target==pd.Timestamp('2026-12-19') else 5)*DAY
                if actual_date>pd.Timestamp('2027-01-29'):continue
                week=wide.loc[date]
                assert week.notna().all()
                for ident,states in scenarios.items():
                    share=week.loc[states].sum()/week.sum()
                    out.append([metric,ident,yr,date,actual_date,week.sum(),week.loc[states].sum(),share*100,share*pivot])
    raw=pd.DataFrame(out,columns=['series','state','season','historical_week','target_release','total_nsa','state_nsa','share_pct','gross_at_anchor_k'])
    raw=raw[raw.target_release.ge('2026-12-17')].copy()
    save(raw,'shares')
    # Anchor current national SA but estimate historical SA multipliers from national first
    # prints over 53-area later-vintage NSA totals. These are conversion proxies, not DOL factors.
    q=raw[raw.season>=2021].copy()
    f=pd.read_csv(D/'01_releases.csv',parse_dates=['week']).dropna(subset=['week'])
    q['historic_first_k']=q.historical_week.map(f.set_index('week').actual).where(q.series.eq('initial_claims'))
    q['sa_multiplier']=q.historic_first_k*1000/q.total_nsa
    q['held_nsa_k']=q.gross_at_anchor_k/q.sa_multiplier
    assert q.loc[q.series.eq('initial_claims'),'sa_multiplier'].notna().all()
    # Different releases weight an NSA backlog differently. Preserve separate December and January legs.
    keys=['series','state','season']
    for year,suffix in [(2026,'dec'),(2027,'jan')]:
        q['partial']=q.held_nsa_k.where(q.target_release.dt.year.eq(year),0.)
        held=q.groupby(keys).partial.cumsum()-q.partial
        q['prior_'+suffix+'_k']=(held*q.sa_multiplier).where(q.target_release.dt.year.ge(year))
    q=q.drop(columns=['partial'])
    save(q,'stress_paths')
    summary=q.groupby(['series','state','target_release'],as_index=False).agg(n=('season','size'),avg_share_pct=('share_pct','mean'),
        min_pressure_k=('gross_at_anchor_k','min'),max_pressure_k=('gross_at_anchor_k','max'),
        max_prior_dec_k=('prior_dec_k','max'),max_prior_jan_k=('prior_jan_k','max'))
    save(summary,'stress')
    print(summary[summary.state.isin(['MD','MD+ME','MD+ME+KS'])&summary.target_release.between('2026-12-31','2027-01-14')].round(2).to_string(index=False))

def stats(f):
    groups={'all':f.date.notna(),'ordinary':f.group.eq('ordinary'),'ordinary |z|<1':f.z.abs().lt(1),
            'last Dec':f.season.eq('last Dec'),'first Jan':f.season.eq('first Jan'),
            'MD current':f.group.eq('MD current')}
    groups.update({k:f['flags'].str.split('|',regex=False).map(lambda seq:k in seq)
        for k in ['cutover','return1','return2','storm','footnote','upgrade proxy','postUpgrade proxy','estimated','postEstimate1','postEstimate2','shutdown','postShutdown']})
    groups.update({'low':f.z.le(-1),'high':f.z.ge(1)})
    def metrics(x):
        x=x.dropna()
        return [x.size,int((x>0).sum()),int((x<0).sum()),x.median() if len(x) else np.nan,x.abs().median() if len(x) else np.nan,x.mean()]
    def summarize(frame,fields,market):
        rows=[]
        for field in fields:
            data=frame.set_index('date')[field].reindex(f.date).reset_index(drop=True).where(f.cons.notna())
            full=metrics(data)
            ordinary=metrics(data[groups['ordinary']])
            for grp,mask in groups.items():
                rows.append([market,field,grp]+metrics(data[mask])+ordinary+full)
        cols=['n','up','down','median','abs_median','mean']
        return pd.DataFrame(rows,columns=['asset','measure','sample']+[p+c for p in ['', 'ordinary_','base_'] for c in cols])
    s=summarize(f,['surprise','cc_surprise','revision','z','cc_z'],'US')
    save(s,'surprise_stats')
    print(s[(s.measure=='surprise')].iloc[:,:9].round(2).to_string(index=False))
    m=pd.read_csv(D/'01_marks.csv',parse_dates=['date'])
    summ=pd.concat([summarize(frame,['m30','m60','release_close','hour_08_09','hour_08_close','D0','next'],asset) for asset,frame in m.groupby('asset')])
    save(summ,'market_stats')
    print(summ[summ['sample'].isin(['last Dec','first Jan','cutover'])&summ.measure.isin(['m30','m60','release_close'])].round(4).to_string(index=False))

if __name__=='__main__':
    f=surprises()
    vintages(f)
    scenarios()
    stats(f)
