"""Japanese MOF quarter-end yen debt positions, translated at the BOJ published closing USD/JPY."""
import re
from pub_debt import parse as parse_debt
from pub_rbi_debt import read
def discover(body,row):
 rows=read(body).rows;h=next(r for r in rows if r[0]=='Name of time-series');j=h.index('US.Dollar/Yen Spot Rate at 17:00 in JST, End of Month, Tokyo Market')
 if next(r for r in rows if r[0]=='Unit')[j]!='Yen per U.S. Dollar':raise ValueError('Incorrect FX unit')
 rates={}
 for r in rows:
  if re.fullmatch(r'\d{4}/\d{2}',r[0]):
   try:rates[r[0].replace('/','-')]=float(r[j])
   except ValueError:continue
 row['params']['_fx']=rates;return row['params']['detail']
def parse(body,row):
 rates=row['params'].pop('_fx',None)
 if not rates:raise ValueError('No BOJ end-month FX data.')
 pts=parse_debt(body,row);return [(d,x/rates[d[:7]]) for d,x in pts if rates.get(d[:7],0)>0]
