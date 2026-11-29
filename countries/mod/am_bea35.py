"""BEA current-account/GDP and Treasury external-debt series from their SDDS feeds."""
import calendar
from datetime import date
from xml.etree import ElementTree
def series(body,ids):
 root=ElementTree.fromstring(body);result={}
 for entry in root.iter():
  code=entry.get('INDICATOR')
  if code not in ids or entry.get('FREQ')!='Q' or entry.get('REF_AREA')!='US':continue
  if code in result:raise ValueError('Duplicate national series '+code)
  into=result[code]={};scale=10**int(entry.attrib['UNIT_MULT'])
  for obs in entry:
   t=obs.get('TIME_PERIOD','');v=obs.get('OBS_VALUE')
   if not v or len(t)!=7 or t[4:6]!='-Q':continue
   y=int(t[:4]);mo=int(t[-1])*3
   dt=date(y,mo,calendar.monthrange(y,mo)[1]).isoformat()
   if dt in into:raise ValueError('Duplicate native quarter')
   into[dt]=float(v)*scale
 if set(result)!=set(ids):raise ValueError('National series missing: '+str(set(ids)-set(result)))
 return result
def discover(body,row):
 p=row['params']
 row['_numerator']=series(body,[p['numerator']])[p['numerator']]
 return p['denominator_url']
def parse(body,row):
 p=row['params']
 if p.get('denominator_url'):
  numer=row['_numerator'];denom=series(body,[p['denominator']])[p['denominator']]
  return [(d,400*numer[d]/denom[d]) for d in sorted(numer.keys()&denom.keys()) if denom[d]!=0]
 ss=series(body,p['indicators']);ds=set.intersection(*(set(v) for v in ss.values()))
 return [(d,sum(v[d] for v in ss.values())) for d in sorted(ds)]
