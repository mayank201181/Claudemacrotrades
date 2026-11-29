"""Read structure-specific or generic SDMX released by the national compilers."""
from calendar import monthrange
from datetime import date
from xml.etree import ElementTree as ET
import re
def period_end(period):
 if re.fullmatch(r'\d{4}-?Q[1-4]',period):
  year,quarter=int(period[:4]),int(period[-1]);month=quarter*3
  return date(year,month,monthrange(year,month)[1]).isoformat()
 if re.fullmatch(r'\d{4}-\d{2}',period):
  year,month=map(int,period.split('-'));return date(year,month,monthrange(year,month)[1]).isoformat()
 return date.fromisoformat(period).isoformat()
def name(node):return node.tag.rsplit('}',1)[-1]
def read(body):
 for series in ET.fromstring(body).iter():
  if name(series)!='Series':continue
  dims=dict(series.attrib)
  for child in series:
   if name(child)=='SeriesKey':dims.update({val.get('id'):val.get('value') for val in child})
  obs={}
  for child in series:
   if name(child)!='Obs':continue
   attrs={k.upper():v for k,v in child.attrib.items()}
   for field in child:
    tag=name(field)
    if tag in ('ObsDimension','Time','ObsValue'):attrs['OBS_VALUE' if tag=='ObsValue' else 'TIME_PERIOD']=field.get('value') or field.text
   period=attrs.get('TIME_PERIOD') or attrs.get('TIME')
   if period and attrs.get('OBS_VALUE'):
    try:d=period_end(period);value=float(attrs['OBS_VALUE'])
    except (ValueError,TypeError):continue
    obs[d]=value*10**int(dims.get('UNIT_MULT','0'))
  yield dims,obs
def parse(body,row):
 params=row['params'];ids=set(params['indicators']);dimension=params.get('dimension','INDICATOR');data={}
 for dims,obs in read(body):
  key=dims.get(dimension)
  if key not in ids or any(dims.get(k)!=v for k,v in params.get('filters',{}).items()):continue
  if key in data:raise ValueError('ambiguous series '+key)
  data[key]=obs
 if set(data)!=ids:raise ValueError('Missing national series: '+str(ids-set(data)))
 common=set.intersection(*(set(q) for q in data.values()))
 return sorted((d,sum(q[d] for q in data.values())) for d in common)[-params.get('max_periods',24):]
