"""Timing checks and concentration tests. All are descriptive."""
from contrasts import *
def quantiles(y,w):
    o=np.argsort(y)
    a=(1/np.bincount(w)[w])[o].cumsum()
    return y[o[np.searchsorted(a,a[-1]*np.array([.25,.5,.75]))]]
def lag(panel):
    x=panel.x; w=panel.w; t=panel.t; c=x.close.values
    initial=(panel.L*t<0)&(x.W_last_mom_sign.values*t<0)
    # Fresh weekly turns observed at release. Non-change weeks are retained when counting quiet bars.
    strict={}
    for k in ['mom','trend']:
        s=x['W_last_'+k+'_sign'].values
        new=np.zeros(len(x))
        for _,f in x.groupby('segment'):
            pub=f.index[f.pub].values
            cand=turns_unthinned(s[pub])
            last=-10
            for i in pub[cand]:
                if i-last>=5:new[i]=s[i];last=i
        for sign in [1,-1]:
            idx=np.arange(len(s))
            strict[k,sign]=pd.Series(np.where(new==sign,idx,np.nan)).bfill().values-idx
    out=[]; hold=[]
    lagref=pd.read_csv(B/'lag.csv')
    for h in (20,40,60):
        ok=initial&x.groupby('segment').late.shift(-h).eq(x.late).values
        for frame,clock in [('W_last','sign'),('W_now','running_same_dates'),('W_last','strict')]:
            for target in ['mom','trend']:
                name=frame+'_'+target
                time=np.where(t>0,x[name+'_up'],x[name+'_dn']) if clock!='strict' else np.where(t>0,strict[target,1],strict[target,-1])
                for g,mask in [('all',ok)]+[(g,ok&(panel.cls==g)) for g in panel.classes]:
                    for period,when in zip(periods,panel.period):
                        ix=np.flatnonzero(mask&when)
                        hit=time[ix]<=h
                        m,infl,_,active=avg(hit,w[ix])
                        ids=ix[hit];dt=time[ids].astype(int)
                        q=quantiles(dt,w[ids])
                        def mean(v):return avg(v,w[ids])[0]
                        move=(c[ids+np.maximum(1,dt)]-c[ids+1])*t[ids]/x.u.values[ids]
                        finish=(c[ids+h]-c[ids+1])*t[ids]/x.u.values[ids]
                        pos=finish>0
                        key=(lagref.period==period)&(lagref['class']==g)&(lagref.h==h)&(lagref.cohort=='both_opposed')&(lagref.clock==clock)&(lagref.frame=='W_last')&(lagref.target==target)
                        orig=lagref[key].iloc[0]
                        out.append(dict(period=period,group=g,frame=frame,clock=clock,target=target,h=h,n=len(ix),weeks=active.sum(),raw_hits=len(ids),
                           rate=m,first=orig.follows_rate,difference=m-orig.follows_rate,se=hac(infl),q25=q[0],median=q[1],q75=q[2],
                           inception=avg(time[ix]==0,w[ix])[0],confirm=mean(move),end=mean(finish),cost=mean(panel.cost[ids]),
                           finish_positive=mean(pos),fraction=quantiles(move[pos]/finish[pos],w[ids[pos]])[1]))
    write(out,'timing.csv')
    # Look up the publication of the hit week itself. Its first day can
    # also publish the prior shortened week, which is a different signal.
    tails=x.groupby(['segment','week']).tail(1).index.values
    pub=tails+(~x.fri.values[tails])
    for period,when in zip(periods,panel.period):
        ix=np.flatnonzero(initial&when&x.complete.values)
        m=x.W_last_mom_sign.values;dt=np.where(t>0,x.W_now_mom_up,x.W_now_mom_dn)
        running=ix[dt[ix]<=20];first=running+dt[running].astype(int)
        k=np.searchsorted(tails,first)
        end=np.minimum(len(x)-1,pub[k])
        valid=(pub[k]<len(x))&(x.segment.values[end]==x.segment.values[first])&(panel.late[end]==panel.late[first])
        for tag,ind,v in [('running',ix,dt[ix]<=20),('retracted',running[valid],m[end[valid]]!=t[running[valid]]),
                    ('interim_retracted',running[valid&(first!=end)],(m[end]!=t[running])[valid&(first!=end)]),
                    ('still',ix,m[ix+20]==t[ix]),('trend_end',ix,x.W_last_trend.values[ix+20]==t[ix])]:
            a,s,_,use=avg(v,w[ind])
            hold.append(dict(period=period,measure=tag,events=len(ind),weeks=use.sum(),count=v.sum(),rate=a,se=hac(s)))
    write(hold,'persistence_C.csv')
