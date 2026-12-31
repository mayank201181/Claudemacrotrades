"""Audit boundary assumptions without changing the registered recount."""
from contrasts import *
from matching import five
p=Panel();x=p.x
d=x.D_trend.values
key=np.where(d!=0,d+1,-1)
rows=[]
full=five(x,key,np.ones(len(d),bool))
a=pd.read_csv(A/'controls.csv').query('control=="C2"').set_index(['test','period'])
for n in [7,8,9]:
    h=[5,20,60][n-7]
    setup=p.design(n)
    g=x.groupby('segment')
    uncut=((g.close.shift(-1-h)-g.close.shift(-1))/x.u).values
    standard=x['move'+str(h)].values
    for name,links,outcome in [('within_61',p.link['daily'],standard),('within_h',five(x,key,np.isfinite(standard)),standard),('allow_split_donor',full,uncut)]:
        pay=matched(outcome,links)*x.turn_vote.values
        sel=p.eligible(setup)&np.isfinite(pay)
        for j,era in enumerate(periods):
            ids=np.flatnonzero(sel&p.period[j]);donors=links[ids]
            m,s=p.stat(n,(setup[0],pay,pay,None),ids)
            ref=a.loc['P'+str(n),era].gross_gap
            rows.append(dict(test='P'+str(n),period=era,assumption=name,original=ref,second=m['gap'],difference=m['gap']-ref,
                      n=len(ids),across_split=(~np.isfinite(standard[donors])).sum()))
write(rows,'donor_boundary.csv')
