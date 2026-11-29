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
def parse(body,row):
 p=row['params'];lines=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
 if not any(x[:2]==['CDID',p['cdid']] for x in lines):raise ValueError('Series identity does not match')
 pts={}
 for x in lines:
  if len(x)<2:continue
  k=label(x[0])
  if k and k[1]==(p['freq']=='Q'):
   try:pts[k[0]]=float(x[1])
   except ValueError:continue
 return list(transform(pts,p))
