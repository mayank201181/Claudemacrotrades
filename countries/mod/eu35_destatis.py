"""Read the Destatis Economic Dashboard's public chart data; periods are UTC dates."""
import calendar,csv,io
from datetime import datetime,timezone,date
def parse(body,row):
 data=csv.DictReader(io.StringIO(body.decode('utf-8-sig')),delimiter=';');p=row['params'];pts={}
 for r in data:
  v=r.get(p['label'],'').replace(',','.')
  if not v:continue
  month=datetime.fromtimestamp(int(r['Datum'])/1000,timezone.utc).date()
  pts[month.year*12+month.month-1]=float(v)
 def end(ix):
  y,m=divmod(ix,12);m+=1;return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
 if p['kind']=='retail':
  obs=[v for t,v in pts.items() if t//12==2015]
  if len(obs)!=12:raise ValueError('Incomplete 2015 base in current publisher archive')
  scale=100/(sum(obs)/len(obs));return [(end(t),v*scale) for t,v in sorted(pts.items())]
 out=[]
 for t in sorted(pts):
  if t%3!=2 or any(t-i not in pts for i in range(6)):continue
  val=(sum(pts[t-i] for i in range(3))-sum(pts[t-i-3] for i in range(3)))*1000/3
  out.append((end(t),val))
 return out
