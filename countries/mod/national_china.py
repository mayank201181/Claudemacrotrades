"""China GACC current-year official preliminary and final monthly tabulations."""
import re,json
from html import unescape
from urllib.parse import urljoin
from national_semis import month
from national_series import flat,end

def table_rows(b):
 text=b.decode('utf-8',errors='replace')
 return [[flat(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',tr,re.I|re.S)] for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',text,re.I|re.S)]

def discover(b,row):
 p=row['params']
 for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',b.decode(errors='replace'),re.I|re.S):
  c=re.search(r'<td\b[^>]*>(.*?)</td>',tr,re.I|re.S)
  if not c or p['table'].casefold() not in flat(c[1]).casefold():continue
  links=[]
  for u,lab in re.findall(r'<a\b[^>]*href\s*=\s*["\']?([^\s>"\']+)["\']?[^>]*>(.*?)</a>',tr,re.I|re.S):
   mo=month(flat(lab))
   if mo:links.append((mo,unescape(u)))
  if links:return urljoin(row['url'],max(links)[1])
 raise ValueError('GACC table/month not found in official HTML publication index')

def number(v):
 return float(v.replace(',','').strip())

def _parse_current(b,row):
 p=row['params'];rows=table_rows(b)
 rows=[[c for c in row[next((i for i,x in enumerate(row) if x),len(row)):]] for row in rows]
 table=next(i for i,r in enumerate(rows) if r and p['verify'].casefold() in r[0].casefold());r=rows[table:]
 if p['kind']=='prelim':
  d=re.search(r',\s*([A-Za-z]{3,9})\.?\s+(20\d\d)',r[0][0]);date=end(int(d[2]),month(d[1]))
  if 'USD1Million' not in r[1][0].replace(' ',''):raise ValueError('GACC preliminary currency changed')
  # Keep single-month values distinct from YTD, including the few January tables with fewer columns.
  mo=month(d[1]);indices=[i for i,t in enumerate(r[3]) if t.strip()==str(mo) or month(t)==mo]
  if len(indices)!=3:raise ValueError('GACC preliminary month columns unavailable')
  seen={}
  for c in r[4:]:
   if len(c)<=indices[2]:continue
   label=re.sub(r'^of which:\s*','',c[0],flags=re.I)
   try:seen[label]=[number(c[indices[1]]),number(c[indices[2]])]
   except ValueError:continue
  if p['measure']=='table':
   seen.pop('Total',None)
   value=json.dumps({k:{'exports_usd_million':v[0],'imports_usd_million':v[1]} for k,v in seen.items()},ensure_ascii=False,separators=(',',':'))
  else:
   partner=p['partner']
   if partner=='United States (US)' and partner not in seen:partner='United States'
   value=seen[partner][p['col']]
 else:
  d=re.search(r',\s*(\d{1,2})\s*\.\s*(20\d\d)',r[0][0]);date=end(int(d[2]),int(d[1]))
  if 'US$1,000' not in ''.join(r[1]).replace(' ',''):raise ValueError('GACC final bulletin currency changed')
  # Locate single-month columns from their published header. Some January issues omit redundant YTD columns.
  period_positions=[i+1 for i,t in enumerate(r[3]) if t.strip()==str(int(d[1]))]
  commodity=p['kind']!='countries'
  flow_index=(0 if p['col']==1 else 1) if commodity else (1 if p['col']==3 else 2)
  if len(period_positions)!=(2 if commodity else 3):raise ValueError('GACC monthly amount headers unavailable or mixed with cumulative period')
  col=period_positions[flow_index]
  ranking=[];total=None
  for c in r[4:]:
   if len(c)>1 and c[0]=='i' and re.search('[A-Za-z]',c[1]):c=c[1:]
   if len(c)<=col:continue
   name=c[0]
   if name.upper()=='TOTAL':total=number(c[col]);continue
   if p['kind']=='countries':
    if 'unknown' in name.lower() or name=='ASEAN':break
    if name in ('China','ASEAN','EU','APEC','RCEP','BRI') or name.endswith(':') or 'Unknown' in name or name.startswith('Other '):continue
   elif not re.match(r'^\d{2}\s',name):continue
   try:ranking.append((name,number(c[col])/1000))
   except ValueError:continue
  ranking.sort(key=lambda q:-q[1])
  if len(ranking)<50 or not total:raise ValueError('GACC detailed table lacks the expected universe')
  if p['measure']=='top5':value=json.dumps([{'name':k,'usd_million':v} for k,v in ranking[:5]],ensure_ascii=False,separators=(',',':'))
  else:value=sum(x[1] for x in ranking[:5])*100000/total
 return [(date,value)]


def parse(body,row):
    from national_history import merge
    return merge(row,_parse_current(body,row))
