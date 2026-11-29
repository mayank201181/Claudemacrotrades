"""Convert UK national balance-of-payments data via Bank of England's published period average."""
import csv,io,calendar
from datetime import date,datetime
def discover(body,row):
 p=row['params'];fx={}
 for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
  if not r.get(p['fx_code']):continue
  dt=datetime.strptime(r['DATE'],'%d %b %Y').date();key=(dt.year,dt.month)
  if key in fx:raise ValueError('Duplicate BoE currency rate')
  fx[key]=float(r[p['fx_code']])
 if not fx:raise ValueError('BoE currency rate missing')
 row['_boe_fx']=fx
 return p['flow_url']
def parse(body,row):
 p=row['params'];fx=row['_boe_fx'];t=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
 head=next(r for r in t if r[0]=='CDID');cols={head.index(c):w for c,w in p['series'].items()};out=[]
 for r in t:
  if len(r[0].split())!=2 or not r[0].split()[1].startswith('Q'):continue
  y,q=r[0].split();y=int(y);m=3*int(q[1:])
  if (y,m) not in fx or any(not r[j].strip() for j in cols):continue
  val=sum(float(r[j])*weight for j,weight in cols.items())/1000*fx[(y,m)]
  out.append((date(y,m,calendar.monthrange(y,m)[1]).isoformat(),val))
 return out