def turns_unthinned(s):
    nz=np.flatnonzero(s)
    js=nz[1:][s[nz[:-1]]!=s[nz[1:]]]
    keep=np.zeros(len(s),bool)
    for i in js:
        if i>=37 and s[i] not in s[i-3:i]:keep[i]=True
    return keep
def concentration(panel):
    x=panel.x;w=panel.w;t=panel.t;rows=[]
    for g in ['yields','metals','indices','dollar_pairs']:
        big='JP10Y' if g=='yields' else 'GOLD' if g=='metals' else 'NDX' if g=='indices' else 'USDJPY'
        years=panel.yr
        ok=(panel.cls==g)&panel.late
        peak=2022 if g=='yields' else 2025
        ex=~np.isin(years,[2021,2022,2023])
        rest=panel.mkt!=big
        for p in [2]:
            a=panel.design(p);b=panel.design(p,'slow')
            common=ok&panel.eligible(a)&panel.eligible(b)
            cases={'base':ok,'ex_peak_and_market':rest&(years!=peak),'ex_21_23_and_market':rest&ex,'only_peak_and_market':~rest&(years==peak),
                   'ex_2019_2022':~np.isin(years,[2019,2022]),'ex_2025_2026':years<2025,
                   'no_2022_or_2025':~np.isin(years,[2022,2025]),'disagree':a[0]!=b[0],
                   'USD_verified':x.verified.values,'ex_Asia_close':~x.market.isin('N225 HSI KOSPI TAIEX NIFTY STI ASX200 JP10Y'.split()).values}
            for direction in [0,1,-1]:
                for tag,cut in cases.items():
                    ix=np.flatnonzero(common&cut&((t==direction) if direction else True))
                    if not len(ix):continue
                    for v,f in [('week',a),('slow',b)]:
                        stats,s=panel.stat(p,f,ix)
                        neg=ix[f[0][ix]<0]
                        if not len(neg):continue
                        y=f[2][neg];net=y-panel.cost[neg]
                        med=quantiles(net,w[neg])[1]
                        # symmetric clip to one 20-session two-sigma barrier
                        clip=np.clip(y,-2*np.sqrt(20),2*np.sqrt(20))-panel.cost[neg]
                        trimmed=avg(clip,w[neg])[0]
                        rows.append(dict(group=g,direction=direction,sample=tag,judge=v,**stats,against_median_net=med,against_clipped_net=trimmed))
    write(rows,'concentration.csv')
def clocks(panel):
    x=panel.x;rows=[]
    for m,f in x.groupby('market'):
        q=f.fri
        rows.append(dict(market=m,group=f['class'].iloc[0],n=len(f),segments=f.segment.nunique(),max_gap=f.date.diff().dt.days.max(),
            NY=f.NY.sum(),proxy_fx=(f.fx&~f.NY).sum(),NY1000=f.verified.sum(),real=f.real.sum(),weekend=(f.date.dt.day_of_week>4).sum(),
            jan1_dec25=(((f.date.dt.month==1)&(f.date.dt.day==1))|((f.date.dt.month==12)&(f.date.dt.day==25))).sum(),
            friday=q.sum(),short_released=f.short.sum(),nonrelease_changes=sum(((f[k].ne(f[k].shift()))&(~f.pub)&f.segment.eq(f.segment.shift())).sum() for k in ['W_last_mom','W_last_trend','W_last_vote']),
            friday_diff=sum((q&(f['W_last_'+k]!=f['W_now_'+k])).sum() for k in ['mom','trend','vote']),
            mom_turns=(f.turn_mom!=0).sum(),vote_turns=(f.turn_vote!=0).sum(),last=f.date.max().date()))
    write(rows,'clock_C.csv')
if __name__=='__main__':
    p=Panel();clocks(p);lag(p);concentration(p)
