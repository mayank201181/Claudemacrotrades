"""Convert Japanese BPM6 flows using the BOJ Tokyo-market monthly average USD/JPY."""
import re,json,calendar
from datetime import date
from pub_rbi_debt import read
def discover(body,row):
 data=read(body).rows;header=next(r for r in data if r[0]=='Name of time-series')
 col=header.index('US.Dollar/Yen Spot Rate at 17:00 in JST, Average in the Month, Tokyo Market');units=next(r for r in data if r[0]=='Unit')
 if units[col]!='Yen per U.S. Dollar':raise ValueError('Changed FX quote')
 rates={}
 for r in data:
  if not re.fullmatch(r'\d{4}/\d{2}',r[0]):continue
  try:rate=float(r[col])
  except ValueError:continue
  if rate>0:rates[r[0].replace('/','')]=rate
 if not rates:raise ValueError('No valid monthly exchange rates')
 row['params']['_fx']=rates;return row['params']['bop']
def parse(body,row):
 reply=json.loads(body);p=row['params'];fx=p.pop('_fx',None)
 if not fx or reply.get('STATUS')!=200 or reply.get('NEXTPOSITION'):raise ValueError('Incomplete BOP/FX response')
 source=next(r for r in reply['RESULTSET'] if r['SERIES_CODE']==p['code'])
 if source['UNIT']!='100 million Yen' or source['FREQUENCY']!='MONTHLY' or source['NAME_OF_TIME_SERIES']!=p['name']:raise ValueError('Unexpected BoJ unit, date or concept')
 raw=source['VALUES'];obs={str(k):float(v)/10/fx[str(k)] for k,v in zip(raw['SURVEY_DATES'],raw['VALUES']) if str(k) in fx and v is not None}
 out={}
 for k in obs:
  y,m=int(k[:4]),int(k[4:]);qs=[f'{y}{month:02d}' for month in (m-2,m-1,m)]
  if m in (3,6,9,12) and all(q in obs for q in qs):out[date(y,m,calendar.monthrange(y,m)[1]).isoformat()]=sum(obs[q] for q in qs)
 return sorted(out.items())
