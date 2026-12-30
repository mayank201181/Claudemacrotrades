"""D14 §5. Model marks at the index signal close and after 5 and 10 NY cash sessions."""
from t05_freeze import OUT, GRID, START, LABELS, EXTRAS, flags, market, read, write, CLOSURES
from hashlib import sha256
import numpy as np
import pandas as pd
from scipy.special import ndtr,ndtri
from scipy.stats import binom


def bs(f,k,s,side):
    d1=np.log(f/k)/s+.5*s
    return side*(f*ndtr(side*d1)-k*ndtr(side*(d1-s)))


def fit(v,skew,days,p=.01):
    # Gaussian mixtures in log returns. The two common-variance locations are
    # separated by d. Match SKEW third standardized moment and VIX log contract.
    q=1-p
    k=(100-skew)/10
    f=(abs(k)*np.sqrt(p*q)/(q-p))**(2/3)
    assert np.nanmax(f)<1
    sep=-np.sign(k)*np.sqrt(f/(q*p))
    target=.5*(v/100)**2*days/365
    lo,hi=np.zeros_like(target),np.full_like(target,2.)
    for _ in range(42):
        z=(lo+hi)/2
        d=z*sep
        l=np.log(q*np.exp(p*d)+p*np.exp(-q*d))+.5*z*z*(1-f)
        lo,hi=np.where(l<target,z,lo),np.where(l>=target,z,hi)
    s=z*np.sqrt(1-f)
    hi_f,lo_f=np.exp(p*d-target+.5*s*s),np.exp(-q*d-target+.5*s*s)
    assert np.nanmax(abs(q*hi_f+p*lo_f-1))<1e-10
    assert np.nanmax(abs(p*q*(p-q)*d**3/z**3-k))<1e-8
    return hi_f,lo_f,s


def surface(spot,v,skew,days,p,mask):
    if p:
        h,l,s=fit(v,skew,days,p)
        def leg(k,side):
            return ((1-p)*bs(spot*h,k,s,side)+p*bs(spot*l,k,s,side))*1e4
    else:
        def leg(k,side):
            return bs(spot,k,v/100*np.sqrt(days/365),side)*1e4
    put=leg(.95,-1)
    spread=leg(1,1)-leg(1.05,1)
    assert np.nanmin(put)>-1e-6 and np.nanmin(spread)>-1e-6 and np.nanmax(spread)<500.00001
    return np.where(mask,put,np.nan),np.where(mask,spread,np.nan)


def window_iv(v,v9,d):
    # Total variance interpolation; hold 9D vol flat for shorter intervals.
    w=np.maximum(0,d-9)/21
    return np.where(d<=9,v9,np.sqrt(((1-w)*9*v9**2+w*30*v**2)/np.maximum(1,d)))


def outcomes(x,a,b,ref,ref_end,h):
    # a,b delimit the leg. ref,ref_end fix the original trade and clock.
    s,v,w,v9=(x[k].values for k in ['GSPC','VIX','SKEW','VIX9D'])
    t=x.index
    j=np.minimum(a[:,None]+np.arange(h+1),b[:,None])
    r=s[j]
    d=(t[b]-t[a]).days.values
    n=b-a
    sq=(np.diff(np.log(r),axis=1)**2).sum(axis=1)
    rv=np.where(n,100*np.sqrt(252*sq/np.maximum(1,n)),np.nan)
    rv_act=np.where(n,100*np.sqrt(365*sq/np.maximum(1,d)),np.nan)
    iv=window_iv(v[a],v9[a],d)
    dd=100*(r/np.maximum.accumulate(r,axis=1)-1).min(axis=1)
    vals=dict(entry=t[ref],h=h,end=t[ref_end],start_leg=t[a],end_leg=t[b],sessions=n,calendar_days=d,
              spx_start=s[a],spx_end=s[b],spx=100*(s[b]/s[a]-1),dd=dd,worst=100*(r.min(axis=1)/s[a]-1),
              vix=v[a],vix_end=v[b],vix_change=v[b]-v[a],vix_pct=100*(v[b]/v[a]-1),
              vix_high=v[j].max(axis=1),rv=rv,gap=rv-v[a],rv_act=rv_act,iv_match=iv,gap_match=rv_act-iv)
    # A missing SKEW observation invalidates the skew-model path at that horizon.
    mask=np.isfinite(w[np.minimum(ref[:,None]+np.arange(h+1),ref_end[:,None])]).all(axis=1)
    for suffix,p in [('',.01),('_rare',.005),('_flat',0.)]:
        marks=[]
        for ind in [a,b]:
            rem=30-(t[ind]-t[ref]).days.values
            assert rem.min()>0
            marks.append(surface(s[ind]/s[ref],v[ind],w[ind],rem,p,mask if p else np.ones_like(mask)))
        for kind,i in [('put',0),('call',1)]:
            vals[kind+suffix+'_in']=marks[0][i]
            vals[kind+suffix+'_out']=marks[1][i]
            vals[kind+suffix]=marks[1][i]-marks[0][i]
    vals['nothing']=0.
    return pd.DataFrame(vals)


