"""Top-decile Asian FX dispersion, conditions observed around each completed month end."""
from t06_freeze import *
from t06_reserves import reserve_sets
from common import get, gitfile, CUT, audit
from paths import paths
from scipy.stats import binom
import csv,io,zipfile
BIS='https://data.bis.org/static/bulk/WS_CBPOL_csv_col.zip'
WEO='https://raw.githubusercontent.com/Teal-Insights/saisdata/03d715404db9e9ab10782eb5a39e8ee36c4ec19b/csv/weo_full.csv.gz'
RES='https://raw.githubusercontent.com/chaitanyaamayekar/INDIAN_ECONOMIC_SLOWDOWN_MONITOR/e05e7ad513008dce26f76a16cdd03dad6fdfe12e/data/raw/forex_reserves_raw.csv'
C54='392f7abc1493ba43be4a78aa095e8f3039d9786c'
ISO=dict(zip(CC,'KOR TWN THA SGP MYS IDN PHL IND'.split()))
def slopes():
    z=zipfile.ZipFile(io.BytesIO(get(BIS,'t06_bis.zip')))
    reader=csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]),encoding='utf-8'))
    dates=next(reader)
    slots=[i for i,s in enumerate(dates) if len(s)==10 and '2004-01-01'<=s<='2026-12-25' and s[4]=='-' and s[7]=='-']
    out={}; checks=[]
    for r in reader:
        if r[0]!='D' or r[2] not in [c[:2] for c in CC]+['US']:continue
        y=pd.to_numeric(pd.Series([r[i] for i in slots],index=pd.to_datetime([dates[i] for i in slots])),errors='coerce')
        checks.append(audit(r[2]+' policy',y,BIS,'BIS WS_CBPOL observation date','t06_policy_'+r[2]))
        out[r[2]]=y
    write(pd.DataFrame(checks),'policy_dates')
    return out
def policy(panel,c,start):
    if c[:2] not in panel:return pd.NaT,np.nan
    # A policy setting is in force across closures. Keep its dated source and cap age.
    s=panel[c[:2]]
    y=s.loc[start-pd.Timedelta(days=7):start]
    last=y.last_valid_index()
    return (last,y[last]) if last is not None else (pd.NaT,np.nan)
def brent(x,a,b):
    # Last settlement strictly before each reference day to avoid a later US close.
    i=x.index.searchsorted(a)-1;j=x.index.searchsorted(b)-1
    if i<0 or j<=i:return pd.NaT,pd.NaT,np.nan
    path=x.iloc[i:j+1]
    valid=path.notna().all() and (path>0).all()
    return x.index[i],x.index[j],100*(x.iloc[j]/x.iloc[i]-1) if valid else np.nan
def macro():
    ca=pd.read_csv(io.BytesIO(get(WEO,'t06_weo.gz')),compression='gzip')
    ca=ca[ca.indicator=='BCA_NGDPD'].set_index(['code','year']).value
    reserve=pd.read_csv(io.BytesIO(get(RES,'t06_inr')))
    assert reserve.foreign_exchange_reserve_type.eq('Total').all()
    reserve.index=pd.to_datetime(reserve.year.astype(str)+reserve.month,format='%Y%B').dt.to_period('M')
    assert reserve.index.is_unique
    reserve=reserve.value.sort_index()
    rules=pd.read_csv(io.BytesIO(gitfile(C54,'research/c54/rules.csv')),parse_dates=['news_date'])
    rules=rules[(rules.screen=='included')&(rules.local_direction=='stronger')&rules.ccy.isin(CC)]
    act=pd.read_csv(io.BytesIO(gitfile(C54,'research/c54/companions.csv')),parse_dates=['date'])
    act=act[(act.kind=='spot')&act.ccy.isin(CC)]
    write(act,'interventions')
    write(rules[['rule_id','news_date','ccy','family','series','link']],'rules')
    rr=reserve_sets(reserve)
    write(pd.DataFrame(rr).rename_axis('month').reset_index(),'reserves')
    return ca,rr,rules,act
