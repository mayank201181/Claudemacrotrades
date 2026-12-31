"""Numerical and open timing checks for the final audit."""
from contrasts import *
def win(panel):
    x=panel.x; cost=panel.cost;rows=[]
    mult=np.where(panel.cls=='yields',100.,1.)
    a=pd.read_csv(A/'tests_A.csv').set_index(['test','period'])
    for p in range(1,10):
        h=[5,20,60][(p-1)%3]
        t=panel.t if p<7 else x.turn_vote.values
        base=panel.design(p)
        unscaled=x.close.values
        net=(np.roll(unscaled,-1-h)-np.roll(unscaled,-1))*t/x.u.values-cost
        bp=x.close.values*mult
        money=(np.roll(bp,-1-h)-np.roll(bp,-1))*t
        conv=money/x.unit.values-cost
        for j,era in enumerate(periods):
            valid=panel.period[j]&panel.eligible(base)
            for sign,name in [(1,'with'),(-1,'against')]:
                s=valid&(base[0]==sign)
                w=panel.w[s]
                ref=a.loc['P'+str(p),era][name+'_win_net']
                fields={k:avg(v[s],w)[0] for k,v in [('raw',net>0),('bp_first',conv>0),('strict',net>1e-10),('equal',abs(net)<1e-10)]}
                rows.append(dict(test='P'+str(p),period=era,arm=name,original=ref,**fields))
    write(rows,'wins.csv')
def more(p):
    x=p.x
    dates=x.date
    holiday=(dates.dt.day_of_week>=5)|((dates.dt.month==1)&(dates.dt.day==1))|((dates.dt.month==12)&(dates.dt.day==25))
    rows=[]
    for n in range(1,15):
        k=n if n<=12 else n-2
        name='P'+str(k) if n<=12 else 'Fresh'+str(k)
        base=p.design(k)
        h=[5,20,60][(n-1)%3] if n<10 else 20
        flagged=holiday.rolling(h+2).max().shift(-h-1).eq(1).values
        if n==10:flagged=holiday.rolling(21).max().shift(-20).eq(1).values
        valid=p.eligible(base)
        if n>12:valid&=p.t!=0
        choices={'omit_flagged_window':(base,~flagged),'no_short_or_Friday':(base,~(x.fri|x.short).values)}
        if n!=10:
            opening=p.design(k,'open')
            choices['open_common']=(opening,p.eligible(opening))
            choices['close_common']=(base,p.eligible(opening))
        for j,period in enumerate(periods):
            for label,(method,condition) in choices.items():
                ids=np.flatnonzero(valid&p.period[j]&condition)
                r,s=p.stat(k,method,ids)
                rows.append(dict(test=name,period=period,group='all',attack=label,**r))
    old=pd.read_csv(O/'attacks.csv')
    old=old[~old.attack.isin(choices)]
    write(pd.concat([old,pd.DataFrame(rows)],ignore_index=True),'attacks.csv')
def switches(p):
    x=p.x
    base=p.design(10)
    a=p.eligible(base)
    m=x.W_last_mom_sign
    links=p.link['nonturn']
    rows=[]
    for variant in ['non_equal','opposite','known_or_zero','at_risk']:
        r=np.full(len(x),np.nan)
        for s in [1,-1]:
            sw=(m==s)&((m.shift()==-s) if variant=='opposite' else (m.shift()!=s))
            sw=sw.astype(float).rolling(20).max().shift(-20)
            if variant=='known_or_zero':sw=sw.where(m!=0,0.)
            if variant=='at_risk':sw=sw.where(m!=0,np.nan)
            ok=p.t==s;r[ok]=matched(sw,links)[ok]
        for j,period in enumerate(periods):
            ids=np.flatnonzero(a&p.period[j]&np.isfinite(r))
            stats,_=p.stat(10,(base[0],base[1],r,None),ids)
            rows.append(dict(period=period,method=variant,**stats))
    write(rows,'switches.csv')
if __name__=='__main__':
    p=Panel();win(p);more(p);switches(p)
