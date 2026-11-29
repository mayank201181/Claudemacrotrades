"""SNB table's published year-on-year monetary aggregate calculation."""
import calendar,csv,io
from datetime import date
def parse(body,row):
 p=row['params'];s=body.decode('utf-8-sig');r=csv.DictReader(io.StringIO(s[s.index('"Date";'):]),delimiter=';');out=[]
 for x in r:
  if x['D0']!='VV' or x['D1']!=p['measure'] or not x.get('Value'):continue
  y,m=map(int,x['Date'].split('-'));out.append((date(y,m,calendar.monthrange(y,m)[1]).isoformat(),float(x['Value'])))
 return out