def build():
    assert digest()=='f80f61d4471371e9079c1d399bc55036c323063205a4308731fc74b6481e8cf3'
    f=pd.read_csv(T/'06_formation.csv',parse_dates=['date','start'])
    rt=slopes();ca,reserves,rules,act=macro()
    oil=price('LIVE_BZ=F'); rows=[]
    for c,g in f[f.valid].groupby('ccy'):
        q=price(AS[c])
        res=reserves.get(c,{})
        post=paths(1/q,(4,19)).shift(-1)
        p=post.rename(columns={k:k.replace('d4','d5').replace('d19','d20') for k in post.columns})
        law=rules.loc[rules.ccy==c]
        intv=act.loc[act.ccy==c]
        for r in g.itertuples():
            t=r.date;m=pd.Period(r.month);a=r.start
            start,initial=policy(rt,c,a)
            end,level=policy(rt,c,t)
            ust,us=policy(rt,'US',t)
            o0,o1,oilpct=brent(oil,a,t)
            x=dict(month=r.month,date=t,start=a,ccy=c,asset=r.asset,group=r.group,selected=r.selected,
                   local_pct=r.local_pct,start_policy_date=start,end_policy_date=end,local_policy=level,
                   us_policy_date=ust,us_policy=us,rate_bp=100*(level-initial),ca_year=m.year-1,ca_pct_gdp=ca.loc[ISO[c],m.year-1],
                   brent_start=o0,brent_end=o1,brent_pct=oilpct,
                   rules=' '.join(law.loc[(law.news_date>a)&(law.news_date<=t),'rule_id']),
                   spot=' '.join(intv.loc[(intv.date>a)&(intv.date<=t),'date'].dt.strftime('%Y-%m-%d')),
                   res_usdm=res.get(m,np.nan),
                   res_chg_usdm=res.get(m,np.nan)-res.get(m-1,np.nan))
            if pd.notna(oilpct) and o0.year!=o1.year:
                part=oil.loc[o0:o1]
                close=part[part.index.year==o0.year].index[-1]
                x.update(brent_dec_close=close,brent_dec=100*(oil[close]/oil[o0]-1),brent_jan=100*(oil[o1]/oil[close]-1))
            for n in [5,20]:
                k='d'+str(n);d=p.loc[t];u=d[k+'_date']
                for suf in ['','_date','_px','_turn','_dec','_jan']:
                    x[k+suf]=d[k+suf]
                x[k+'_policy_proxy']=np.nan
                if pd.isna(d[k]): continue
                days=(u-t).days
                def gross(spot,nd):return 100*((1+spot/100)*(1+nd*level/36500)/(1+nd*us/36500)-1)
                x[k+'_policy_proxy']=gross(d[k],days)
                if pd.notna(d[k+'_turn']):
                    nd=(d[k+'_turn']-t).days
                    pre=gross(d[k+'_dec'],nd)
                    x[k+'_proxy_dec']=pre
                    x[k+'_proxy_jan']=100*((1+x[k+'_policy_proxy']/100)/(1+pre/100)-1)
                x[k+'_rule']=' '.join(law.loc[(law.news_date>t)&(law.news_date<=u),'rule_id'])
                x[k+'_spot']=' '.join(intv.loc[(intv.date>t)&(intv.date<=u),'date'].dt.strftime('%Y-%m-%d'))
                y,v=policy(rt,c,u);x[k+'_post_policy_date']=y;x[k+'_post_rate_bp']=100*(v-level)
            rows.append(x)
    z=pd.DataFrame(rows).sort_values(['month','group','ccy'])
    z['rule_flag']=z.rules.ne('').astype(float).where(z.ccy!='SGD')
    z['spot_flag']=z.spot.ne('').astype(float).where(z.ccy.isin(['IDR','TWD']))
    write(z,'outcomes')
    return z[z.month<'2026-12'].copy()
def basket(z):
    out=[]
    for (m,which),g in z.groupby(['month','selected']):
        for n in (5,20):
            k='d'+str(n)
            b=dict(month=m,selected=which,h=n)
            for leg in ('strong','weak','middle'):
                x=g[g.group==leg]
                b[leg]=x[k].mean(skipna=False)
                b[leg+'_ccy']=' '.join(x.ccy)
            b['closure']=b['weak']-b['strong']
            b['strong_reversal']=-b['strong']
            b['weak_rebound']=b['weak']
            b['leader']=('weak' if b['weak']>-b['strong'] else 'strong') if b['closure']>0 else ''
            out.append(b)
    p=pd.DataFrame(out)
    write(p,'baskets')
    return p
def summary(y,base,name,h,tag='basket'):
    y=y.dropna();base=base.dropna()
    n=len(y);k=int((y>0).sum());prob=(base>0).mean()
    tail=(binom.cdf(k,n,prob) if k<=n*prob else binom.sf(k-1,n,prob)) if n else np.nan
    return dict(scope=tag,metric=name,h=h,n=n,positive=k,median=y.median() if n else np.nan,mean=y.mean(),base_n=len(base),
                base_positive=int((base>0).sum()),base_median=base.median() if len(base) else np.nan,base_mean=base.mean(),
                thin='THIN' if 0<n<=10 else '',iid_tail=tail,months=' '.join(str(d) for d in y.index) if 0<n<=10 else '')
def report(z,p):
    out=[]
    for n in (5,20):
        b=p[p.h==n].set_index('month')
        for label in ['all','exclude 2008–09']:
            a=b if label=='all' else b[~b.index.str[:4].isin(['2008','2009'])]
            for k in ('strong','weak','closure'):
                out.append(summary(a.loc[a.selected,k],a[k],k,n,label))
            t=a[a.closure>0];leader=(t.leader=='weak').astype(float)
            out.append(summary(leader[t.selected],leader,'weak led among closures',n,label))
        for leg in ['strong','weak']:
            g=z[z.group==leg].copy()
            g.index=g.month+'-'+g.ccy
            key='d'+str(n)
            for k in [key,key+'_policy_proxy']:
                aa=g[k].notna()&g[key+'_policy_proxy'].notna()
                out.append(summary(g.loc[aa&g.selected,k],g.loc[aa,k],k,n,leg+' | matched proxy'))
            for factor in ['brent_pct','ca_pct_gdp','rate_bp','rule_flag','spot_flag','res_chg_usdm',key+'_post_rate_bp']:
                cuts=[(' > 0',g[factor]>0),(' <= 0',g[factor]<=0)] if factor!='res_chg_usdm' else [(' < 0',g[factor]<0),(' >= 0',g[factor]>=0)]
                for sign,where in cuts:
                    out.append(summary(g.loc[where&g.selected,key],g.loc[where,key],factor+sign,n,leg+' | local appreciation'))
            for c in CC:
                sub=g[g.ccy==c]
                out.append(summary(sub.loc[sub.selected,key],sub[key],c,n,leg+' | local appreciation'))
    ans=pd.DataFrame(out);write(ans,'comparison')
    print(ans[ans.scope=='all'].iloc[:,:11].to_string(index=False))
if __name__=='__main__':
    z=build();p=basket(z);report(z,p)
