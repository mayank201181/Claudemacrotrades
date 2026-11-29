"""Extract Banxico annual decision-calendar dates from the labeled PDF table."""
import re,zlib
from datetime import date
def runs(b):
 for match in re.finditer(rb'stream\r?\n(.*?)\r?\nendstream',b,re.S):
  try:d=zlib.decompress(match[1])
  except zlib.error:continue
  if b' TJ' not in d or b'BT' not in d:continue
  out=[]
  for block in re.findall(rb'\bBT\b(.*?)\bET\b',d,re.S):
   p=re.search(rb'[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+([-\d.]+)\s+([-\d.]+)\s+Tm',block)
   ts=re.findall(rb'\(((?:\\.|[^\\()])*)\)',block)
   if p and ts:out.append((float(p[1]),float(p[2]),b''.join(ts).decode('latin1')))
  if out:yield out

MONTHS='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
def decision_dates(body):
    for blocks in runs(body):
        labels=[(round(x),y,v.strip().lower()) for x,y,v in blocks if v.strip().lower() in MONTHS]
        if not labels:continue
        mx=max({x for x,_,_ in labels},key=lambda x:sum(e[0]==x for e in labels))
        rowlabels=[(y,v) for x,y,v in labels if x==mx]
        if len(rowlabels)!=len(MONTHS):continue
        full=' '.join(v for _,_,v in blocks)
        ymatch=re.search(r'calendario considera ocho fechas.{0,120}?monetaria en (20\d{2})',full,re.I)
        if not ymatch:continue
        y=int(ymatch[1])
        lo=next(x for x,_,v in blocks if v.startswith('Anuncios de'))
        hi=next(x for x,_,v in blocks if v.startswith('Minutas sobre'))
        out=[]
        for yline,mon in rowlabels:
            digits=[(x,v.strip()) for x,yp,v in blocks if lo<=x<hi and abs(yp-yline)<0.7 and v.strip().isdigit()]
            if digits:out.append(date(y,MONTHS.index(mon)+1,int(''.join(v for _,v in sorted(digits)))).isoformat())
        if len(out)!=8:raise ValueError('Incomplete monetary decision table')
        return sorted(out)
    raise ValueError('No annual policy decision table found')
def discover(body,row):
    return row['url'] if any(d>=date.today().isoformat() for d in decision_dates(body)) else row['params']['next_document']
def parse(body,row):
    today=date.today().isoformat()
    return [(today,next(d for d in decision_dates(body) if d>=today))]