def quote_proxy():
    q=pd.read_csv(read('lonb3k_skew_history.csv'),parse_dates=['date','expiry'])
    spy=q[q.asset.eq('S&P 500') & q.tenor_target.eq(30) & q.date.ge('2026-12-23') & q.date.le('2026-12-24')].copy()
    assert len(spy)==2 and spy.expiry.nunique()==1 and not spy.stale.any()
    init=spy.spot.iloc[0]
    output=[]
    for row in spy.itertuples():
        iv=np.array([row.put10,row.put25,row.atm_iv,row.call25,row.call10])/100
        s=iv*np.sqrt(row.days/365)
        m=-ndtri([.9,.75,.5,.25,.1])*s+.5*s**2
        m[2]=0
        assert np.all(np.diff(m)>0)
        f=row.forward/init
        strikes=np.array([.95,1.,1.05])
        target=np.log(strikes/f)
        interpolated=np.interp(target,m,iv)
        p,c1,c2=bs(f,strikes,interpolated*np.sqrt(row.days/365),np.array([-1,1,1]))*1e4
        output.append(dict(date=row.date,expiry=row.expiry,dte=row.days,spot=row.spot,fwd=row.forward,
                           underlying=row.proxy,quotes=row.n_quotes,original_spot=init,
                           iv95=interpolated[0]*100,iv100=interpolated[1]*100,iv105=interpolated[2]*100,
                           flat_extrapolation=','.join(str(k) for k,z in zip(strikes,target) if z<m[0] or z>m[-1]),
                           put_bp=p,spread_bp=c1-c2))
    out=pd.DataFrame(output)
    for k in ['put_bp','spread_bp']:
        out[k+'_pnl']=out[k]-out[k].iloc[0]
    write(out,'spy_proxy')


def signals(x):
    for name,digest in [('events','4373297f57d574c9cf026f2d96a7ea457cf807a3ca6217de736357dfb569f9b3'),
                        ('signals','95a9426c1e0c26590b8cd76568bea69864f1827e98cdb83ab346a39fe0090348'),
                        ('scheduled','aea38fe287d9ddd60661c8167f79b3b3742c57ffbd23f0ce9c6e7fa5b9aa03fb')]:
        assert digest==sha256((OUT/f'05_{name}.csv').read_bytes()).hexdigest()
    t=flags(x)
    dt=pd.read_csv(OUT/'05_scheduled.csv',parse_dates=['date'])
    for name,f in [('shock',dt),('major',dt[dt.release.ne('minutes')])]:
        i=f.date.searchsorted(x.index,side='right')
        t[name]=(pd.DatetimeIndex(f.iloc[i].date)-x.index).days<=10
    t['holiday']=x.index.to_period('W-FRI').isin(CLOSURES.dt.to_period('W-FRI'))
    all_known=t.all_known
    known=dict.fromkeys(LABELS+EXTRAS,all_known)
    known.update(A=t.A.notna(),B=t.B_known,C=t.C_known,AB=t.B_known,AC=t.C_known,
                 cluster=all_known.rolling(5).sum().eq(5),ABC_expanding=t.B_known&x.SKEW.rolling(6).count().eq(6),
                 C_enter=t.C_known&t.C_known.shift(5,fill_value=False),
                 ABC_enter=all_known&t.C_known.shift(5,fill_value=False))
    sig=pd.read_csv(OUT/'05_signals.csv',index_col='date',parse_dates=['date'])
    checked=sig.columns.intersection(t.select_dtypes('bool').columns)
    assert t.loc[sig.index,checked].equals(sig[checked])
    for k in LABELS+EXTRAS:
        assert sig.index[sig[k]].equals(t.index[t[k]&t.index.to_series().ge(START)])
        assert known[k][sig.index[sig[k]]].all()
    return t,pd.DataFrame(known),sig


METRICS=['spx','dd','worst','vix','vix_end','vix_change','vix_pct','vix_high',
         'rv','gap','rv_act','iv_match','gap_match','put_in','call_in','put','call',
         'put_flat','call_flat','put_rare','call_rare','nothing']
TESTS=['spx','dd','vix_change','gap','gap_match','put','call']


def aggregate(a):
    # NumPy summaries are columnwise. Some calendar/condition subsets are empty.
    x=a[METRICS].to_numpy()
    out=dict(n=len(a))
    for key,z in zip(METRICS,x.T):
        z=z[np.isfinite(z)]
        out[key+'_med']=np.median(z) if len(z) else np.nan
        if key in ['gap','gap_match','put','call']:
            out[key+'_n']=len(z)
        if key.startswith(('put','call','nothing')):
            out[key+'_mean']=z.mean() if len(z) else np.nan
        if key in TESTS:
            hits=(z<=-2).sum() if key=='dd' else (z>0).sum()
            out[key+'_hits']=hits
            out[key+'_rate']=hits/len(z) if len(z) else np.nan
    return out


