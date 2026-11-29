"""National retail volume, calendar and seasonally adjusted, expressed at 2015=100."""
import xml.etree.ElementTree as ET,json,calendar
from datetime import date
def month_end(y,m):
 return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def monthly(body,kind):
 if kind=='spain':
  r=json.loads(body)
  if r['COD']!='ICM4093':raise ValueError('Unexpected INE series')
  return {month_end(int(x['Anyo']),int(x['FK_Periodo'])):float(x['Valor']) for x in r['Data'] if x.get('Valor') is not None}
 doc=ET.fromstring(body)
 if kind=='france':
  s=next(element for element in doc.iter() if element.tag.split('}')[-1]=='Series' and element.get('IDBANK')=='010769903')
  return {month_end(int(o.get('TIME_PERIOD')[:4]),int(o.get('TIME_PERIOD')[-2:])):float(o.get('OBS_VALUE')) for o in s if o.get('OBS_VALUE') and o.get('TIME_PERIOD')}
 for series in doc.iter():
  if series.tag.split('}')[-1]!='Series':continue
  rows={v.get('id'):v.get('value') for v in series.findall('./{*}SeriesKey/{*}Value')}
  if rows.get('ADJUSTMENT')!='Y' or rows.get('PRODUCT_SECTOR')!='99' or rows.get('TYPE_OF_SALES')!='9':continue
  result={}
  for obs in series.findall('{*}Obs'):
   d=obs.find('{*}ObsDimension').get('value');v=obs.find('{*}ObsValue')
   if v is not None and v.get('value'):result[month_end(int(d[:4]),int(d[-2:]))]=float(v.get('value'))
  return result
 raise ValueError('Seasonally adjusted aggregate series missing')
def parse(body,row):
 p=row['params'];pts=monthly(body,p['kind'])
 if 'link_2021_on_2015' in p:sc=p['link_2021_on_2015']/100
 else:
  base=[v for d,v in pts.items() if d[:4]=='2015']
  if len(base)!=12:raise ValueError('Incomplete 2015 index reference year')
  sc=100/(sum(base)/12)
 return [(d,v*sc) for d,v in sorted(pts.items())]
