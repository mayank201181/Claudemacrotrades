"""Official Canadian CSV, IBGE Agregados and BCB SGS time series."""
import calendar,csv,datetime,io,json,zipfile
from functools import lru_cache
from collections import defaultdict
def endpoint(y,m):
 return datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()
@lru_cache(maxsize=4)
def can_data(body,series):
 if body.startswith(b'PK'):
  z=zipfile.ZipFile(io.BytesIO(body));name=next(n for n in z.namelist() if n.lower().endswith('.csv') and 'metadata' not in n.lower());stream=io.TextIOWrapper(z.open(name),encoding='utf-8-sig')
 else:stream=io.StringIO(body.decode('utf-8-sig'))
 wanted=set(series.split(','));q={}
 for r in csv.DictReader(stream):
  if r['VECTOR'] not in wanted or not r['VALUE'].strip():continue
  q.setdefault(r['REF_DATE'],[]).append(float(r['VALUE']))
 return {k:sum(a) for k,a in q.items() if len(a)==len(wanted)}
def prepared(d,p):
 sc=p.get('scale',1);n=p.get('months',0);q=p.get('quarter',False);old={}
 for date,v in d.items():
  y,m=map(int,date.split('-')[:2]);m=m+2 if q and p['kind']=='can' else m
  old[y*12+m-1]=v
 if p.get('base'):
  base=[v for t,v in old.items() if t//12==p['base']]
  if len(base)!=12:raise ValueError('Incomplete reference year')
  sc*=100/(sum(base)/len(base))
 ans=[]
 for t,v in sorted(old.items()):
  if n:
   if t-n not in old or (not p.get('difference') and old[t-n]==0):continue
   v=(v-old[t-n]) if p.get('difference') else 100*(v/old[t-n]-1)
  y,m=divmod(t,12);ans.append((endpoint(y,m+1),v*sc))
 if p.get('average_quarter'):
  groups=defaultdict(dict)
  for dt,v in ans:
   y,m,_=map(int,dt.split('-'));groups[y,(m-1)//3+1][m]=v
  return [(endpoint(y,3*q),sum(vals.values())/3) for (y,q),vals in groups.items() if len(vals)==3]
 return ans
def parse(body,row):
 p=row['params'];typ=p['kind']
 if typ=='banxico':return [(t,v*p.get('scale',1)) for t,v in mexican_table(body,p['id'])]
 if typ=='fed_h6':return prepared(h6_series(body)[p['series']],p)
 if typ=='inegi':
  from xml.etree import ElementTree as ET
  d={o.get('TimePeriod').replace('/','-'):float(o.get('CurrentValue')) for o in ET.fromstring(body).iter('Obs') if o.get('CurrentValue')}
  return prepared(d,p)
 if typ=='wds':return wds_data(body,row)
 if typ=='can':d=can_data(body,p['vector'])
 elif typ=='ibge':
  result=next(x for x in json.loads(body) if str(x['id'])==str(p['variable'])); found=[]
  for section in result['resultados']:
   for s in section['series']:
    if 'category' in p and not any(str(p['category']) in c['categoria'] for c in section['classificacoes']):continue
    if s['localidade']['nivel']['id']=='N1':found.append(s['serie'])
  if len(found)!=1:raise ValueError('Non-unique national series')
  d={}
  for t,v in found[0].items():
   try: amount=float(v)
   except (TypeError,ValueError):continue
   month=int(t[4:])*(3 if p.get('quarter') else 1)
   d[endpoint(int(t[:4]),month)]=amount
 elif typ=='sgs':
  d={datetime.datetime.strptime(r['data'],'%d/%m/%Y').date().isoformat():float(r['valor']) for r in json.loads(body) if r.get('valor') not in (None,'')}
  if p.get('sum_quarter'):
   groups=defaultdict(dict)
   for dt,v in d.items():
    y,m,_=map(int,dt.split('-'));groups[y,(m-1)//3+1][m]=v
   d={endpoint(y,3*q):sum(vals.values()) for (y,q),vals in groups.items() if len(vals)==3}
 else:raise ValueError('Unsupported national publisher format')
 return prepared(d,p)

def wds_data(body,row):
 p=row['params']
 bank={str(x['object']['vectorId']):{v['refPer'][:7]:float(v['value']) for v in x['object']['vectorDataPoint'] if v.get('value') is not None} for x in json.loads(body) if x['status']=='SUCCESS'}
 terms=p['terms'];dates=set.intersection(*(set(bank[v]) for v in terms));points=[]
 for t in sorted(dates):
  y,m=map(int,t.split('-'));value=sum(bank[v][t]*w for v,w in terms.items())
  if p.get('divide'):
   denom=bank[p['divide']]
   if p['quarter'] and p.get('fx'):
    keys=[f'{y:04d}-{month:02d}' for month in range(m,m+3)]
    if not all(k in denom for k in keys):continue
    value/=sum(denom[k] for k in keys)/len(keys)
   else:
    if t not in denom or not denom[t]:continue
    value/=denom[t]
  points.append((endpoint(y,m+2 if p['quarter'] else m),value*p.get('scale',1)))
 return points
@lru_cache(maxsize=1)
def h6_series(body):
 from xml.etree import ElementTree as ET
 archive=zipfile.ZipFile(io.BytesIO(body));name=next(n for n in archive.namelist() if n.endswith('_data.xml'));selected={}
 for series in ET.fromstring(archive.read(name)).iter():
  if not series.tag.endswith('}Series') or not series.get('SERIES_NAME') in ('M1_N.M','M2_N.M'):continue
  key=series.get('SERIES_NAME');out=selected.setdefault(key,{})
  for obs in series:
   if obs.get('TIME_PERIOD') and obs.get('OBS_VALUE'):
    try:v=float(obs.get('OBS_VALUE'))
    except ValueError:continue
    t=obs.get('TIME_PERIOD')
    if t in out and out[t]!=v:raise ValueError('Conflicting H.6 publication')
    out[t]=v
 return selected

def mexican_table(body,series_id):
 import re,html
 s=body.decode('utf-8','replace')
 # Only innermost table rows have two or more individual data cells. Match header ID uniquely.
 column=None;out=[]
 for row in re.findall(r'<tr\b[^>]*>((?:(?!<tr\b).)*?)</tr>',s,re.S|re.I):
  cells=[' '.join(html.unescape(re.sub('<[^>]+>',' ',v)).split()) for v in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',row,re.S|re.I)]
  if series_id in cells and cells and cells[0]=='Date':
   column=cells.index(series_id);continue
  if column is None or len(cells)<=column:continue
  match=re.fullmatch(r'([A-Za-z]{3})(?:-([A-Za-z]{3}))? (\d{4})',cells[0])
  if not match:continue
  try:v=float(cells[column].replace(',',''))
  except ValueError:continue
  month=datetime.datetime.strptime(match[2] or match[1],'%b').month;out.append((endpoint(int(match[3]),month),v))
 if not out:raise ValueError('No dated rows for Banxico SIE '+series_id)
 return out
