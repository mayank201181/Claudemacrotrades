"""Read future sovereign auction dates. The value is ISO date text; the observation date is the schedule-check day."""
import csv,json,re,html,datetime as dt,calendar,xml.etree.ElementTree as ET
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

# Keep in sync with auctionZone in site/countries.js. Schedules use civil
# dates, so today's auction remains eligible through local midnight.
ZONES = {
 'us_xml':'America/New_York', 'us':'America/New_York', 'ca':'America/Toronto',
 'de':'Europe/Berlin', 'es':'Europe/Madrid', 'fr':'Europe/Paris',
 'jp':'Asia/Tokyo', 'tw':'Asia/Taipei', 'nz':'Pacific/Auckland',
}

def issuer_day(mode, now):
 return now.astimezone(ZoneInfo(ZONES[mode])).date()

def clean(x):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]*>',' ',x))).strip()
def rows(body):
 s=body.decode('utf-8',errors='replace')
 for tr in re.findall(r'(?si)<tr\b[^>]*>(.*?)</tr>',s):
  yield [clean(t) for t in re.findall(r'(?si)<t[dh]\b[^>]*>(.*?)</t[dh]>',tr)]
def links(body):
 return [(html.unescape(l),clean(t)) for l,t in re.findall(r'''(?si)<a\b[^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>''',body.decode(errors='replace'))]
def discover(body,row):
 p=row['params'];ref=issuer_day(p['mode'],dt.datetime.now(dt.timezone.utc))
 if p['mode']=='nz':
  matches={m[1].lower()+' '+m[2]:urljoin(row['url'],l) for l,t in links(body) for m in [re.search(r'Government Bond Tender Schedule\s*[-–]\s*([A-Za-z]+) (\d{4})',t,re.I)] if m}
  getkey=lambda day:day.strftime('%B %Y').lower()
  now=getkey(ref);then=getkey(ref.replace(day=28)+dt.timedelta(days=5))
  if now not in matches:raise ValueError('No current NZGB monthly tender schedule in news index')
  p['_next']=matches.get(then,matches[now]);return matches[now]
 if p['mode']=='jp':
  links_={k:v for v,t in links(body) for k in re.findall(r'/(\d{4})e\.htm',v)}
  now=ref.strftime('%y%m');then=(ref.replace(day=28)+dt.timedelta(days=5)).strftime('%y%m')
  if now not in links_:raise ValueError('Current JGB auction calendar missing')
  p['_next']=urljoin(row['url'],links_.get(then,links_[now]));return urljoin(row['url'],links_[now])
 if p['mode']=='tw':
  return urljoin(row['url'],next(v for v,t in links(body) if re.search(r'Announcement of Government Bond and Treasury Bill Issuance in the',t,re.I)))
 raise ValueError('unknown calendar catalogue')
def discover_second(body,row):
 p=row['params'];p['_current']=events(body,p['mode']);return p['_next']
def events(body,mode):
 if mode=='us_xml':
  return sorted({x.text for x in ET.fromstring(body).findall('.//AuctionCalendarDate/AuctionDate') if re.fullmatch(r'\d{4}-\d\d-\d\d',x.text or '')})
 if mode=='us':
  rr=json.loads(body)['data'];latest=max(x['record_date'] for x in rr)
  return sorted({r['comp_auction_close_date'] for r in rr if r['record_date']==latest and re.fullmatch(r'\d{4}-\d\d-\d\d',r.get('comp_auction_close_date',''))})
 if mode=='ca':
  return sorted({o['AUC_SCHED_AUCTION_DATE']['v'] for o in json.loads(body)['observations'] if o.get('AUC_SCHED_AUCTION_DATE')})
 rr=list(rows(body));out=[]
 if mode=='fr':
  for v in re.findall(r'next issuance of (?:BTFs?|OATs?)[^:]{0,25}:\s*(?:[A-Za-z]+,? )?(\d{1,2} [A-Za-z]+ \d{4})',clean(body.decode(errors='replace')),re.I):out.append(dt.datetime.strptime(v,'%d %B %Y').date().isoformat())
  return sorted(set(out))
 if mode=='nz':
  for r in rr:
   if len(r)==6 and re.fullmatch(r'\d+',r[0]) and re.fullmatch(r'\d{1,2}-[A-Za-z]{3}-\d{2}',r[4]):
    out.append(dt.datetime.strptime(r[4],'%d-%b-%y').date().isoformat())
  return sorted(set(out))
 if mode=='tw':
  title=clean(body.decode(errors='replace'))
  y=re.search(r'Quarter of FY(\d{4})',title,re.I)[1]
  for r in rr:
   if not r or not re.search('auction date',r[0],re.I):continue
   for t in r[1:]:
    m=re.search(r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d+)',t,re.I)
    if m:out.append(dt.datetime.strptime(m[1]+' '+m[2]+' '+y,'%B %d %Y').date().isoformat())
  return sorted(set(out))
 for r in rr:
  if not r:continue
  if mode=='de':
   m=re.fullmatch(r'\d\d\.\d\d\.\d{4}',r[0]);x=r[0] if m and len(r)>2 else None;fmt='%d.%m.%Y'
  elif mode=='es':
   x=next((t for t in r if re.fullmatch(r'\d\d\.\d\d\.\d{4}',t)),None);fmt='%d.%m.%Y'
   if sum(bool(re.fullmatch(r'\d\d\.\d\d\.\d{4}',t)) for t in r)<4:x=None
  elif mode=='jp':
   x=r[0].replace('.','') if re.fullmatch(r'[A-Za-z]{3,9}\.? \d+, \d{4}',r[0]) else None;fmt='%b %d, %Y'
   if x:x=x[:3]+x[x.index(' '):]
  else:raise ValueError(mode)
  if x:out.append(dt.datetime.strptime(x,fmt).date().isoformat())
 return sorted(set(out))
def parse(body,row):
 p=row['params'];now=dt.datetime.now(dt.timezone.utc)
 today=issuer_day(p['mode'],now).isoformat()
 values=sorted({v for v in events(body,p['mode'])+p.get('_current',[]) if v>=today})
 # Keep the published UTC check date (source_map.csv). The local auction
 # date can already be a day ahead of fetch_all's Singapore cutoff.
 return [(now.date().isoformat(),values[0])] if values else []
