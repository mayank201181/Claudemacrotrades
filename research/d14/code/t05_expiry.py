"""D14 §5. Additional held-to-expiry P&L. Same frozen triggers, synthetic last session on/before day 30."""
import numpy as np
import pandas as pd
from scipy.stats import binom
from t05 import market,signals,surface,window_iv,write,START,GRID,LABELS,EXTRAS
from markets import price


def current(x,t):
    g=x.index
    rows=[]
    s=price('^GSPC')
    v=x.VIX.values
    v9=x.VIX9D.values
    w=x.SKEW.values
    for day in ['2026-12-22','2026-12-23','2026-12-24']:
        i=g.get_loc(day)
        row=dict(date=g[i],prior5=g[i-5],spx=x.GSPC.iloc[i],ma50=s.rolling(50).mean().loc[day],
                 ma200_begin=g[i-199],ma200=s.rolling(200).mean().loc[day],annual_begin=g[i-251],
                 vix=v[i],vix_prior=v[i-5],vvix=x.VVIX.iloc[i],skew=w[i],skew_prior=w[i-5],v9=v9[i],
                 **t.loc[day,['vix5_pct','vvix_low','skew_p90','skew_rank_pct','A','B','C','ABC']].to_dict())
        px=np.array([i])
        for suffix,p in [('',.01),('_flat',0.),('_rare',.005)]:
            put,call=surface(np.ones(1),v[px],w[px],np.array([30]),p,np.ones(1,bool))
            row['put_bp'+suffix]=put.item()
            row['call_bp'+suffix]=call.item()
        for n in [5,10]:
            cut=g[-1].replace(day=31)
            end=GRID[i+n]
            d=(end-g[i]).days
            a=min(d,(cut-g[i]).days)
            iv=window_iv(v[i],v9[i],d)
            first=window_iv(v[i],v9[i],a)
            row['end'+str(n)]=end
            row['iv'+str(n)]=iv
            row['dec_days'+str(n)]=a
            row['dec_iv'+str(n)]=first
            row['jan_days'+str(n)]=d-a
            row['jan_forward_iv'+str(n)]=np.sqrt((d*iv**2-a*first**2)/(d-a)) if d>a else np.nan
        row['expiry']=GRID[GRID.searchsorted(g[i]+pd.Timedelta(30,'D'),side='right')-1]
        rows.append(row)
    write(pd.DataFrame(rows),'current')


def expiry(x,t,known,sig):
    g=x.index
    j=GRID.searchsorted(g+pd.Timedelta(days=30),side='right')-1
    i=np.where((j<len(g))&(g>=START))[0]
    j=j[i]
    assert (j>i).all()
    v=x.VIX.values
    w=x.SKEW.values
    s=x.GSPC.values
    cross=g[i].year!=g[j].year
    m=g.searchsorted(pd.to_datetime(g[i].year.astype(str)+'-12-31'),side='right')-1
    # Non-crossing rows have no split, so the fictitious mark is evaluated at entry and discarded.
    m=np.where(cross,m,i)
    mask=np.isfinite(w[np.minimum(i[:,None]+np.arange(31),j[:,None])]).all(axis=1)

    def mark(idx):
        return surface(s[idx]/s[i],v[idx],w[idx],(g[j]-g[idx]).days.values,.01,mask)

    put,call=mark(i)
    turn_p,turn_c=mark(m)
    out_p=10000*np.maximum(.95-s[j]/s[i],0)
    out_c=10000*np.clip(s[j]/s[i]-1,0,.05)
    data=[]
    summaries=[]
    for leg,keep,start,end,p0,c0,p1,c1 in [
            ('full',np.ones_like(mask),i,j,put,call,out_p,out_c),
            ('Dec',cross,i,m,put,call,turn_p,turn_c),
            ('Jan',cross,m,j,turn_p,turn_c,out_p,out_c)]:
        y=pd.DataFrame(dict(entry=g[i],expiry=g[j],leg=leg,leg_start=g[start],leg_end=g[end],sessions=end-start,
                            dte=(g[j]-g[i]).days,spx=100*(s[end]/s[start]-1),put_in=p0,call_in=c0,
                            put_out=p1,call_out=c1,put=p1-p0,call=c1-c0,nothing=0.))
        kept=keep & (y.entry.isin(sig.index).values|cross)
        data.append(y[kept])
        for key in LABELS+EXTRAS:
            valid=keep&mask&known[key].values[i]
            base=y[valid]
            stats=y[valid&t[key].values[i]]
            n=len(stats)
            row=dict(group=key,leg=leg,n=n,base_n=len(base),thin=0<n<10,
                     thin_dates=' '.join(stats.entry.dt.strftime('%Y-%m-%d')) if n<10 else '')
            for name in ['put','call','nothing']:
                a=stats[name]
                b=base[name]
                k=(a>0).sum()
                p=(b>0).mean()
                row.update({name+'_median':a.median(),'base_'+name+'_median':b.median(),
                            name+'_mean':a.mean(),'base_'+name+'_mean':b.mean(),name+'_hits':k,
                            name+'_rate':k/n if n else np.nan,'base_'+name+'_rate':p,
                            name+'_iid_tail':(binom.sf(k-1,n,p) if k>=n*p else binom.cdf(k,n,p)) if n else np.nan})
            summaries.append(row)
    book=pd.concat(data)
    groups=sig[LABELS].apply(lambda row:' '.join(row.index[row]),axis=1)
    book['groups']=book.entry.map(groups)
    for k in ['put','call']:
        q=book.pivot(index='entry',columns='leg',values=k).dropna()
        assert np.allclose(q['full'],q['Dec']+q['Jan'])
    write(book,'expiry_paths')
    write(pd.DataFrame(summaries),'expiry_summary')


if __name__=='__main__':
    x=market()[0]
    t,known,sig=signals(x)
    current(x,t)
    expiry(x,t,known,sig)
