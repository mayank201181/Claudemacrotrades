"""Independent endpoint, turn and ranking checks. Monthly basket controls and same-side conditioning."""
from t06 import *
from states import panel
from condition import prelegs
R=pd.read_csv(T/'06_roster.csv',index_col='month')
hist=R[R.valid&~R.provisional]
assert len(hist)==252 and hist.selected.sum()==26
assert np.isclose(hist.gap.quantile(.90),hist.cut.iloc[0])
eia='https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls'
oil=pd.read_excel(io.BytesIO(get(eia,'t06_eia.xls')),sheet_name='Data 1',skiprows=2,index_col=0).iloc[:,0]
assert oil.index.is_unique and oil.index.is_monotonic_increasing
marks=audit('Brent Europe FOB USD/bbl',oil,eia,'EIA daily date','t06_brent')
write(pd.DataFrame([marks]),'brent_dates')
f=pd.read_csv(T/'06_outcomes.csv',parse_dates=['date','start'])
b=pd.read_csv(T/'06_baskets.csv')
z=[];legs=[]
for c,g in f.groupby('ccy'):
    usd=price(AS[c]);x=1/usd
    st=panel(usd,early=True)
    for r in g.itertuples():
        q=x.loc[r.start:r.date]
        assert q.notna().all() and np.isclose(100*(q.iloc[-1]/q.iloc[0]-1),r.local_pct)
        i=x.index.get_loc(r.date)
        for n in [5,20]:
            k='d'+str(n);v=getattr(r,k)
            seq=x.iloc[i:i+n+1]
            if len(seq)!=n+1 or seq.isna().any(): assert pd.isna(v);continue
            assert np.isclose(v,100*(seq.iloc[-1]/seq.iloc[0]-1))
            if seq.index[-1].year!=r.date.year:
                assert pd.notna(getattr(r,k+'_turn'))
                assert np.isclose(v,100*((1+getattr(r,k+'_dec')/100)*(1+getattr(r,k+'_jan')/100)-1))
        if r.group=='middle': continue
        prior=st.iloc[i-1]
        rec=dict(ccy=c,month=r.month,state_date=prior.name)
        for key,n in [('week',5),('month',21)]:
            legs.extend(prelegs(rec,prior,usd,key,prior.name,n,'pct'))
        z.append(dict(**rec,usd_week=prior.week,usd_month=prior.month,ma50=prior.ma50,ma200=prior.ma200,rv=prior.rv,y2w=prior.y2w))
write(pd.DataFrame(legs),'pre_turns')
q=f.merge(pd.DataFrame(z),on=['month','ccy'])
write(q[['month','ccy','group','state_date','usd_week','usd_month','ma50','ma200','rv','y2w']],'pool_setup')
o=[];stats=[]
for m,g in q.groupby('month'):
    s,t,chg=brent(oil,g.start.min(),g.date.min())
    row=dict(month=m,eia_start=s,eia_end=t,eia_pct=chg,weak_deficits=(g.loc[g.group=='weak','ca_pct_gdp']<0).sum())
    if s.year!=t.year:
        y=oil.loc[s:t];u=y[y.index.year==s.year].index[-1]
        row.update(eia_turn=u,to_dec=100*(oil[u]/oil[s]-1),from_dec=100*(oil[t]/oil[u]-1))
    o.append(row)
write(pd.DataFrame(o),'oil')
for n in (5,20):
    p=b[b.h.eq(n)].merge(pd.DataFrame(o),on='month').set_index('month')
    for label,subset in [('EIA up',p.eia_pct>0),('EIA flat/down',p.eia_pct<=0),('2+ weak deficits',p.weak_deficits>=2),('0–1 weak deficits',p.weak_deficits<2)]:
        for a in ('weak','strong','closure'):
            stats.append(summary(p.loc[p.selected&subset,a],p.loc[subset,a],a,n,label))
    for leg in ['weak','strong']:
        g=q[(q.month<'2026-12')&(q.group==leg)].copy()
        g.index=g.month+'-'+g.ccy
        for k in ['usd_week','usd_month','ma50','ma200','rv','y2w']:
            threshold=int(k=='rv')
            for sense,mask in [('above',g[k]>threshold),('not above',g[k]<=threshold)]:
                stats.append(summary(g.loc[g.selected&mask,'d'+str(n)],g.loc[mask,'d'+str(n)],k+' '+sense,n,leg))
        assert np.allclose(g.groupby('month')['d'+str(n)].agg(lambda x:x.mean(skipna=False)),p[leg],equal_nan=True)
m=pd.DataFrame(stats);write(m,'conditions')
print(m[(m.h==20)&(m.scope.isin(['EIA up','EIA flat/down','2+ weak deficits','0–1 weak deficits']) | ((m.scope=='weak')&m.metric.str.startswith('usd_week')))].iloc[:,:11].round(4).to_string(index=False))
now=pd.read_csv(T/'06_current.csv')
today=100*(1/(1+now.w21_usd_pct/100)-1)
print('current 21-mark dispersion',today.nlargest(3).mean()-today.nsmallest(3).mean())
