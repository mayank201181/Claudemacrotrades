# own count of P1-P6 from the panel only: turn, weekly judge from last Friday-ended week, equal weight per week
import pandas as pd,numpy as np
b=pd.read_csv('panel/bars.csv.gz',parse_dates=['date']);R=[]
def mom(c,h,l,b):
  p=np.r_[np.nan,c[:-1]];tr=np.fmax(h-l,np.fmax(abs(h-p),abs(l-p)));S=pd.Series
  atr=S(tr).rolling(20).mean().values;m=S(c).rolling(5).mean().values;hi=S(h).shift().rolling(5).max().values;lo=S(l).shift().rolling(5).min().values
  o=np.zeros(len(c));s=0
  for i in range(34,len(c)):
    k=b*atr[i]
    if c[i]<lo[i]:s=-2
    elif c[i]>hi[i]:s=2
    elif c[i]<m[i]-k:s=-1
    elif c[i]>m[i]+k:s=1
    elif s==-2 and c[i]>m[i]:s=-1
    elif s==2 and c[i]<m[i]:s=1
    o[i]=np.sign(s)
  return o
def tr_(c,a=5,z=35):
  s=pd.Series(c);return np.sign((s.rolling(a).mean()-s.rolling(z).mean()).round(11)).fillna(0).values
for (mk,cl),g0 in b.groupby(['market','class']):
  g0=g0.sort_values('date');seg=(g0.date.diff().dt.days>30).cumsum();bd=.5 if cl in('dollar_pairs','crosses','asian_fx','asia_fx','asian') else .25
  for _,g in g0.groupby(seg):
    if len(g)<300: continue
    c,h,l=(g[x].values.astype(float) for x in('close','high','low'));d=g.date.reset_index(drop=True)
    wk=d.dt.to_period('W-FRI').dt.end_time.dt.normalize()
    w=pd.DataFrame(dict(h=h,l=l,c=c,k=wk)).groupby('k').agg(h=('h','max'),l=('l','min'),c=('c','last'))
    J=pd.DataFrame(dict(t=tr_(w.c.values),m=mom(w.c.values,w.h.values,w.l.values,bd)),index=w.index)
    # week label available on Friday close
    pos=J.index.searchsorted(d.values,side='right')-1
    dm=mom(c,h,l,bd);slow=tr_(c,25,175);U=pd.Series(np.abs(np.r_[np.nan,np.diff(c)])).rolling(21).mean().shift().values*1.2533
    last=-99
    for i in range(37,len(c)):
      x=dm[i]
      if x==0 or any(dm[i-k]==x for k in(1,2,3)): continue
      prev=next((dm[k] for k in range(i-1,-1,-1) if dm[k]),0)
      if prev!=-x or i-last<5: continue
      last=i
      if pos[i]<0 or not U[i]>0: continue
      for hz in(5,20,60):
        if i+1+hz<len(c):
          if (d[i]<pd.Timestamp('2019-01-01'))!=(d[i+1+hz]<pd.Timestamp('2019-01-01')): continue
          R.append((mk,cl,d[i],wk[i],hz,x,J.t.values[pos[i]],J.m.values[pos[i]],slow[i],x*(c[i+1+hz]-c[i+1])/U[i]))
e=pd.DataFrame(R,columns='mk cl d wk hz x t m slow y'.split());e.to_pickle('check_a.pkl')
def gap(e,j):
  s=e.x*e[j];q=lambda f:f.groupby('wk').y.mean().mean();return round(q(e[s>0])-q(e[s<0]),3)
for j in('t','m','slow'):
  for hz in(5,20,60):
    k=e[e.hz==hz];print(j,hz,'early',gap(k[k.d<'2019'],j),'late',gap(k[k.d>='2019'],j),'all',gap(k,j),len(k))
k=e[(e.hz==20)&(e.d>='2019')];print({c:gap(f,'t') for c,f in k.groupby('cl')})
