"""One pending weekly observation per date. Implementations adapted from technicals.indicators.
Each pending observation branches from the state as of the *preceding* week.
No partial observation becomes an input to another week's recursion unless it closes that week.
"""
import numpy as np
import pandas as pd
from technicals.indicators import _seed_directional
from technicals.signals import _ema,_wilder


def recursive(h,l,c,atr,k,ends):
    """Parabolic SAR, supertrend, Sequential. Commit only the last branch."""
    out=np.zeros((3,len(c)))
    th=np.maximum(h,np.where(k>0,c[ends[k-1]],np.nan))
    tl=np.minimum(l,np.where(k>0,c[ends[k-1]],np.nan))
    td=(0,0,0,0,np.nan,np.nan,np.nan)
    for i in range(len(c)):
        j=k[i]
        if j<1: continue
        p=ends[j-1]
        if j==1:
            down=l[p]-l[i]
            long=not (down>0 and down>h[i]-h[p])
            af=0.02
            sar=l[p] if long else h[p]
            extreme=h[i] if long else l[i]
            past=i
        else:
            long,af,sar,extreme=ps
            past=p
        if (l[i]<=sar if long else h[i]>=sar):
            long=not long
            sar=min(extreme,l[past],l[i]) if long else max(extreme,h[past],h[i])
            extreme=h[i] if long else l[i]
            af=0.02
        elif (long and h[i]>extreme) or (not long and l[i]<extreme):
            extreme=h[i] if long else l[i]
            af=min(.2,af+.02)
        out[0,i]=1 if long else -1
        sar+=af*(extreme-sar)
        sar=min(sar,l[past],l[i]) if long else max(sar,h[past],h[i])
        if i==ends[j]: ps=long,af,sar,extreme
        if j>=10:
            mid=(h[i]+l[i])/2
            upper,lower=mid+3*atr[i],mid-3*atr[i]
            if j==10: top,base,bull=upper,lower,False
            else:
                top,base,bull=st
                if upper<top or c[p]>top: top=upper
                if lower>base or c[p]<base: base=lower
                if bull and c[i]<base: bull=False
                elif not bull and c[i]>top: bull=True
            if i==ends[j]: st=top,base,bull
            out[1,i]=1 if bull else -1
        if j<5: continue
        s,r,a,n,b,span,v=td
        delta,prev=c[i]-c[ends[j-4]],c[p]-c[ends[j-5]]
        side=1 if delta<0 else (-1 if delta>0 else 0)
        if side!=0 and side==s:r+=1
        elif (side==1 and prev>0) or (side==-1 and prev<0):s,r=side,1
        else:s,r=0,0
        buy,sell=r==9 and s==1,r==9 and s==-1
        if a and ((r==9 and s!=a) or (a==1 and tl[i]>b) or (a==-1 and th[i]<b)):a=n=0
        if r==9 or (a and s==a and r==22):
            top=max(th[i],th[ends[j-8:j]].max())
            bot=min(tl[i],tl[ends[j-8:j]].min())
            if not a or r==22 or span<=top-bot<=2*span:
                a,n,b,span,v=s,0,top if s==1 else bot,top-bot,np.nan
        if a:
            qualifies=c[i]<=l[ends[j-2]] if a==1 else c[i]>=h[ends[j-2]]
            if n==12:qualifies=qualifies and (l[i]<=v if a==1 else h[i]>=v)
            if qualifies:
                n+=1
                if n==8:v=c[i]
                if n==13:
                    buy,sell=buy or a==1,sell or a==-1
                    a=n=0
        if i==ends[j]:td=s,r,a,n,b,span,v
        out[2,i]=int(buy)-int(sell)
    return out.sum(axis=0)


