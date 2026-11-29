"""Read dated index levels from the FSO rolling CPI basket workbook."""
from functools import lru_cache
from datetime import date,timedelta
import calendar
from fiscal_xlsx import rows
@lru_cache(maxsize=1)
def price_table(body):
 r=rows(body,'INDEX_m')
 h=next(x for x in r if x.get('A')=='Code' and x.get('L')=='Item_E')
 cols={k:date(1899,12,30)+timedelta(days=int(v)) for k,v in h.items() if v.isdigit() and int(v)>20000}
 sels={}
 for line in r:
  lab=line.get('L')
  if lab not in ('Total','Actual rent paid','Core inflation 1'):continue
  vals={}
  for k,d in cols.items():
   try:vals[d.year*12+d.month-1]=float(line[k])
   except (KeyError,ValueError):continue
  sels[lab]=vals
 return sels
def parse(body,row):
 p=row['params'];series=price_table(body)[p['item']];out=[]
 for k,v in sorted(series.items()):
  if k-p['lag'] not in series:continue
  y,m=divmod(k,12);m+=1;out.append((date(y,m,calendar.monthrange(y,m)[1]).isoformat(),100*(v/series[k-p['lag']]-1)))
 return out
