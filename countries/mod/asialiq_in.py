import datetime as dt
import html
import re


def tabrows(body):
    s = body.decode('utf-8-sig')
    for line in re.findall(r'<tr\b.*?</tr>',s,re.S|re.I):
        cells = re.findall(r'<t[dh]\b.*?</t[dh]>', line, re.S|re.I)
        yield [' '.join(html.unescape(re.sub('<[^>]+>',' ',cell)).split()) for cell in cells]


def parse(body,row):
    rows = list(tabrows(body))
    headings = next(r for r in rows if 'Year-on-Year' in r and any('Fortnight' in v for v in r))
    year = int(headings[0])
    dates = next(r for r in rows if len(r)>6 and r[0].startswith('Mar') and 'Amount' in r)
    d = dt.datetime.strptime(str(year)+' '+dates[1].replace('.',''), '%Y %b %d').date()
    p=row['params']
    chosen=[next(r for r in rows if r and r[0].startswith(k)) for k in p['labels']]
    if len(chosen)==1:
        n=float(chosen[0][-1])
    else:
        totals=sum(float(r[2]) for r in chosen)
        previous=totals-sum(float(r[-2]) for r in chosen)
        n=(totals/previous-1)*100
    return [(d.isoformat(),n)]
