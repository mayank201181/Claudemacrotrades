"""METI/e-Stat monthly, seasonally adjusted production index. Native 2020 base."""
import re,calendar
from datetime import date
from fiscal_xlsx import rows
def parse(body,row):
 tab=rows(body,'生産')
 if not any('季節調整済指数' in ' '.join(r.values()) and '2020' in ' '.join(r.values()) and '付加価値額生産' in ' '.join(r.values()) for r in tab[:4]):
  raise ValueError('Unexpected production measure, seasonal adjustment or base.')
 hdr=next(r for r in tab if r.get('A')=='品目番号' and r.get('B')=='品目名称')
 series=next(r for r in tab if r.get('B')=='鉱工業' and r.get('A')=='1000000000')
 out={}
 for k,p in hdr.items():
  if not re.fullmatch(r'\d{6}',p):continue
  yr,mo=int(p[:4]),int(p[4:]);v=series.get(k)
  if v and v not in ('-','—','…'):out[date(yr,mo,calendar.monthrange(yr,mo)[1]).isoformat()]=float(v)
 return sorted(out.items())
