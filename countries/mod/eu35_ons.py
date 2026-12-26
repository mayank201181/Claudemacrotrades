"""ONS time-series generator CSV; select a single reported frequency before transformation."""
from datetime import date,datetime
import calendar,csv,io,re
def label(text):
 q=re.fullmatch(r'(\d{4}) Q([1-4])',text)
 if q:y,m=int(q[1]),int(q[2])*3
 else:
  try:d=datetime.strptime(text,'%Y %b');y,m=d.year,d.month
  except ValueError:return
 return date(y,m,calendar.monthrange(y,m)[1]).isoformat(),bool(q)
def transform(points,p):
 factors={}
 if p.get('rebase'):
  base=[v for d,v in points.items() if d.startswith(str(p['rebase']))]
  if len(base)!=12:raise ValueError('Full base-year coverage is required')
  div=sum(base)/len(base)
 else:div=1
 scale=p.get('scale',1)*(100 if p.get('rebase') else 1)/div
 for d,v in sorted(points.items()):
  off=p.get('lag',0)
  if off:
   stamp=date.fromisoformat(d);y,m=divmod(stamp.year*12+stamp.month-1-off,12);m+=1
   prev=date(y,m,calendar.monthrange(y,m)[1]).isoformat()
   if prev not in points:continue
   val=(v/points[prev]-1)*100 if p.get('pct') else (v-points[prev])*scale
  else:val=v*scale
  yield d,val
def discover(body,row):
 """Keep the sterling series; the row's second file is the Fed G.5 monthly mean (USD per GBP)."""
 row['_ons']=body
 return row['params']['fx_url']
def usd_per_gbp(body):
 lines=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
 if not lines or lines[0]!=['observation_date','EXUSUK']:raise ValueError('Missing Fed G.5 EXUSUK (USD per GBP) monthly column')
 rates={}
 for x in lines[1:]:
  if len(x)!=2 or x[1] in ('','.'):continue
  d=date.fromisoformat(x[0]);v=float(x[1])
  if d.day!=1 or not .5<v<4:raise ValueError('Invalid EXUSUK month or value')
  rates[date(d.year,d.month,calendar.monthrange(d.year,d.month)[1]).isoformat()]=v
 return rates
def parse(body,row):
 p=row['params']
 if p.get('fx_url'):
  # GBP million to USD billion, month by month. A month without its own rate is left out, never filled.
  rates=usd_per_gbp(body)
  return [(d,v*rates[d]/1000) for d,v in series(row['_ons'],p) if d in rates]
 return series(body,p)
def series(body,p):
 lines=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
 if not any(x[:2]==['CDID',p['cdid']] for x in lines):raise ValueError('Series identity does not match')
 pts={}
 for x in lines:
  if len(x)<2:continue
  k=label(x[0])
  if k and k[1]==(p['freq']=='Q'):
   try:pts[k[0]]=float(x[1])
   except ValueError:continue
 return list(transform(pts,p))