def pending(d,k,ends,w,x,wmom,b):
    """Vectorised provisional readings, using seeded filters from completed weeks."""
    h=d.high.groupby(k).cummax().to_numpy()
    l=d.low.groupby(k).cummin().to_numpy()
    c=d.close.to_numpy()
    def prev(a,n=1):
        return np.where(k>=n,np.asarray(a)[np.maximum(0,k-n)],np.nan)
    def window(a,n):
        x=np.lib.stride_tricks.sliding_window_view(np.r_[np.full(n-1,np.nan),a[ends]],n)[k]
        x[:,-1]=a
        return x
    def avg(a,n): return window(a,n).mean(axis=1)
    def hi(n):return window(h,n).max(axis=1)
    def lo(n):return window(l,n).min(axis=1)
    def update(old,new,alpha):return (1-alpha)*prev(old)+alpha*new
    def ratio(a,den):
        return np.divide(a,den,out=np.zeros(len(k)),where=den!=0)
    def zone(a,v,u):return (a>u)*1.-(a<v)*1.
    def end(a):return pd.Series(a[ends])
    def atr(a,n):
        sm=update(x['atr'+str(n)],a,1/n)
        return np.where(k==n,avg(a,n),sm)
    p=prev(w.close)
    tr=np.maximum.reduce([h-l,abs(h-p),abs(l-p)])
    m5,m35=avg(c,5),avg(c,35)
    trend=np.sign(np.round(m5-m35,11))
    band=b*avg(tr,20)
    old=prev(wmom)
    mom=np.select([c<prev(w.low.rolling(5).min()),c>prev(w.high.rolling(5).max()),
                   c<m5-band,c>m5+band,(old==-2)&(c>m5),(old==2)&(c<m5)],
                   [-2,2,-1,1,-1,1],default=old)
    mom=np.where(k<34,0,mom)
    change=c-p
    g=np.maximum(change,0); loss=np.maximum(-change,0)
    up=update(_wilder(end(g),14),g,1/14)
    down=update(_wilder(end(loss),14),loss,1/14)
    rs=ratio(100*up,up+down)
    fast=update(_ema(w.close.where(w.close.rolling(15).count()==15),12),c,2/13)
    mac=fast-update(_ema(w.close,26),c,2/27)
    hist=mac-update(x['macd_signal'],mac,2/10)
    m20,m50,m200=avg(c,20),avg(c,50),avg(c,200)
    ema20=update(x['ema20'],c,2/21)
    ema50=update(x['ema50'],c,2/51)
    sd=window(c,20).std(axis=1)
    a10=atr(tr,10)
    vote=zone(rs,30,70)+np.sign(hist)+zone(c-m20,-2*sd,2*sd)
    for n in [20,55,52]:
        vote+=np.sign(c-(prev(x['hi'+str(n)])+prev(x['lo'+str(n)]))/2)
    vote+=np.sign(m50-m200)+np.sign(m5-m35)
    ca,cb=prev(x['lead_a'],26),prev(x['lead_b'],26)
    tk=(hi(9)+lo(9))/2-(hi(26)+lo(26))/2
    chik=c-prev(w.close,26)
    vote+=((c>np.maximum(ca,cb))&(tk>0)&(chik>0))*1.-((c<np.minimum(ca,cb))&(tk<0)&(chik<0))*1.
    ph,pl=prev(w.high),prev(w.low)
    sweep=(l<pl)&(h>ph)
    vote+=sweep*zone(c,pl,ph)+((l<pl)&(c>p))*1.-((h>ph)&(c<p))*1.
    fk=ratio(100*(c-lo(14)),hi(14)-lo(14))
    vote+=zone(avg(fk,3),20,80)
    rise,fall=h-ph,pl-l
    plus=np.where(k==0,np.nan,np.where((rise>fall)&(rise>0),rise,0))
    minus=np.where(k==0,np.nan,np.where((fall>rise)&(fall>0),fall,0))
    def dm(a):return update(_seed_directional(end(a)),a,1/14)
    di1=ratio(100*dm(plus),dm(tr));di2=ratio(100*dm(minus),dm(tr))
    dx=ratio(100*abs(di1-di2),di1+di2)
    adx=update(x['adx14'],dx,1/14)
    vote+=np.sign(di1-di2)*(adx>25)
    vote+=recursive(h,l,c,a10,k,ends)
    vote+=np.sign(ema20-ema50)+np.sign(c-m200)+zone(ratio(c-ema20,a10),-2,2)
    typ=(h+l+c)/3
    avgtyp=avg(typ,20)
    dev=abs(window(typ,20)-avgtyp[:,None]).mean(axis=1)
    vote+=zone(ratio(typ-avgtyp,.015*dev),-100,100)
    vote+=zone(ratio(-100*(hi(14)-c),hi(14)-lo(14)),-80,-20)
    vote+=np.sign(c-prev(w.close,52))
    return np.column_stack([trend,mom,np.where(k>=199,vote,np.nan),
                            np.where(k>=34,np.sign(hist),np.nan),np.where(k>=34,np.sign(rs-50),np.nan)])
