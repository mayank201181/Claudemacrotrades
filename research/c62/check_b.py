import pandas as pd,numpy as np
src=open('check_a.py').read();exec(src.split('for (mk,cl),g0')[0])
R=[];Q=[]
from numpy.lib.stride_tricks import sliding_window_view as V
for (mk,cl),g0 in b.groupby(['market','class']):
  g0=g0.sort_values('date');seg=(g0.date.diff().dt.days>30).cumsum();bd=.5 if cl in('dollar_pairs','crosses','asian_fx') else .25
  for _,g in g0.groupby(seg):
    if len(g)<300: continue
    c,h,l=(g[x].values.astype(float) for x in('close','high','low'));d=g.date.reset_index(drop=True);n=len(c)
    wk=d.dt.to_period('W-FRI').dt.end_time.dt.normalize()
    w=pd.DataFrame(dict(h=h,l=l,c=c,k=wk)).groupby('k').agg(h=('h','max'),l=('l','min'),c=('c','last'))
    T=tr_(w.c.values);M=mom(w.c.values,w.h.values,w.l.values,bd);pos=w.index.searchsorted(d.values,side='right')-1
    dm=mom(c,h,l,bd);U=pd.Series(np.abs(np.r_[np.nan,np.diff(c)])).rolling(21).mean().shift().values*1.2533
    wt=np.where(pos>=0,T[pos],0);wm=np.where(pos>=0,M[pos],0)
    H,L=V(h,20).max(1),V(l,20).min(1);late=(d>='2019-01-01').values
    last=-99
    for i in range(37,n):
      new=False;x=dm[i]
      if x and not any(dm[i-k]==x for k in(1,2,3)):
        prev=next((dm[k] for k in range(i-1,-1,-1) if dm[k]),0)
        if prev==-x and i-last>=5:new=True;last=i
      if not U[i]>0 or not x or not wt[i]:continue
      if i+21<n and late[i]==late[i+21]:
        up=(H[i+2]-c[i+1])/U[i];dn=(c[i+1]-L[i+2])/U[i];t=2*20**.5
        R.append((cl,late[i],wk[i],x*wt[i],new,up+dn,(up if wt[i]>0 else dn)>=t))
      if new and wt[i]==-x and wm[i]==-x and i+20<n and late[i]==late[i+20]:
        f=np.where(wm[i+1:i+21]==x)[0];ft=np.where(wt[i+1:i+21]==x)[0]
        Q.append((cl,late[i],wk[i],len(f)>0,f[0]+1 if len(f) else np.nan,len(ft)>0))
r=pd.DataFrame(R,columns='cl late wk s new rng hit'.split());q=pd.DataFrame(Q,columns='cl late wk f lag ft'.split())
m=lambda f,k:f.groupby('wk')[k].mean().mean()
for nm,f in(('all',r),('early',r[~r.late]),('late',r[r.late]),('fresh all',r[r.new]),('fresh late',r[r.new&r.late])):
  a,z=f[f.s<0],f[f.s>0];print(nm,'range',round(m(a,'rng'),3),round(m(z,'rng'),3),'hit',round(100*m(a,'hit'),2),round(100*m(z,'hit'),2))
for nm,f in(('all',q),('late',q[q.late])):print(nm,len(f),'mom follows',round(100*m(f,'f'),1),'median',f.lag.median(),'trend',round(100*m(f,'ft'),1))
