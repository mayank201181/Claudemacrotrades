"""Read the explicitly identified USD foreign-exchange reserve component."""
import csv,io,calendar
from datetime import date
def parse(body,row):
 text=body.decode('utf-8-sig')
 rows=csv.DictReader(io.StringIO(text[text.index('"Date";'):]),delimiter=';')
 out=[]
 for r in rows:
  if (r['D0'],r['D1'])!=('T2','T1') or not r['Value']:continue
  y,m=map(int,r['Date'].split('-'))
  out.append((date(y,m,calendar.monthrange(y,m)[1]).isoformat(),float(r['Value'])/1000))
 return out
