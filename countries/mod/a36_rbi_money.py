"""RBI national money stock, using DBIE levels for history and the bank's fortnightly monetary release."""
import bisect,calendar,csv,datetime,io,re
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from fiscal_xlsx import rows
from pub35_aux import request

class Links(HTMLParser):
    def __init__(self,content):
        super().__init__(convert_charrefs=True)
        self.items=[];self.current=None;self.feed(content.decode('utf-8',errors='replace'))
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.current=[dict(attrs).get('href',''),[]]
    def handle_data(self,text):
        if self.current:self.current[1].append(text)
    def handle_endtag(self,tag):
        if tag=='a' and self.current:
            self.items.append((self.current[0],' '.join(''.join(self.current[1]).split())));self.current=None

def _number(value):
    return float(value.replace(',','').strip())

def _history(body,concept):
    data=csv.DictReader(io.StringIO(body.decode('utf-8-sig')));column=None;points={}
    for rec in data:
        if not rec['src_file'].endswith('--fortnightly.csv'):continue
        if rec['c1']=='Date':column=next(k for k,v in rec.items() if v.strip()==('3 M1' if concept=='M1' else '7 M3'));continue
        if not column or not re.fullmatch(r'\d{1,2}-[A-Za-z]{3}-\d{2}',rec['c1']):continue
        dt=datetime.datetime.strptime(rec['c1'],'%d-%b-%y').date()
        if dt.year>datetime.date.today().year:dt=dt.replace(year=dt.year-100)
        if rec[column].strip() and rec[column].strip()!='-':points[dt]=_number(rec[column])
    return points

def _periods(stocks,monthly):
    if not stocks:raise ValueError('Empty DBIE monetary stock history')
    if monthly:
        bymonth={}
        for d,x in sorted(stocks.items()):bymonth[d.year,d.month]=(d,x)
        # The ongoing month may have a midmonth observation, which is distinct from the completed month.
        latest=max(stocks)
        if latest.day<calendar.monthrange(latest.year,latest.month)[1]-7:bymonth.pop((latest.year,latest.month),None)
        return {datetime.date(y,m,calendar.monthrange(y,m)[1]):100*(v/bymonth[y-1,m][1]-1) for (y,m),(d,v) in bymonth.items() if (y-1,m) in bymonth and bymonth[y-1,m][1]}
    dates=sorted(stocks);out={}
    for d in dates:
        target=d.replace(year=d.year-1,day=min(d.day,calendar.monthrange(d.year-1,d.month)[1]))
        pos=bisect.bisect_left(dates,target)
        neighbours=dates[max(0,pos-1):pos+1]
        if not neighbours:continue
        previous=min(neighbours,key=lambda z:abs((z-target).days))
        if previous.year!=d.year-1 or abs((target-previous).days)>7 or not stocks[previous]:continue
        out[d]=100*(stocks[d]/stocks[previous]-1)
    return out

def _latest_file(content,concept):
    data=rows(content,'Press Release');head=next(r for r in data if r.get('B')=='Item')
    result=next(r for r in data if r.get('B','').strip()=='M3')
    dateline=next(r for r in data if r.get('E')=='Amount' and r.get('F')=='%' and r.get('D','').isdigit())
    date=datetime.date(1899,12,30)+datetime.timedelta(days=int(dateline['D']))
    if concept=='M3':return date,float(result['N'])
    components=[r for r in data if r.get('D') and re.match(r'^(?:i\)\s*Currency with the Public|ii\)\s*Demand Deposits with Banks|iv\).*Other.*Deposits with Reserve Bank)',r.get('B',''),re.I)]
    if len(components)!=3:raise ValueError('The RBI M1 composition changed')
    level=sum(float(r['D']) for r in components)
    return date,100*(level/(level-sum(float(r['M']) for r in components))-1)

def _release_files(content,row):
    links=Links(content).items;out={}
    for href,title in links:
        m=re.search(r'money supply for the fortnight ended on ([a-z]+ \d+, \d{4})',title,re.I)
        if m:out[datetime.datetime.strptime(m[1],'%B %d, %Y').date()]=urljoin(row['url'],href)
    if not out:raise ValueError('RBI press-release index lacks dated money supply links')
    return out

