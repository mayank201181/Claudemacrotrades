"""Read RBI survey tables, preserving the calendar month in which the fiscal quarter ended."""
import calendar,datetime,re,html,unicodedata
from decimal import Decimal,ROUND_HALF_UP

def clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',s)).split()).strip()

def tables(b):
    s=b.decode('utf8','replace')
    for block in re.finditer('<table\\b(?:(?!<table\\b).)*?</table>',s,re.I|re.S):
        t=[]
        for row in re.finditer('<tr\\b[^>]*>(.*?)</tr>',block[0],re.I|re.S):
            cells=[clean(c) for c in re.findall('<t[dh]\\b[^>]*>(.*?)</t[dh]>',row[1],re.I|re.S)]
            if cells:t.append(cells)
        if t:yield t

def fm(y,m):return datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()

def fiscal(text):
    txt=unicodedata.normalize('NFKC',text).replace('–','-').replace('‐','-').replace('‑','-')
    m=re.search(r'Q([1-4])\s*[:\-\s]+\s*(20\d\d)',txt,re.I)
    if m:
        q,y=map(int,m.groups());return fm(y+(q==4),(q%4+1)*3)
    legacy=re.search(r'(?:Jan\w*|Apr\w*|Jul\w*|Oct\w*)\s*[-–]\s*(Mar|Jun|Sep|Dec)\w*\s*[- ]?\s*(20\d\d|\d\d)\b',txt,re.I)
    if legacy:
        mo=list(calendar.month_abbr).index(legacy[1].title());y=int(legacy[2]);return fm(y if y>=1900 else 2000+y,mo)
    return None

def month(text):
    m=re.search(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[- –/\s]+(\d{4}|\d{2})\b',text,re.I)
    if not m:return None
    mo=list(calendar.month_abbr).index(m[1].title());y=int(m[2]);return fm(y if y>1900 else 2000+y,mo)

def number(s):
    if re.fullmatch(r'-?\d+(?:\.\d+)?',s):return float(s)
    return None

def ios_column(header, measure):
    # Expanded tables insert two BAI change columns before the BEI level.
    if measure=='bai':return 1
    return 4 if 'change over previous' in header.lower() else 2

def extract(body,kind,measure):
    result={};components={}
    for t in tables(body):
        text=' '.join(' '.join(x) for x in t[:4]);title=' '.join(t[0]);labels={i:' '.join(x) for i,x in enumerate(t)}
        if kind=='rbi_ob' and re.search('Capacity Utilisation',title,re.I) and 'Number of' in text:
            for x in t:
                d=fiscal(x[0])
                if d and len(x)>=3 and number(x[2]) is not None:result[d]=float(x[2])
        if kind=='rbi_ob' and re.search('Capacity Utilisation',title,re.I):
            head=next((x for x in t if x[0].strip().lower()=='quarter'),[])
            if head:
                cu=next((x for x in t if x[0].strip().lower()=='cu'),[])
                for label,val in zip(head[1:],cu[1:]):
                    d=fiscal(label)
                    if d and number(val) is not None:result[d]=float(val)
                cols=[i for i,n in enumerate(head) if re.search(r'CU\s*\(in latest survey round\)',n,re.I)]
                if cols:
                    for x in t:
                        d=fiscal(x[0]);i=cols[0]
                        if d and len(x)>i and number(x[i]) is not None:result[d]=float(x[i])
        if kind=='rbi_ios' and 'Business Expectation Index' in title and ('ASSESSMENT' in text.upper()):
            col=ios_column(text,measure)
            for x in t:
                d=fiscal(x[0])
                if d and len(x)>col and number(x[col]) is not None:result[d]=float(x[col])
        elif kind=='rbi_ios' and ('Business Assessment Index' in text or 'BAI' in text) and ('Business Expectations Index' in text or 'BEI' in text):
            col=ios_column(text,measure)
            for x in t:
                d=fiscal(x[0])
                if d and len(x)>col and number(x[col]) is not None:result[d]=float(x[col])
        if kind=='rbi_cc' and 'Perceptions and Expectations on' in title:
            v=re.search(r'(General Economic Situation|Employment|Price Level|Income|Spending)\s*$',title,re.I)
            if not v:continue
            for x in t:
                d=month(x[0])
                if d and len(x)>=9 and number(x[4]) is not None:components.setdefault(d,{})[v[1].lower()]=Decimal(x[4])
    if kind=='rbi_cc':
        for d,vals in components.items():
            if len(vals)==5:
                result[d]=float((100+sum(vals.values())/len(vals)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP))
        # Prefer the contemporary headline as published over rounding an average of rounded responses.
        plain=clean(body.decode('utf8','replace'))
        m=re.search(r'Current Situation Index\s*\(CSI\)\s*\d?\s*(?:(?!\.|\d).){0,90}?(?:at|to|of|was|stood)\s+(\d+\.\d+)\b',plain,re.I)
        if m and result:
            dates=sorted(result);result[dates[-1]]=float(m[1])
            prior=re.match(r'\s+from\s+(\d+\.\d+)',plain[m.end():],re.I)
            if prior and len(dates)>1:result[dates[-2]]=float(prior[1])
    if kind=='rbi_ios' and measure=='bei':
        # The survey is answered in the preceding quarter. Chart at the survey date,
        # with the forward horizon printed in the label, as in the policy release.
        result={fm((y:=int(d[:4]))-int((m:=int(d[5:7]))==3), (m-4)%12+1):v for d,v in result.items()}
    return result
