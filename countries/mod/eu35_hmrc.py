"""Resolve HMRC's latest national customs release and convert its published totals at BoE FX."""
import calendar,csv,html,io,json,re,zipfile,xml.etree.ElementTree as ET
from datetime import datetime,date
from urllib.parse import urljoin

def discover(body,row):
 docs=json.loads(body)['links']['documents'];candidates=[]
 for doc in docs:
  label=re.fullmatch(r'UK overseas trade in goods statistics:\s*([A-Za-z]+ \d{4})',doc['title'],re.I)
  if not label or doc.get('withdrawn'):continue
  try:when=datetime.strptime(label[1],'%B %Y')
  except ValueError:continue
  if doc['web_url'].startswith('https://www.gov.uk/government/statistics/'):candidates.append((when,doc['web_url']))
 if not candidates:raise ValueError('HMRC collection lists no monthly national release')
 ordered=sorted(candidates)
 if len(ordered)>12:row['_hmrc_older_release']=ordered[-13][1]
 return ordered[-1][1]

def discover_second(body,row):
 urls=[]
 for href,title in re.findall(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',body.decode(),re.S|re.I):
  label=' '.join(html.unescape(re.sub('<[^>]+>',' ',title)).split()).lower()
  if label.startswith('total uk monthly trade in goods,') and href.endswith('.ods'):
   urls.append(urljoin('https://www.gov.uk/',html.unescape(href)))
 if len(set(urls))!=1 or not urls[0].startswith('https://assets.publishing.service.gov.uk/'):raise ValueError('HMRC total monthly goods table missing or ambiguous')
 return urls[0]

def national(body):
 xml=ET.fromstring(zipfile.ZipFile(io.BytesIO(body)).read('content.xml'));series={}
 for sheet in (node for node in xml.iter() if node.tag.endswith('}table')):
  indexes=None
  for rr in sheet:
   if not rr.tag.endswith('}table-row'):continue
   cells=[' '.join(cell.itertext()).strip() for cell in rr if cell.tag.endswith('}table-cell')]
   if cells[:2]==['Year','Month']:
    low=[x.lower() for x in cells]
    indexes=(next(i for i,x in enumerate(low) if x.startswith('total exports')),next(i for i,x in enumerate(low) if x.startswith('total imports')))
   if not indexes or not cells or not re.fullmatch(r'\d{4}',cells[0]):continue
   year=int(cells[0]);mo=datetime.strptime(cells[1],'%B').month;period=date(year,mo,calendar.monthrange(year,mo)[1]).isoformat()
   if period in series:raise ValueError('Duplicated month in HMRC release')
   series[period]=[float(cells[i].replace(',','')) for i in indexes]
 if not series:raise ValueError('Empty UK trade release')
 return series

def parse(body,row):
 from pub35_aux import request
 p=row['params'];fxbody=request('GET',p['fx_url'])
 dates={}
 for x in csv.DictReader(io.StringIO(fxbody.decode('utf-8-sig'))):
  if x.get('XUMAUSS'):dates[datetime.strptime(x['DATE'],'%d %b %Y').strftime('%Y-%m')]=float(x['XUMAUSS'])
 if not dates:raise ValueError('Bank of England monthly USD/GBP average unavailable')
 series=national(body)
 # The archive comes from an earlier issue of the same government table; revised current-vintage observations win.
 if p.get('history_file'):
  from pathlib import Path
  prefix=json.loads((Path(__file__).parent/p['history_file']).read_text())
  def month_key(d):return int(d[:4])*12+int(d[5:7])
  cur_start=min(map(month_key,series));cur_end=max(map(month_key,series));old_end=max(map(month_key,prefix))
  if (old_end+1<cur_start or cur_end-min(map(month_key,prefix))<p['minimum_months']-1) and row.get('_hmrc_older_release'):
   previous_page=request('GET',row['_hmrc_older_release'])
   previous_url=discover_second(previous_page,row)
   prefix=national(request('GET',previous_url))
  all_native={**prefix,**series}
  # Only a contiguous current block is a usable historical context if the publisher changes editions.
  month_to_date={month_key(d):d for d in all_native};start=cur_end
  while start-1 in month_to_date:start-=1
  series={d:v for d,v in all_native.items() if month_key(d)>=start}
 out=[]
 for d,(exports,imports) in sorted(series.items()):
  if d[:7] not in dates:continue
  v=exports if p['measure']=='exports' else exports-imports
  out.append((d,v/1e9*dates[d[:7]]))
 return out