def summarise(t,known,outs,h,leg):
    grid=pd.DatetimeIndex(outs.entry)
    flags=t.loc[grid]
    status=known.loc[grid]
    strata=dict(all=np.ones(len(grid),bool))
    if leg=='full' and h!=1:
        for k in ['holiday','shock','major']:
            for v in [True,False]:
                strata[k+'='+str(int(v))]=flags[k].eq(v).values
        for a in [True,False]:
            for b in [True,False]:
                strata[f'holiday={int(a)},shock={int(b)}']=(flags.holiday.eq(a)&flags.shock.eq(b)).values
    result=[]
    for name in LABELS+EXTRAS:
        if h==1 and name not in ['ABC','AB']:
            continue
        for split,mask in strata.items():
            eligible=status[name].values&mask
            chunk=outs[eligible&flags[name].values]
            counter=outs[eligible]
            sample,base=aggregate(chunk),aggregate(counter)
            row=dict(group=name,h=h,leg=leg,split=split,thin=0<len(chunk)<10,
                     thin_dates=' '.join(chunk.entry.dt.strftime('%Y-%m-%d')) if len(chunk)<10 else '')
            for k in sample:
                row[k]=sample[k]
                row['base_'+k]=base[k]
            for k in TESTS:
                n=sample.get(k+'_n',len(chunk))
                p=base[k+'_rate']
                hit=sample[k+'_hits']
                row[k+'_iid_tail']=(binom.sf(hit-1,n,p) if hit>=n*p else binom.cdf(hit,n,p)) if n else np.nan
            result.append(row)
    return result


def turns(x,t,sig):
    g=x.index
    # Split the five-session formation changes for all year turns.
    j=np.where((g>=START)&(g.year!=np.roll(g.year,5)))[0]
    i=j-5
    m=g.searchsorted(pd.to_datetime(g[i].year.astype(str)+'-12-31'),side='right')-1
    out=[]
    for a,b,leg in [(i,m,'Dec'),(m,j,'Jan')]:
        d=dict(signal=g[j],leg=leg,begin=g[a],end=g[b],n=b-a)
        for k in ['GSPC','VIX','VVIX','SKEW']:
            vals=x[k].to_numpy()
            d[k+'_start']=vals[a]
            d[k+'_end']=vals[b]
            d[k+'_pct']=100*(vals[b]/vals[a]-1)
        out.append(pd.DataFrame(d))
    write(pd.concat(out),'formation_legs')
    current=[]
    for date in sig.index[sig.index>='2026-12-23']:
        for h in [1,5,10]:
            end=GRID[GRID.get_loc(date)+h]
            boundary=pd.Timestamp('2026-12-31')
            dates=[date,boundary,end] if end>boundary else [date,end]
            for a,b in zip(dates,dates[1:]):
                current.append(dict(entry=date,h=h,start_leg=a,end_leg=b,n=GRID.get_loc(b)-GRID.get_loc(a),
                                    known=b<=g[-1],groups=' '.join(k for k in LABELS if t.at[date,k])))
    write(pd.DataFrame(current),'clock')


def main():
    x=market()[0]
    t,known,sig=signals(x)
    turns(x,t,sig)
    quote_proxy()
    rows,paths,parts=[],[],[]
    for h in [1,5,10]:
        g=x.index
        i=np.arange(g.searchsorted(START),len(g)-h)
        j=i+h
        z=outcomes(x,i,j,i,j,h)
        rows.extend(summarise(t,known,z,h,'full'))
        keep=z.entry.isin(sig.index if h!=1 else sig.index[sig.AB])
        paths.append(z[keep])
        if h==1:
            continue
        cross=g[i].year!=g[j].year
        i,j=i[cross],j[cross]
        m=g.searchsorted(pd.to_datetime(g[i].year.astype(str)+'-12-31'),side='right')-1
        first=outcomes(x,i,m,i,j,h)
        second=outcomes(x,m,j,i,j,h)
        assert np.allclose((1+first.spx/100)*(1+second.spx/100),1+z.loc[cross,'spx']/100)
        for k in ['put','call','put_flat','call_flat','put_rare','call_rare','vix_change']:
            assert np.allclose(first[k]+second[k],z.loc[cross,k],equal_nan=True)
        for side,a in [('Dec',first),('Jan',second)]:
            a['leg']=side
            a['signal']=a.entry.isin(sig.index)
            a['groups']=a.entry.map(sig[LABELS].apply(lambda row:' '.join(row.index[row]),axis=1))
            parts.append(a)
            rows.extend(summarise(t,known,a,h,side))
    write(pd.DataFrame(rows),'summary')
    write(pd.concat(paths).merge(sig[LABELS+EXTRAS+['holiday','shock','major']],left_on='entry',right_index=True),'paths')
    write(pd.concat(parts),'turns')


if __name__=='__main__':
    main()
