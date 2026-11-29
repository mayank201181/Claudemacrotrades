"""Read Swiss SECO seasonally and calendar-adjusted QNA expenditure volume levels."""
from urllib.parse import urljoin
from html import unescape
import re,calendar
from datetime import date
from fiscal_xlsx import rows
def discover(body,row):
 s=body.decode();h=[unescape(u) for u in re.findall(r'href=["\']([^"\']+)',s)]
 return urljoin(row['url'],next(u for u in h if u.split('/')[-1]=='qna_e_csa.xlsx'))
def parse(body,row):
 p=row['params'];r=rows(body,'real_q');label=p['item']
 col=next((k for a in r[:10] for k,v in a.items() if v==label),None)
 if not col:raise ValueError('Missing labelled SECO national accounts column')
 d={};out=[]
 for a in r:
  if not re.fullmatch(r'\d{4}',a.get('A','')) or a.get('B') not in ('1','2','3','4') or col not in a:continue
  quarter=int(a['B']);year=int(a['A']);j=year*4+quarter-1;d[j]=float(a[col])
  if j-p['quarters'] in d:
   month=3*quarter;stamp=date(year,month,calendar.monthrange(year,month)[1]).isoformat()
   out.append((stamp,(d[j]/d[j-p['quarters']]-1)*100))
 return out
