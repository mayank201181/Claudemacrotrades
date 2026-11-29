"""BSP national SDDS external debt, dated year-end and quarterly observations."""
import calendar,re
from datetime import date
from sea35 import bsp_table
def parse(body,row):
 tab=bsp_table(body)
 if not any(r[0].lower()=='in million usd' for r in tab if r):raise ValueError('Unknown BSP debt unit')
 header=next(r for r in tab if sum(bool(re.fullmatch(r'[A-Za-z]{3}-\d{4}',d)) for d in r)>2)
 kind=row['params']['kind'];items=[r for r in tab if r and r[0]==('Total' if kind=='gross' else 'a. Short-term')]
 if len(items)!=(1 if kind=='gross' else 4):raise ValueError('Unexpected BSP source table')
 out=[]
 for i,v in enumerate(header):
  if not re.fullmatch(r'[A-Za-z]{3}-\d{4}',v):continue
  mon,y=v.split('-');m=next(j for j in range(1,13) if calendar.month_abbr[j].lower()==mon.lower());y=int(y)
  values=[r[i].strip().replace(',','') for r in items];n=sum(float(z) for z in values if z and z!='-')
  if n:out.append((date(y,m,calendar.monthrange(y,m)[1]).isoformat(),n*1e6))
 return out
