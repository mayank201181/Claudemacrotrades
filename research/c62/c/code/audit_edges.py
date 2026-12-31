"""Check residual discrepancies in units of thresholds, without saving prices."""
from contrasts import *
def main():
    p=Panel();x=p.x
    b=pd.read_csv(L/'events_B.csv.gz')
    rows=[]
    for i in np.flatnonzero(b.W_now_mom.notna()&(b.W_now_mom!=x.W_now_mom)):
        sub=x.iloc[i-160:i+1]
        bar=sub.groupby('week').agg({'close':'last','high':'max','low':'min'})
        c=bar.close;h=bar.high;l=bar.low
        tr=np.maximum(h,c.shift())-np.minimum(l,c.shift())
        w=tr.iloc[-20:].mean()*(.5 if x.fx[i] else .25)
        d=c.iloc[-1]-c.iloc[-5:].mean()
        err=[abs(d),abs(d+w),abs(d-w)]
        rows.append(dict(date=x.date[i].date(),market=x.market[i],which=['mean','lower','upper'][np.argmin(err)],
                         distance_in_U=min(err)/x.u[i],first=b.W_now_mom[i],second=x.W_now_mom[i]))
    write(rows,'thresholds.csv')
    donors=[]
    for i in np.flatnonzero(np.abs(b.p10_match-p.info['last_donor'])>1e-9):
        valid=(x.segment==x.segment[i])&(x.index<=i-61)&(p.t==0)&(x.D_trend==x.D_trend[i])&(p.info['last_risk']==p.info['last_risk'][i])
        order=(x.dist[valid]-x.dist[i]).abs().sort_values(kind='stable')
        for n,(j,r) in enumerate(order.iloc[:8].items(),1):
            donors.append(dict(query=x.date[i].date(),market=x.market[i],rank=n,date=x.date[j].date(),distance_U=r,follow=p.info['last_hit'][j]))
    write(donors,'nearest.csv')
    a=pd.read_csv(A/'by_class.csv')
    rows=[]
    for test in ['P7','P8','P9']:
        k=int(test[1]);base=p.design(k)
        for era,mask in zip(periods,p.period):
            for g in p.classes:
                ref=a[(a.test==test)&(a.group==g)&(a.measure=='raw')&(a.period==era)].iloc[0]
                i=np.flatnonzero(p.eligible(base)&mask&(p.cls==g))
                r,_=p.stat(k,base,i)
                rows.append(dict(test=test,period=era,group=g,first_with=ref.with_events,second_with=r['left_n'],
                              first_against=ref.against_events,second_against=r['right_n'],first_gap=ref.gross_gap,second_gap=r['gap']))
    write(rows,'vote_C.csv')
    extra=[]
    for k,g in [(10,'asian_fx'),(12,'yields')]:
        base=p.design(k);slow=p.design(k,'slow')
        eligible=p.cls==g
        tests={'base':eligible,'NY_only':x.verified.values,'ex_2021_23':~np.isin(p.yr,[2021,2022,2023])}
        for y in range(2019,2027):tests['omit_'+str(y)]=p.yr!=y
        for m in np.unique(p.mkt[eligible]):tests['omit_'+m]=p.mkt!=m
        for label,ok in tests.items():
            sel=eligible&ok&p.late
            if not np.any(sel):continue
            r=p.controls(k,base,slow,sel)
            extra.append(dict(test='P'+str(k),group=g,attack=label,**r))
    write(extra,'secondary_classes.csv')
if __name__=='__main__':main()
