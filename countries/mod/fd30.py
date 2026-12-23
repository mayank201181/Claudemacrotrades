"""Parsers for official fiscal/external/structural datasets. Dates mean period ends; forecasts are dated by issue."""
import csv,json,io,re,calendar,datetime as dt
from collections import defaultdict
def end(t):
 if t.isdigit():return t+'-12-31'
 m=re.fullmatch(r'(\d{4})-?Q([1-4])',t)
 if m:
  yr,mo=int(m[1]),int(m[2])*3;return dt.date(yr,mo,calendar.monthrange(yr,mo)[1]).isoformat()
 raise ValueError('unexpected period '+t)
def collect_wb(body,p):
 j=json.loads(body)
 if len(j)!=2 or j[1] is None or j[0]['pages']!=1:raise ValueError('missing/capped WDI or QEDS response')
 data=defaultdict(dict)
 for r in j[1]:
  code=r['indicator']['id'];c=r.get('countryiso3code') or r['country']['id']
  if c==p['c'] and code in p['s'] and r['value'] is not None:data[r['date']][code]=float(r['value'])
 return data
def parse(body,row):
 p=row['params'];k=p['kind'];today=dt.datetime.now(dt.timezone.utc).date()
 if k in ('wb','wb_sum','wb_ratio'):
  dat=collect_wb(body,p);out=[]
  for t,vs in dat.items():
   if not set(p['s'])<=set(vs):continue
   vals=[vs[s] for s in p['s']]
   if k=='wb_ratio' and vals[1]==0:continue
   # The World Bank sends 0 for a debt stock not yet reported (China, Q4 2014). One zero blocks every y/y rate.
   if k=='wb' and vals[0]==0 and p['s'][0].startswith('DT.DOD.'):continue
   y=vals[0] if k=='wb' else sum(vals) if k=='wb_sum' else 100*vals[0]/vals[1]
   out.append((end(t),y))
  return sorted(out)
 if k in ('niip','restdebt'):
  joined=p.get('_source',{}); result=[]
  if k=='niip':
   if p['c']=='IND':return []
   for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
    t=r.get('TIME_PERIOD')
    if r.get('COUNTRY')==p['other_co'] and t in joined and r.get('OBS_VALUE') and joined[t]:result.append((end(t),100*float(r['OBS_VALUE'])/joined[t]))
  else:
   dat=collect_wb(body,{'s':[p['short']],'c':p['c']})
   for label,v in dat.items():
    if not label.endswith('Q4'):continue
    t=label[:4]
    if joined.get(t) is not None and v[p['short']]:result.append((end(t),joined[t]/v[p['short']]))
  return sorted(result)
 if k=='mapper':
  vals=json.loads(body)['values'][p['s']].get(p['c'],{})
  return sorted((end(t),float(v)) for t,v in vals.items() if int(t)<today.year and v is not None)
 if k=='cbo':
  fy=today.year+(today.month>=10);return [(p['issue'],float(r['value'])) for r in csv.DictReader(io.StringIO(body.decode())) if r['variable']=='proj_deficit_total_gdp_share' and r['date']=='FY'+str(fy)]
 rr=[r for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))) if r.get('COUNTRY')==p['c'] and r.get('OBS_VALUE')]
 if k=='travel':
  return sorted((end(r['TIME_PERIOD']),float(r['OBS_VALUE'])) for r in rr if r['INDICATOR']==p['s'] and r['FREQUENCY']=='A' and r['BOP_ACCOUNTING_ENTRY']=='CD_T')
 if k=='weforecast':
  fiscal_year=today.year+int(p['offset'])
  # The selected reference year can change while PUBLICATION_DATE stays fixed.
  # Return the selection via this parse's private copy of the source row.
  if p['c']!='IND':row['_weo_year']=fiscal_year
  return sorted((r['PUBLICATION_DATE'][:10],float(r['OBS_VALUE'])) for r in rr if r['INDICATOR']==p['s'] and int(r['TIME_PERIOD'])==fiscal_year)
 if k=='weactual':
  out=[]
  for r in rr:
   y=r['TIME_PERIOD']; marker=re.match(r'(?:FY)?(\d{4})',r.get('LATEST_ACTUAL_ANNUAL_DATA',''))
   if r['INDICATOR']!=p['s'] or not marker or int(y)>int(marker[1]):continue
   date=end(y)
   if p['c'] in ('THA','IND') and r['LATEST_ACTUAL_ANNUAL_DATA'].startswith('FY'):date=str(int(y)+1)+('-03-31' if p['c']=='IND' else '-09-30')
   out.append((date,float(r['OBS_VALUE'])))
  return sorted(out)
 if k=='chshare':
  dat=defaultdict(dict)
  for r in rr:
   if r['INDICATOR']=='XG_FOB_USD' and r['FREQUENCY']=='A':dat[r['TIME_PERIOD']][r['COUNTERPART_COUNTRY']]=float(r['OBS_VALUE'])
  return sorted((end(t),100*v['CHN']/v['G001']) for t,v in dat.items() if v.get('G001') and 'CHN' in v)
 raise ValueError(k)
def discover(body,row):
 p=row['params']
 if p['kind'] in ('niip','restdebt'):
  data=collect_wb(body,p);p['_source']={t:v[p['s'][0]] for t,v in data.items()};return p['second']
 from html import unescape
 s=unescape(re.sub('<[^>]*>',' ',body.decode()))
 m=re.search(r'BUDGET PROJECTIONS FOR FY\s+\d+\s*\(As of ([A-Za-z]+ \d+, \d+)\s*\)',re.sub(r'\s+',' ',s),re.I)
 if not m:raise ValueError('CBO projection issue date missing')
 p['issue']=dt.datetime.strptime(m[1],'%B %d, %Y').date().isoformat();return p['catalog']
def discover_second(body,row):
 from urllib.parse import urljoin
 j=json.loads(body);ds=next(x for x in j['datasets'] if x['identifier']=='ten_year_budget')
 f=max((x for x in ds['distribution'] if x['file_type']=='annual_fy'),key=lambda x:x['vintage'])
 if f['vintage']!=row['params']['issue'][:7]:raise ValueError('CBO outlook and catalog vintages disagree.')
 return urljoin(row['params']['catalog'],f['downloadURL'])
