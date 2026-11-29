"""Federal Reserve Financial Accounts X.2, actual quarterly columns and percent precision."""
import re
from pub_rbi_debt import read
from pub_debt import period_end
def parse(body,row):
 table=read(body).rows
 head=next(r for r in table if r[:3]==['Line','Series','Description'])
 code=row['params']['series']
 line=next(r for r in table if len(r)>2 and r[1].replace(' ','')==code+'.Q')
 if 'Loans Past Due 90+ Days or Nonaccrual as a Percent of Total Gross Loans' not in line[2]:
  raise ValueError('Federal Reserve FSI definition changed.')
 out={}
 for k,d in enumerate(head):
  m=re.fullmatch(r'(\d{4})\s*Q([1-4])',d)
  if m and line[k]:
   try:v=float(line[k])
   except ValueError:continue
   out[period_end(m[1]+'-Q'+m[2])]=v
 return sorted(out.items())