def _release_schedule(content):
    from a36_businessnz import ReleaseHTML
    dates={};published=None
    for line in ReleaseHTML(content).rows:
        if len(line)!=1:continue
        text=line[0].strip()
        if re.fullmatch(r'[A-Za-z]{3} \d{1,2}, 20\d{2}',text):
            published=datetime.datetime.strptime(text,'%b %d, %Y').date()
        match=re.search(r'money supply for the fortnight ended on ([a-z]+ \d+, \d{4})',text,re.I)
        if match and published:dates[datetime.datetime.strptime(match[1],'%B %d, %Y').date()]=published
    if not dates:raise ValueError('RBI money releases have no date-to-vintage mapping')
    return dates

def _wss_table(body,expected,concept):
    from a36_businessnz import ReleaseHTML
    table=ReleaseHTML(body).rows
    row=next((r for r in table if r and r[0]=='M3' and len(r)>=13),None)
    if not row:return None
    day=next((r[1] for r in table if len(r)>2 and r[2]=='Amount' and r[3]=='%'),None)
    if not day:return None
    actual=datetime.datetime.strptime(day.replace('.','')+' '+str(expected.year),'%b %d %Y').date()
    if actual!=expected:return None
    if concept=='M3':return _number(row[-1])
    components=[r for r in table if r and any(r[0].startswith(k) for k in ('1.1 Currency with the Public','1.2 Demand Deposits with Banks','1.4 ')) and len(r)>=13]
    if len(components)!=3:raise ValueError('Unexpected RBI WSS monetary components')
    level=sum(_number(r[2]) for r in components);delta=sum(_number(r[-2]) for r in components)
    return 100*(level/(level-delta)-1)

def parse(content,row):
    p=row['params'];concept=p['concept'];monthly=p['frequency']=='monthly'
    stocks=_history(request('GET',p['history_url']),concept);out=_periods(stocks,monthly)
    archive_end=max(stocks);schedule=_release_schedule(content);links=_release_files(content,row);covered=set()
    filtered=sorted(d for d in schedule if not monthly or d.day>=calendar.monthrange(d.year,d.month)[1]-7)
    required=set(filtered[-3:])|{d for d in filtered if d>archive_end}
    for expected in sorted(required):
        published=schedule[expected]
        # WSS is published on Fridays. Take its plain HTML table from the official dated issue index.
        friday=published+datetime.timedelta(days=(calendar.FRIDAY-published.weekday())%7)
        archive=p['wss_url']+f'{friday.month}/{friday.day:02}/{friday.year}'
        value=None
        # The first-release spreadsheet can appear ahead of Friday's WSS.
        # Request it using requests' own genuine product user agent and the same reject-all cookie policy.
        releases=Links(request('GET',links[expected])).items
        url=next((u for u,label in releases if label.casefold()=='money supply' and urlsplit(u).hostname=='rbidocs.rbi.org.in' and u.lower().endswith('.xlsx')),None)
        if url:
            import requests
            try:binary=request('GET',url,use_requests_default_ua=True)
            except requests.RequestException:binary=b''
            if binary.startswith(b'PK'):
                actual,value=_latest_file(binary,concept)
                if actual!=expected:raise ValueError('RBI press release and workbook dates differ')
        if value is None and friday<=datetime.date.today():
            issue=Links(request('GET',archive))
            document=next((urljoin(archive,u) for u,title in issue.items if re.fullmatch(r'Money Stock\s*:\s*Components and Sources',title,re.I)),None)
            if document:value=_wss_table(request('GET',document),expected,concept)
        if value is None:raise ValueError('Neither the new RBI workbook nor its corresponding WSS table is readable')
        d=expected.replace(day=calendar.monthrange(expected.year,expected.month)[1]) if monthly else expected
        out[d]=value;covered.add(d)
    if not covered:raise ValueError('No recent RBI releases recovered')
    span=sorted(set(stocks)|covered)
    if any((b-a).days>(40 if monthly else 24) for a,b in zip(span,span[1:]) if b>archive_end):raise ValueError('Gap between DBIE history and current national releases')
    return sorted((d.isoformat(),round(v,1)) for d,v in out.items())
