"""Headline publisher series; all returned dates are observed period ends."""
import calendar,csv,io,json,re
from datetime import date,datetime,timezone
from xml.etree import ElementTree as ET
from html.parser import HTMLParser
def end(y,m):return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def diff(o,n,mode):
 out=[]
 for m,(d,v) in sorted(o.items()):
  if m-n not in o:continue
  w=o[m-n][1];val=(v/w-1)*100 if mode=='pct' else v-w
  out.append((d,val))
 return out
def parse(b,row):
 p=row['params'];kind=p['kind'];o={}
 if kind=='seco':
  for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig'))):
   if (r['structure'],r['type'],r['seas_adj'])!=(p.get('structure','gdp'),'real',p['adjust']):continue
   y,m=map(int,r['date'][:7].split('-'));m+=2;o[y*12+m]=(end(y,m),float(r['value']))
  return diff(o,p['months'],'pct')
 if kind=='destatis':
  for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig')),delimiter=';'):
   if not r['saisonbereinigt']:continue
   d=datetime.fromtimestamp(int(r['Datum'])/1000,timezone.utc).date();o[d.year*12+d.month]=(end(d.year,d.month),float(r['saisonbereinigt'].replace(',','.')))
  return diff(o,1,'pct')
 if kind=='ine':
  try:obj=json.loads(b)
  except UnicodeDecodeError:obj=json.loads(b.decode('latin1'))
  r=next(r for r in ([obj] if isinstance(obj,dict) else obj) if r['COD']==p['series'])
  for x in r['Data']:
   y=x['Anyo'];m=int(x['T3_Periodo'][1:])*3;o[y*12+m]=(end(y,m),float(x['Valor']))
  if p.get('level'):return sorted(o.values())
  return [(dt,round(v,1)) for dt,v in diff(o,3,'diff')]
 if kind=='eurostat':
  obj=json.loads(b);dims=obj['dimension']
  if any(len(v['category']['index'])!=1 for k,v in dims.items() if k!='time'):raise ValueError('Eurostat selection is not singleton')
  return [(end(int(t[:4]),3*int(t[-1])),v) for t,i in dims['time']['category']['index'].items() if (v:=obj['value'].get(str(i))) is not None]
 if kind=='chworkbook':
  from fiscal_xlsx import rows
  table=rows(b,'Quarterly')
  header=next(r for r in table if any(re.fullmatch(r'I{1,3}[-][0-9]{4}',v) for v in r.values()))
  line=next(r for r in table if r.get('A')=='Employed persons, Total')
  for col,label in header.items():
   q,y=label.split('-');month={'I':3,'II':6,'III':9,'IV':12}[q];y=int(y)
   o[y*12+month]=(end(y,month),float(line[col]))
  if p.get('change'):return diff(o,12,'pct')
  return sorted(o.values())
 if kind=='chjobs':
  for obs in ET.fromstring(b).findall('.//{*}Obs'):
   y,q=obs.get('TIME_PERIOD').split('-Q');m=3*int(q);y=int(y);o[y*12+m]=(end(y,m),float(obs.get('OBS_VALUE').strip()))
  return diff(o,3,'diff') if p.get('change') else sorted(o.values())
 if kind=='istat':
  from fiscal_xlsx import rows
  months={s:i for i,s in enumerate(calendar.month_name) if s}
  for r in rows(b,'Tab2'):
   if r.get('A','').isdigit():y=int(r['A'])
   m=months.get(r.get('B',''))
   if m is not None and r.get('F'):
    o[y*12+m]=(end(y,m),float(r['F']))
  return sorted(o.values())
 if kind=='fsoprodq':
  from fiscal_xlsx import rows
  table=rows(b,'Indices')
  header=next(r for r in table if any(re.fullmatch(r'[0-9]{4}/I{1,3}',v) for v in r.values()))
  line=next(r for r in table if [r.get(k) for k in 'ABC']==['B-E','5-39','Industry'])
  for col,period in header.items():
   y,q=period.split('/');m={'I':3,'II':6,'III':9,'IV':12}[q];y=int(y)
   try:v=float(line.get(col,''))
   except ValueError:continue
   o[12*y+m]=(end(y,m),v)
  return diff(o,12,'pct')
 if kind=='fsoprod':
  from fiscal_xlsx import rows
  rs=rows(b,'Indices')
  labels=next(r for r in rs if any(re.fullmatch(r'(?:[01]?[0-9]|[1-4][.]? ?[Qq])\. ?20[0-9]{2}',s) for s in r.values()))
  line=next(r for r in rs if r.get('A','')==p['sector_tag'] and r.get('B','')==p['noga'] and r.get('C','')==p['measure'])
  out=[]
  for col,dt in labels.items():
   if not re.fullmatch(r'[0-9]{2}\.[0-9]{4}',dt) or not line.get(col):continue
   m,y=map(int,dt.split('.'));o[y*12+m]=(end(y,m),float(line[col]))
  return diff(o,12,'pct')
 raise ValueError(kind)
class Anchor(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.a=None
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.a=[dict(attrs).get('href',''),'']
 def handle_data(self,d):
  if self.a is not None:self.a[1]+=d
 def handle_endtag(self,tag):
  if tag=='a' and self.a is not None:self.links.append(self.a);self.a=None
def discover(body,row):
 from urllib.parse import urljoin
 a=Anchor();a.feed(body.decode('utf-8','replace'))
 links=[(urljoin(row['url'],u),' '.join(t.split()).lower()) for u,t in a.links]
 if row['params']['kind']=='istat':return next(u for u,t in links if 'employment and unemployment' in t and 'provisional' in t and '/press-release/' in u)
 raise ValueError('No discover implementation')
def discover_second(body,row):
 a=Anchor();a.feed(body.decode('utf-8','replace'));return next(u for u,t in a.links if 'monthly series' in t.lower() and u.lower().endswith('.xlsx'))
