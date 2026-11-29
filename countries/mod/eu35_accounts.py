"""INSEE and Istat public releases. Read the latest published Istat edition per observation."""
import xml.etree.ElementTree as ET,calendar,re
from datetime import date
def end(period):
 y,s=period.split('-');m=int(s[1:])*3 if s.startswith('Q') else int(s);return date(int(y),m,calendar.monthrange(int(y),m)[1]).isoformat()
def parse(body,row):
 p=row['params'];doc=ET.fromstring(body);rows=[s for s in doc.iter() if s.tag.split('}')[-1]=='Series'];pts={}
 if p['kind']=='fr':
  s=next(x for x in rows if x.get('IDBANK')==p['id'])
  pts={end(o.get('TIME_PERIOD')):float(o.get('OBS_VALUE')) for o in s if o.get('TIME_PERIOD') and o.get('OBS_VALUE') not in (None,'','NaN')}
 else:
  versions={}
  for series in rows:
   d={v.get('id'):v.get('value') for v in series.findall('./{*}SeriesKey/{*}Value')}
   if any(d.get(k)!=v for k,v in p['keys'].items()):continue
   # e.g. 2026M10_1, 2026M9G11: numeric period ordering, not alphabetic month ordering.
   vintage=tuple(int(x) for x in re.findall(r'\d+',d['EDITION']))
   for o in series.findall('{*}Obs'):
    t=o.find('{*}ObsDimension');v=o.find('{*}ObsValue')
    if t is None or v is None or not v.get('value'):continue
    day=end(t.get('value'))
    if day not in versions or vintage>versions[day]:pts[day]=float(v.get('value'));versions[day]=vintage
 scale=p.get('scale',1)
 if p.get('base'):
  obs=[v for d,v in pts.items() if d.startswith(str(p['base']))]
  if len(obs)!=12:raise ValueError('Incomplete index reference year')
  scale*=100/(sum(obs)/len(obs))
 q={}
 for d,v in pts.items():
  stamp=date.fromisoformat(d);q[stamp.year*12+stamp.month-1]=(d,v)
 out=[]
 for ix,(d,v) in sorted(q.items()):
  if p.get('change'):
   if ix-3 not in q:continue
   ref=q[ix-3][1];v=100*(v/ref-1) if p['change']=='pct' else v-ref
  out.append((d,v*scale))
 return out
