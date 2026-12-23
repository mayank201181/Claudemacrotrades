"""National Japanese labour, Cabinet Office accounts and other verified issuer tables."""
import calendar,csv,io,json,re
from html import unescape
from urllib.parse import urljoin
def end(y,m):return f'{y:04d}-{m:02d}-{calendar.monthrange(y,m)[1]:02d}'
def offset(d,n):
 y,m=map(int,d[:7].split('-')); y,m=divmod(y*12+m-1+n,12);return end(y,m+1)
def clean(s):return ' '.join(unescape(re.sub(r'<[^>]*>',' ',s)).split())
def links(b):
 return [(unescape(url),clean(txt)) for url,txt in re.findall(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',b.decode('utf-8','replace'),re.I|re.S)]
def parse(body,row):
 p=row['params'];typ=p['kind'];pts={}
 if typ=='jp_lfs':
  obs=json.loads(body)['GET_STATS']['STATISTICAL_DATA']['DATA_INF']['DATA_OBJ']
  for item in obs:
   v=item['VALUE']
   if (v['@cycle'],v['@isSeasonal'],v['@regionCode'],v['@indicator'])!=('1','2','00000',p['series']):continue
   if not re.fullmatch(r'\d{6}00',v['@time']):continue
   try:pts[end(int(v['@time'][:4]),int(v['@time'][4:6]))]=float(v['$'])*p['unit_scale']
   except ValueError:continue
 elif typ=='kr_bop':
  import fiscal_xlsx
  rr=fiscal_xlsx.rows(body,p['sheet']);yr=None;monthly={}
  for r in rr:
   v=r.get('B','').strip().lower().replace('p','')
   full=re.fullmatch(r'(20\d{2})[.](\d{1,2})',v)
   if full:yr=int(full[1]);mo=int(full[2])
   elif yr and re.fullmatch(r'\d{1,2}',v):mo=int(v)
   else:continue
   if 1<=mo<=12 and r.get(p['col']):monthly[yr,mo]=float(r[p['col']])/1000
  for (yr,mo),v in monthly.items():
   if mo%3==0 and all((yr,mo-j) in monthly for j in range(3)):pts[end(yr,mo)]=sum(monthly[yr,mo-j] for j in range(3))
 elif typ=='kr_cpi':
  import national_china as cn
  for table in re.findall(r'<table\b.*?</table>',body.decode('utf-8','replace'),re.I|re.S):
   cells=cn.table_rows(table.encode())
   values=next((r[1:] for r in cells if r and r[0].strip().casefold()==p['line'].casefold()),None)
   if not values:continue
   yr=next(int(r[1]) for r in cells if len(r)>1 and re.fullmatch(r'20\d{2}',r[1]))
   mons=next(r for r in cells if len(r)==len(values) and all(x.strip()[:3] in calendar.month_abbr for x in r))
   last=0
   for mo,val in zip(mons,values):
    num=list(calendar.month_abbr).index(mo.strip()[:3])
    if num<last:yr+=1
    pts[end(yr,num)]=float(val.replace('−','-'));last=num
   break
 elif typ=='cn_gdp':
  import national_china as cn
  for table in re.findall(r'<table\b.*?</table>',body.decode('utf-8'),re.I|re.S):
   rows=cn.table_rows(table.encode())
   if not rows or not any('经季节调整' in c and '环比' in c for c in rows[-1]):continue
   if not any(len(r)==5 and r[0]=='年份' for r in rows):raise ValueError('Unexpected NBS quarterly table header')
   for r in rows:
    if len(r)!=5 or not re.fullmatch(r'20\d{2}',r[0]):continue
    for quarter,val in enumerate(r[1:],1):
     if val.strip():pts[end(int(r[0]),quarter*3)]=float(val)
   break
 elif typ=='cn_bop':
  import fiscal_xlsx
  sheet=fiscal_xlsx.rows(body,'quarterly(USD)')
  if '100 million' not in sheet[1]['A']:raise ValueError('Unexpected unit')
  names=next(r for r in sheet if r.get('A')=='Item')
  values=next(r for r in sheet if r.get('A')==p['line'])
  for c,v in values.items():
   if c not in names or not re.fullmatch(r'\d{4}Q[1-4]',names[c]):continue
   d=names[c];pts[end(int(d[:4]),int(d[-1])*3)]=float(v)*p['sign']/10
 elif typ=='cn_prelim':
  import national_china as cn
  pts=p.pop('_trade_history',None)
  if not pts:raise ValueError('Ministry of Commerce historical trade table missing')
  table=cn.table_rows(body);heading=' '.join(table[0]);unit=' '.join(table[1])
  match=re.search(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z.]*[,]?\s+(20\d{2})',heading,re.I)
  if not match or 'USD 100 Million' not in unit:raise ValueError('Unexpected GACC preliminary date or currency')
  month=list(calendar.month_abbr).index(match[1].title());date=end(int(match[2]),month)
  if not any(len(q)>1 and q[0]=='Item' and q[1]==str(month) for q in table):raise ValueError('Cannot distinguish monthly from cumulative customs value')
  cell=next(q[1] for q in table if q[0]==p['prelim_col'])
  value=float(cell.replace(',',''))/10
  # The preliminary print leads. About ten days later the ministry table carries the same month from the detailed
  # customs return, revised by a few hundredths of USD billion (Nov 2026 balance 117.54, then 117.522), and that
  # later value stands. A larger gap means the wrong month or column was read.
  if date in pts:
   if abs(value-pts[date])>max(0.1,0.002*abs(value)):raise ValueError('National GACC and ministry value conflict exceeds a normal revision')
  else:pts[date]=value
 elif typ=='cn_gacc':
  import national_china as cn
  data=cn.table_rows(body)
  if 'US$ million' not in data[1][0] or data[2][:5]!=['Year&Month','Total','Export','Import','Balance']:raise ValueError('Unexpected GACC monthly table')
  col=data[2].index(p['column'])
  for cells in data[4:]:
   d=re.fullmatch(r'(20\d{2})[.\-/](\d{1,2})',cells[0])
   if d and cells[col].strip() not in ('','-'):pts[end(int(d[1]),int(d[2]))]=float(cells[col].replace(',',''))/1000
 elif typ=='jp_fx':
  data=list(csv.reader(io.StringIO(body.decode('cp932'))))
  if not ('Foreign currency reserves' in data[12][5] and 'other reserve assets' in data[12][18]):raise ValueError('Unrecognised MOF reserve data')
  year=None
  for cells in data[19:]:
   if cells[2].strip().isdigit():year=int(cells[2].strip())
   elif year is not None and cells[1].strip()=='1月':year+=1
   if year is None:continue
   mo=cells[3].strip()
   try:mn=list(calendar.month_abbr).index(mo[:3])
   except ValueError:continue
   if not mn:continue
   try:pts[end(year,mn)]=(float(cells[5])+float(cells[18]))/1000
   except ValueError:continue
 elif typ=='in_trade':
  ix=p.pop('_india_trade_year');press=p.pop('_india_trade_print')
  data=json.loads(body)
  if not isinstance(data,list) or len(data)!=3 or len({len(c) for c in data})!=1:raise ValueError('Unexpected Commerce monthly trade chart')
  for month,x,m in zip(*data):
   mo=list(calendar.month_name).index(month['label']);yr=ix[0]+int(ix[1] and mo<4)
   pts[end(yr,mo)]=(float(x['value'])-(float(m['value']) if p['measure']=='trade_balance' else 0))/1000
  latest=max(press)
  # Retain the precise detailed agency values for historical observations; the current headline takes precedence.
  for d,v in press.items():
   if d not in pts or d==latest:pts[d]=v
 elif typ=='in_iip':
  data=json.loads(body);rows=data['data']
  if len(rows)!=int(data['meta_data']['totalRecords']):raise ValueError('Incomplete MoSPI all-vintages IIP download')
  vintages={base:{} for base in p['factors']}
  for obs in rows:
   base=obs['base_year']
   if obs['type']!='General' or obs['category']!='General' or base not in vintages:
    raise ValueError('Unrecognised industry coverage or index base')
   if obs.get('index') in (None,'','-'):continue
   d=end(int(obs['year']),list(calendar.month_name).index(obs['month']))
   v=float(obs['index'])/p['factors'][base]
   if d in vintages[base] and vintages[base][d]!=v:raise ValueError('Conflicting within-base IIP observations')
   vintages[base][d]=v
  for base in sorted(vintages):pts.update(vintages[base])
 elif typ=='in_gdp':
  old=p.pop('_old_accounts',None)
  if old is None:raise ValueError('MoSPI legacy national accounts missing')
  for vintage in (old,_india_gdp(body,p['series'],p['base_new'])):
   for d,v in vintage.items():
    comparator=vintage.get(offset(d,-12))
    if comparator:pts[d]=(v/comparator-1)*100
 elif typ=='in_cpi_full':
  back=p.pop('_legacy_back',None);archive=p.pop('_legacy_current',None)
  if archive is None or back is None:raise ValueError('Discontinued CPI history has not been loaded')
  for vintage in (back,archive):
   for date in vintage:
    if date<'2026-01-01':_india_change(pts,date,vintage,p['measure'])
  current=_india_records(body,'2024')
  for date in current:
   if date>='2026-01-01':_india_change(pts,date,current,p['measure'])
 elif typ=='in_cpi':
  for v in json.loads(body)['data']:
   if (v.get('state'),v.get('sector'),v.get('division'))!=('All India','Combined','CPI (General)'):continue
   n=calendar.month_name[:].index(v['month']);d=end(int(v['year']),n)
   if not v.get('index'):continue
   if d in pts and v.get('series')!='Current':continue
   pts[d]=float(v['index'])
 elif typ=='jp_gdp':
  data=list(csv.reader(io.StringIO(body.decode('cp932'))))
  idx=next(i for i,r in enumerate(data) if any('Gross Domestic Product' in c or 'GDP(Expenditure' in c or 'GDP (Expenditure' in c for c in r))
  rownames=data[idx]
  col=next(i for i,c in enumerate(rownames) if p['column'] in c)
  year=None
  for r in data[idx+1:]:
   if len(r)<=col:continue
   match=re.fullmatch(r'(?:(\d{4})/)?\s*(\d+)\s*-\s*(\d+)\.?',r[0].strip())
   if not match:continue
   if match[1]:year=int(match[1])
   if year is None:continue
   try:pts[end(year,int(match[3]))]=float(r[col].replace(',',''))
   except ValueError:continue
 else:raise ValueError(typ)
 if p.get('change'):
  t=p['change'];out={}
  for d,v in pts.items():
   pr=pts.get(offset(d,-t))
   if pr is not None and pr!=0:out[d]=(v-pr) if p.get('diff') else (v/pr-1)*100
  pts=out
 return sorted(pts.items())
def discover(body,row):
 p=row['params']
 if p['kind']=='in_trade':
  # PIB's rendered first page lists the newest matches first.
  matches=[a for a,title in links(body) if 'PRID=' in a and re.search(r'(?:total|cumulative) exports\s*\(merchandise',title,re.I) and re.search(r'services',title,re.I)]
  if not matches:raise ValueError('No official Commerce monthly merchandise and services release')
  from urllib.parse import urlsplit,parse_qs
  number=parse_qs(urlsplit(matches[0]).query)['PRID'][0]
  if not number.isdigit():raise ValueError('Unexpected PIB release ID')
  return 'https://www.pib.gov.in/PressReleasepage.aspx?PRID='+number+'&lang=1&reg=3'
 if p['kind']=='in_gdp':
  p['_old_accounts']=_india_gdp(body,p['series'],p['base_old'])
  return p['live_url']
 if p['kind']=='in_cpi_full':
  p['_legacy_back']=_india_records(body,'2012')
  return p['archive_current']
 if p['kind']=='kr_bop':
  matches=[urljoin(row['url'],a) for a,t in links(body) if re.match(r'Balance of Payments during ',t,re.I) and 'view.do?' in a]
  if not matches:raise ValueError('No new monthly BOP release')
  return matches[0]
 if p['kind']=='kr_cpi':
  page=body.decode('utf-8','replace')
  for seq,board,title in re.findall(r"""<h2>\s*<a[^>]*onclick="fn_detail\('([0-9]+)',\s*'([^']+)'\).*?>(.*?)</a>""",page,re.I|re.S):
   if re.search(r'Consumer Price (Index|Inflation|Prices)',clean(title),re.I):
    return urljoin(row['url'],'selectTbPressCenterDtl.do?boardCd='+board+'&seq='+seq)
  raise ValueError('No CPI bulletin in the price division release index')
 if p['kind']=='cn_gdp':
  rows=[it['data'] for it in json.loads(body)['resultDocs']]
  matches=[v for v in rows if v.get('url','').startswith('https://www.stats.gov.cn/') and '季度' in v.get('titleO','') and '国内生产总值' in v['titleO'] and '初步核算结果' in v['titleO']]
  if not matches:raise ValueError('No national GDP bulletin returned by the NBS search')
  return max(matches,key=lambda v:v['docDate'])['url']
 if p['kind']=='cn_bop':return urljoin(row['url'],next(a for a,t in links(body) if '.xlsx' in a and 'Balance of Payments' in t))
 if p['kind']=='cn_prelim':
  data=json.loads(body);pts={}
  for obs in data[0]:
   y=obs.get('trade_date','');v=obs.get(p['column'])
   if not re.fullmatch(r'20\d{4}|19\d{4}',y) or v is None:continue
   if obs.get('type')!='月度统计':raise ValueError('Unexpected Ministry trade dataset')
   d=end(int(y[:4]),int(y[4:]));pts[d]=float(v)/10
  if not pts:raise ValueError('Empty national trade history')
  p['_trade_history']=pts
  return p['prelim_url']
 if p['kind']=='cn_gacc':
  import national_china as cn
  return cn.discover(body,{**row,'params':{'table':'B：Monthly'}})
 if p['kind']=='jp_gdp':
  return urljoin(row['url'],next(a for a,t in links(body) if 'gdemenuea.html' in a and 'Time series table' in t))
 raise ValueError('Unknown publisher discovery')
def discover_second(body,row):
 if row['params']['kind']=='in_trade':
  from urllib.parse import urlencode
  p=row['params'];statements=_india_trade_tables(body,p['measure'])
  latest=max(statements);year,month=map(int,latest[:7].split('-'))
  fiscal=month<=5
  annualyear=year-1 if fiscal else year
  label=f'{annualyear}-{(annualyear+1)%100:02d}' if fiscal else str(annualyear)
  p['_india_trade_year']=[annualyear,fiscal];p['_india_trade_print']=statements
  return p['chart_url']+'?'+urlencode({'year':label,'type':'Export','currency':'USD','option':'petroleum'})
 if row['params']['kind']=='cn_prelim':
  import national_china as cn
  return cn.discover(body,{'url':row['params']['prelim_url'],'params':{'table':'Total Export & Import Values (in USD)'}})
 if row['params']['kind']=='in_cpi_full':
  p=row['params']
  p['_legacy_current']=_india_records(body,'2012')
  return p['live_current']
 if row['params']['kind']=='kr_bop':
  return urljoin(row['url'],next(a for a,t in links(body) if a.strip().lower().endswith('.xlsx') and ('table' in t.lower() or '.xlsx' in t.lower())))
 if row['params']['kind']=='jp_gdp':return urljoin(row['url'],next(a for a,t in links(body) if re.search(r'/gaku-jk\d+\.csv',a) and 'Real, Seasonally Adjusted' in t))
 raise ValueError('Unknown final table publication')

def _india_records(body,base_year):
 data=json.loads(body)
 if not data.get('data') or int(data.get('meta_data',{}).get('totalPages',1))>1:
  raise ValueError('MoSPI did not return its complete identified CPI series')
 records={}
 for it in data['data']:
  if (it.get('baseyear') or it.get('base_year'))!=base_year or (it['state'],it['sector'])!=('All India','Combined'):
   raise ValueError('Unexpected MoSPI CPI geography, sector or index base')
  if base_year=='2012' and (it['group'],it['subgroup'])!=('General','General-Overall'):
   raise ValueError('Unexpected 2012-base CPI basket')
  if base_year=='2024' and (it['division'],it['series'])!=('CPI (General)','Current'):
   raise ValueError('Unexpected 2024-base CPI basket')
  date=end(int(it['year']),list(calendar.month_name).index(it['month']))
  index=float(it['index']) if it.get('index') not in ('','-',None) else None
  inflation=float(it['inflation']) if it.get('inflation') not in ('','-',None) else None
  if index is not None and index<=0:raise ValueError('Non-positive CPI index')
  if date in records and records[date]!=(index,inflation):raise ValueError('Conflicting MoSPI observations within one named vintage')
  records[date]=(index,inflation)
 return records

def _india_change(pts,date,values,measure):
 index,published=values[date]
 if measure=='cpi_yoy' and published is not None:
  pts[date]=published
  return
 months={'cpi_yoy':12,'cpi_mom':1}[measure]
 prior=values.get(offset(date,-months),(None,None))[0]
 if index is not None and prior is not None:pts[date]=(index/prior-1)*100

def _india_gdp(body,series,base):
 data=json.loads(body)
 if not data.get('data') or int(data.get('meta_data',{}).get('totalPages',1))>1:
  raise ValueError('MoSPI quarterly accounts incomplete')
 values={}
 for obs in data['data']:
  if obs['indicator']!=series or obs['base_year']!=base or obs['frequency']!='Quarterly' or obs['series']!='Current' or obs['unit']!='₹ Crore':
   raise ValueError('Unexpected MoSPI expenditure measure, units, frequency or basis')
  y=int(obs['year'].split('-')[0]);q=int(obs['quarter'][1])
  if q not in range(1,5):raise ValueError('Unexpected Indian fiscal quarter')
  d=end(y+int(q==4),[6,9,12,3][q-1])
  v=float(obs['constant_price'])
  if d in values and values[d]!=v:raise ValueError('Conflicting MoSPI expenditure vintage')
  values[d]=v
 return values

def _india_trade_tables(body,measure):
 import national_china as cn
 monthly={};fiscal={}
 month_rx='|'.join(calendar.month_name[1:])
 for table in re.findall(r'<table\b.*?</table>',body.decode('utf8','replace'),re.I|re.S):
  tab=cn.table_rows(table.encode())
  if len(tab)<3 or tab[1][:2]!=['Merchandise','Exports'] or tab[2][0]!='Imports':continue
  for at,label in enumerate(tab[0][-2:]):
   if 'Billion' not in label or ('US$' not in label and 'USD' not in label):continue
   m=re.search('('+month_rx+r')\s*(20\d{2})',label,re.I)
   if not m:continue
   mo=list(calendar.month_name).index(m[1].title());yr=int(m[2]);d=end(yr,mo)
   x=float(tab[1][2+at].replace(',',''));im=float(tab[2][1+at].replace(',',''))
   target=fiscal if re.search(r'April\s*[-–]',label,re.I) else monthly
   target[d]=x-im if measure=='trade_balance' else x
 if not monthly:raise ValueError('No matching Commerce single-month merchandise table')
 for d,v in list(monthly.items()):
  if d[5:7]=='05' and d in fiscal:monthly[offset(d,-1)]=fiscal[d]-v
 return monthly
