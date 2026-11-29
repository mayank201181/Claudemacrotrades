"""BCB statutory Copom meeting calendar, selecting the decision on the last day."""
import json,re
from html import unescape
from datetime import date
MONTHS='janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()
def decision_dates(body):
    doc=json.loads(body)['conteudo'][0]
    t=' '.join(unescape(re.sub('<[^>]*>',' ',doc['Texto'])).split());y=int(re.search(r'ano de (20\d{2})',t,re.I)[1])
    return sorted(date(y,MONTHS.index(m.lower())+1,int(d)).isoformat() for d,m in re.findall(r'\d{1,2}\s+e\s+(\d{1,2})\s+(?:de\s+)?('+'|'.join(MONTHS)+r')',t,re.I))
def discover(body,row):
    today=date.today().isoformat()
    return row['url'] if any(d>=today for d in decision_dates(body)) else row['params']['next_document']
def parse(body,row):
    today=date.today().isoformat();return [(today,next(d for d in decision_dates(body) if d>=today))]
