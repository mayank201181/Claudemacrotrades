"""Official WITS, IMF, JODI, FAO, EIA and national-series adapters, using only the standard library."""
import calendar,csv,html,io,json,re
from functools import lru_cache
from urllib.parse import urljoin
from datetime import date
def endperiod(s):
 s=str(s)
 if re.fullmatch(r'\d{4}',s):return s+'-12-31'
 s=s.replace('-M','-')
 if '-Q' in s:y,q=map(int,s.split('-Q'));m=3*q
 elif re.fullmatch(r'\d{4}-\d{2}',s):y,m=map(int,s.split('-'))
 else:return date.fromisoformat(s).isoformat()
 return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def clean(s):return ' '.join(html.unescape(re.sub('<[^>]+>',' ',s)).split())
def discover(b,row):
 p=row['params'];u=row['url'];s=b.decode('utf-8-sig',errors='replace')
 if p['kind']=='jodi':pat=r'/primary/primaryyear\d{4}\.csv'
 elif p['kind']=='fao':pat='food_price_indices_data.csv'
 else:raise ValueError('Unknown source file link')
 urls=[html.unescape(a) for a in re.findall('href=["\']([^"\']+)',s,re.I) if re.search(pat,a,re.I)]
 if not urls:raise ValueError('Publisher download missing')
 return urljoin(u,sorted(urls)[-1])
@lru_cache(3)
def wits(body):
 s=body.decode('utf-8-sig',errors='replace');years=set(re.findall(r'(?:Exports|Imports) by Country and Region in (\d{4})',s,re.I))
 if len(years)!=1:raise ValueError('WITS publication has no unique trade year')
 year=next(iter(years))
 product=s.split('Top 5 Products exports imports',1)[1].split('Top 5 Export and Import',1)[0]
 pattern=r"Product Code\s*</td>\s*<td[^>]*>\s*([^<]+).*?Product Name\s*</td>\s*<td[^>]*>([^<]+).*?</table>.*?</td><td class='alignRight'>([\d,.]+)"
 product_rows=[{'hs6':clean(hs),'product':clean(name),'usd_thousands':float(v.replace(',',''))} for hs,name,v in re.findall(pattern,product,re.S|re.I)]
 section=s.split('Top 5 Export and Import partners',1)[1]
 partners={}
 for direction,tag,prefix in [('exports','Export','XPRT'),('imports','Import','MPRT')]:
  a=[]
  for row in re.findall(r'<tr>(.*?)</tr>',section,re.S|re.I):
   if '/TradeFlow/'+tag+'/Indicator/'+prefix+'-TRD-VL/Partner/' not in row:continue
   m=re.search(r'/Indicator/'+prefix+r'-TRD-VL/Partner/([^/]+)/Product/[^>]+>([\d,.]+)</a>',row)
   share=re.search(r'/Indicator/'+prefix+r'-PRTNR-SHR[^>]*>([\d,.]+)</a>',row)
   label=re.search(r'</span>([^<]+)</td>',row)
   if m and share and label:a.append(dict(partner=clean(label[1]),iso=m[1],usd_millions=float(m[2].replace(',','')),share_pct=float(share[1].replace(',',''))))
  partners[direction]=a
 return year,product_rows,partners
@lru_cache(5)
def imf_group(b):
 result={}
 for x in csv.DictReader(io.StringIO(b.decode('utf-8-sig'))):
  try:d=endperiod(x['TIME_PERIOD']);v=float(x['OBS_VALUE'])
  except (ValueError,KeyError):continue
  k=(x['COUNTRY'],x['INDICATOR'],x.get('COUNTERPART_COUNTRY',''));result.setdefault(k,{})[d]=v
 return result
def _annual_growth(d):
 months={k[:7]:v for k,v in d.items()};out=[]
 for k,v in d.items():
  prev=months.get(str(int(k[:4])-1)+k[4:7])
  if prev:out.append((k,100*(v/prev-1)))
 return out
@lru_cache(2)
def stocks(b):
 rows={}
 for x in csv.DictReader(io.StringIO(b.decode('utf-8-sig'))):
  if (x['ENERGY_PRODUCT'],x['FLOW_BREAKDOWN'],x['UNIT_MEASURE'])!=('CRUDEOIL','CLOSTLV','KBBL'):continue
  try: v=float(x['OBS_VALUE'])
  except ValueError:continue
  rows.setdefault(x['REF_AREA'],[]).append((endperiod(x['TIME_PERIOD']),v))
 return rows
