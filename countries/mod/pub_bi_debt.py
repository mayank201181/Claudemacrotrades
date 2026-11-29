"""Bank Indonesia and Ministry of Finance SULNI, quarterly observations from monthly stock table I.5."""
import calendar,io,re,zipfile
from datetime import date
from urllib.parse import urljoin
from fiscal_xlsx import rows
from pub_safe_debt import Links
from html.parser import HTMLParser
class Anchors(HTMLParser):
 def __init__(self):super().__init__();self.hrefs=[]
 def handle_starttag(self,t,a):
  if t=='a' and dict(a).get('href'):self.hrefs.append(dict(a)['href'])
def urls(b):
 p=Anchors();p.feed(b.decode(errors='replace'));return list(dict.fromkeys(p.hrefs))
def discover(b,r):
 # The publisher's listing orders issues most recent first.
 link=next(x for x in urls(b) if re.search(r'/sulni/Pages/SULNI-[^/?]+-\d{4}\.aspx',x,re.I))
 return urljoin(r['url'],link)
def discover_second(b,r):
 link=next(x for x in urls(b) if re.search(r'/sulni/Documents/[^?]+\.zip',x,re.I))
 return urljoin(r['url'],link)
def parse(b,r):
 with zipfile.ZipFile(io.BytesIO(b)) as outer:
  book=next(p for p in outer.namelist() if re.search(r'TABEL_INDONESIA[^/]*\.xlsx$',p,re.I));tab=rows(outer.read(book),'TabI.5')
 if not any('Original Maturity' in str(line) and 'Million of USD' in str(line) for line in tab):raise ValueError('SULNI units or maturity definition changed')
 yhdr=next(v for v in tab if sum(z.isdigit() and len(z)==4 for z in v.values())>=4);mhdr=next(v for v in tab if 'Jan' in v.values() and 'Mar' in v.values())
 groups={};name=None
 for v in tab:
  btxt=v.get('B','').strip()
  if 'Short Term Debt' in btxt:name='short'
  elif 'Long Term Debt' in btxt:name='long'
  elif btxt.startswith('TOTAL'):name='all'
  if name and v.get('F','').strip().upper()=='TOTAL':groups[name]=v
 values=groups[r['params']['kind']];y=None;out=[]
 months={v.lower():k for k,v in enumerate(calendar.month_abbr) if k}
 for k,z in mhdr.items():
  if k in yhdr:y=int(yhdr[k])
  mo=months.get(re.sub(r'[^a-z]','',z.lower())[:3])
  if y and mo in (3,6,9,12) and k in values:out.append((date(y,mo,calendar.monthrange(y,mo)[1]).isoformat(),float(values[k])*10**6))
 return out if r["params"].get("full_history") else out[-24:]
