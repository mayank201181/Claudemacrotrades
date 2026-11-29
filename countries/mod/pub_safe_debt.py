"""State Administration of Foreign Exchange gross external debt table by sector, original maturity."""
import re
from html.parser import HTMLParser
from urllib.parse import urljoin
from fiscal_xlsx import rows
from pub_debt import period_end
class Links(HTMLParser):
 def __init__(self):super().__init__();self.urls=[]
 def handle_starttag(self,t,a):
  v=dict(a)
  if t=='a' and re.search(r'\.xlsx(?:\?|$)',v.get('href',''),re.I):self.urls.append(v['href'])
def discover(body,row):
 h=Links();h.feed(body.decode(errors='replace'))
 if len(set(h.urls))!=1:raise ValueError('Ambiguous SAFE debt workbook on time-series landing page')
 return urljoin(row['url'],h.urls[0])
def parse(body,row):
 tab=rows(body,'Sheet1')
 title=' '.join(tab[0].values()).lower()
 if '100 million us dollars' not in title:raise ValueError('Unexpected SAFE units')
 labels=next(v for v in tab if any(re.fullmatch(r'\d{4}Q[1-4]',z) for z in v.values()))
 id_=row['params']['kind']
 if id_=='short':
  if not any('contractual (original) maturity' in ' '.join(v.values()).lower() for v in tab):raise ValueError('Missing short-term maturity definition')
  selected=[x for x in tab if x.get('B','').strip().lower()=='short-term']
  if len(selected)!=4:raise ValueError('Expected four distinct institutional sector totals')
 else:selected=[x for x in tab if x.get('B','').strip().lower()=='gross external debt position']
 if not selected:raise ValueError('Missing SAFE series')
 all_points=[(period_end(period),sum(float(z[col]) for z in selected)*10**8) for col,period in labels.items() if re.fullmatch(r'\d{4}Q[1-4]',period) and all(z.get(col) for z in selected)]
 return all_points if row["params"].get("full_history") else all_points[-24:]