def parse(b,row):
 p=row['params'];kind=p['kind']
 if kind=='wits':
  year,products,partners=wits(b);key=p['key']
  if key=='products':a=products[:5] if p['flow']=='exports' else products[5:]
  else:a=partners[p['flow']]
  if len(a)!=5 or (key=='products' and len(products)!=10):raise ValueError('Five ranked entries per flow required')
  if key=='partners' and p.get('china'):
   x=next((x for x in a if x['iso']=='CHN'),None)
   if not x:raise ValueError('China is outside the top five')
   return [(endperiod(year),x['share_pct'])]
  return [(endperiod(year),json.dumps(a,ensure_ascii=False,separators=(',',':')))]
 if kind=='fao':
  a=list(csv.reader(io.StringIO(b.decode('utf-8-sig'))));return [(endperiod(i[0]),float(i[1])) for i in a if i and re.fullmatch(r'\d{4}-\d\d',i[0]) and i[1].strip()]
 if kind=='jodi':
  current=stocks(b).get(p['iso'],[])
  if not p.get('history_seed') or not current:return current
  import gzip
  from pathlib import Path
  frozen=json.loads(gzip.decompress((Path(__file__).parent/p['history_seed']).read_bytes()))[p['iso']]
  return sorted({**frozen,**dict(current)}.items())
 if kind=='eia':
  j=json.loads(b.decode('utf-8-sig'));s=next(s for s in j['series'] if s['name'].lower()=='total lower 48 states')
  return [(d,float(v)) for d,v in s['data']]
 if kind=='oecdmoney':
  rr=csv.DictReader(io.StringIO(b.decode('utf-8-sig')))
  levels={endperiod(x['TIME_PERIOD']):float(x['OBS_VALUE']) for x in rr if x['REF_AREA']==p['iso'] and x['MEASURE']==p['code'] and x.get('OBS_VALUE') and x.get('OBS_STATUS') not in ('L','M')}
  return _annual_growth(levels)
 if kind=='tic':
  txt=b.decode('utf-8-sig');tab=txt.split('country\tcountry_code\tdate\t',1)[1]
  rr=csv.DictReader(io.StringIO('country\tcountry_code\tdate\t'+tab),delimiter='\t')
  return [(endperiod(x['date']),float(x[p['field']])) for x in rr if x.get('country')==p['country_name'] and re.fullmatch(r'-?[0-9.]+',x.get(p['field'],'') or '')]
 if kind=='ecb_bls':
  rr=csv.DictReader(io.StringIO(b.decode('utf-8-sig')));out=[]
  for x in rr:
   label=x.get('TIME_PERIOD','')
   if not x.get('OBS_VALUE') or not re.fullmatch(r'\d{4}-Q[1-4]',label):continue
   month=1+3*(int(label[-1])-1)
   out.append((date(int(label[:4]),month,1).isoformat(),float(x['OBS_VALUE'])))
  return out
 if kind=='ecb':
  return [(endperiod(x['TIME_PERIOD']),float(x['OBS_VALUE'])) for x in csv.DictReader(io.StringIO(b.decode('utf-8-sig'))) if x.get('OBS_VALUE') and x.get('TIME_PERIOD')]
 if kind=='fred':
  rr=csv.DictReader(io.StringIO(b.decode('utf-8-sig')));ds={}
  for x in rr:
   try:v=float(x[p['id']])
   except (ValueError,KeyError):continue
   d=x.get('observation_date') or x.get('DATE');ds[endperiod(d[:7]) if p['frequency']=='monthly' else d]=v
  return _annual_growth(ds) if p['yoy'] else sorted(ds.items())
 if kind=='power':
  j=json.loads(b);dimensions=j['id'];cats={k:j['dimension'][k]['category']['index'] for k in dimensions};out=[]
  for t in cats['time']:
   idx=0
   for dim,size in zip(dimensions,j['size']):
    option=p['iso'] if dim=='geo' else t if dim=='time' else next(iter(cats[dim]))
    idx=idx*size+cats[dim][option]
   value=j['value'].get(str(idx)) if isinstance(j['value'],dict) else j['value'][idx]
   if value is not None:out.append((t[:4]+('-06-30' if t.endswith('S1') else '-12-31'),float(value)))
  return out
 if kind=='witscommodity':
  y,pr,_=wits(b)
  for x in pr[:5]:
   h=x['hs6'].zfill(6)
   if int(h[:2]) in (*range(1,15),25,26,27) or h.startswith(('1801','4403','7102','7106','7108','7110')):
    return [(endperiod(y),json.dumps(x,ensure_ascii=False,separators=(',',':')))]
  return []
 if kind=='imfworld':
  g=imf_group(b);exp=g.get((p['iso'],'XG_FOB_USD','G001'),{});imp=g.get((p['iso'],'MG_CIF_USD','G001'),{})
  return sorted((d,v-imp[d]) for d,v in exp.items() if d in imp) if p['balance'] else sorted(exp.items())
 if kind=='imts':
  from pathlib import Path
  valid=json.loads((Path(__file__).parent/'imts_economies.json').read_text())
  grouped=imf_group(b);periods={};world=grouped.get((p['iso'],p['code'],'G001'),{})
  for (iso,code,partner),pts in grouped.items():
   if iso!=p['iso'] or code!=p['code'] or partner not in valid:continue
   for d,v in pts.items():periods.setdefault(d,[]).append((partner,v))
  out=[]
  for d,vals in sorted(periods.items()):
   w=world.get(d);total=sum(v for _,v in vals)
   if not w or len(vals)<25 or not 0.90<=total/w<=1.10:continue
   if p.get('china_share'):
    v=dict(vals).get('CHN')
    if v is not None:out.append((d,100*v/w))
   else:
    val=[{'iso':i,'partner':valid[i],'usd':v,'share_pct':round(100*v/w,4)} for i,v in sorted(vals,key=lambda kv:(-kv[1],kv[0]))[:5]]
    out.append((d,json.dumps(val,ensure_ascii=False,separators=(',',':'))))
  return out
 if kind=='imf':
  g=imf_group(b);lookup=lambda code:g.get((p['iso'],code,''),{});d=lookup(p['code'])
  if p.get('other'):
   other=lookup(p['other']);d={k:v+other[k] for k,v in d.items() if k in other}
  if p.get('inverse'):d={k:10000/v for k,v in d.items() if v}
  if p.get('yoy'):return sorted(_annual_growth(d))
  scale=p.get('emit_scale',1)
  return sorted((k,v*scale) for k,v in d.items())
 raise ValueError('Unknown transform '+kind)
