"""National release composition. Supplemental bodies use the same recorded no-cookie requests."""
import calendar
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlencode,urljoin
import apac35
import national_china

class AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items=[]
        self.href=None
        self.label=''
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.href=dict(attrs).get('href')
            self.label=''
    def handle_data(self,data):
        if self.href:self.label+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.href:
            self.items.append((self.href,self.label.strip()))
            self.href=None

def anchors(body):
    parser=AnchorParser()
    parser.feed(body.decode('utf-8','replace'))
    return parser.items

def fetch(url):
    import pub35_aux
    return pub35_aux.request('GET',url)

def get_many(urls):
    urls=list(dict.fromkeys(urls))
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(zip(urls,pool.map(fetch,urls)))

def discover(body,row):
    p=row['params']
    if p['kind']=='cn_gdp_full_yoy':return apac35.discover(body,{**row,'params':{'kind':'cn_gdp'}})
    if p['kind']=='cn_safe_current':
        return apac35.discover(body,{**row,'params':{'kind':'cn_bop'}})
    if p['kind']=='in_merchandise':
        return apac35.discover(body,{**row,'params':{'kind':'in_trade'}})
    raise ValueError('Unsupported discovery')

def parse(body,row):
    p=row['params']
    if p['kind']=='cn_safe_current':return safe_history(body,row)
    if p['kind']=='cn_gdp_full_yoy':return china_gdp_yoy(body,row)
    if p['kind']=='in_irfcl':return rbi_reserves(body,row)
    if p['kind']=='kr_core_mom':return korea_core(body,row)
    if p['kind']=='in_bop':return rbi_bop(body,row)
    if p['kind']=='in_merchandise':return india_trade(body,row)
    raise ValueError('Unknown national publication')

def first_safe_ca(body):
    import national_china as cn
    text=body.decode('utf8','replace')
    for table in re.finditer(r'<table\b.*?</table>',text,re.I|re.S):
        pre=apac35.clean(text[max(0,table.start()-1400):table.start()])
        quarter=re.search(r'Balance of Payments,\s*Q([1-4])\s+(20\d\d)\s*\(Preliminary Data\)\s*$',pre,re.I)
        if not quarter:continue
        cells=cn.table_rows(table[0].encode())
        hdr=next(r for r in cells if len(r)>3 and 'USD 100 million' in r)
        col=hdr.index('USD 100 million')
        val=next(r[col] for r in cells if r[0].strip().lower()=='1. current account')
        return apac35.end(int(quarter[2]),3*int(quarter[1])),float(val.replace(',',''))/10
    raise ValueError('No single-quarter USD current account in SAFE preliminary release')

def safe_history(body,row):
    p=row['params']
    out=dict(apac35.parse(body,{'params':{'kind':'cn_bop','line':p['line'],'sign':1}}))
    listing=p['press_index'];current=listing
    for _ in range(3):
        al=anchors(fetch(current))
        latest=next((urljoin(current,a) for a,t in al if 'preliminary' in t.lower() and 'balance of payments' in t.lower()),None)
        if latest:
            d,v=first_safe_ca(fetch(latest))
            if d>max(out):out[d]=v
            return sorted(out.items())
        next_url=next((a for a,t in al if t.lower()=='next'),None)
        if not next_url:break
        current=urljoin(listing,next_url)
    raise ValueError('No preliminary SAFE release in three official bulletin pages')

def rbi_reserves(body,row):
    p=row['params'];root=row['url']
    fiscal=[]
    for url,label in anchors(body):
        m=re.search(r'International Reserves and Foreign Currency Liquidity Data Template\s*\((20\d{2})\s*[-–]\s*20\d{2}\)',label,re.I)
        if m and 'SDDSID=' in url.upper():fiscal.append((int(m[1]),urljoin(root,url)))
    if not fiscal:raise ValueError('No RBI reserve-template financial years')
    latest=sorted(set(fiscal),reverse=True)[:3]
    indexed={}
    from datetime import datetime
    for year_url,data in get_many([u for _,u in latest]):
        for u,lab in anchors(data):
            if 'sddsviewhtmldetails.aspx?' not in u.lower():continue
            for pattern in ('%b %d, %Y','%B %d, %Y','%d %b, %Y'):
                try:dt=datetime.strptime(lab.strip(),pattern).date();break
                except ValueError:dt=None
            if dt:indexed[urljoin(year_url,u)]=dt
    ranked=sorted(indexed,key=indexed.get,reverse=True)[:p['periods']]
    if len(ranked)<6:raise ValueError('Fewer than six RBI monthly IRFCL links')
    out={}
    def month_table(url):
        try:return url,fetch(url)
        except Exception:
            if not url.startswith('https://www.rbi.org.in/'):raise
            return url,fetch(url.replace('://www.rbi.org.in/', '://rbi.org.in/', 1))
    with ThreadPoolExecutor(max_workers=3) as pool:tables=list(pool.map(month_table,ranked))
    for url,table in tables:
        cells=national_china.table_rows(table)
        metadata=next((r[0] for r in cells if len(r)==1 and 'official reserve assets and other foreign currency assets' in r[0].lower() and re.search(r'20\d{2}',r[0])),None)
        if not metadata:raise ValueError('RBI period missing at '+url)
        dm=re.search(r'('+'|'.join(calendar.month_name[1:])+r')\s*(20\d{2})',metadata,re.I)
        if not dm:raise ValueError('RBI period changed at '+url)
        d=apac35.end(int(dm[2]),list(calendar.month_name).index(dm[1].title()))
        cell=next(r[1] for r in cells if len(r)>1 and ('foreign currency reserves (in convertible foreign currencies)' in r[0].lower()))
        val=float(cell.replace(',','').strip())/1000
        if d in out and out[d]!=val:raise ValueError('RBI values conflict at '+d)
        out[d]=val
    return sorted(out.items())

def india_trade(body,row):
    p=row['params'];press=apac35._india_trade_tables(body,p['measure']);recent=max(press);year=int(recent[:4])
    urls={p['chart_url']+'?'+urlencode({'year':yr,'type':'Export','currency':'USD','option':'petroleum'}):yr for yr in range(p['history_year'],year+1)}
    out={}
    for url,b in get_many(urls):
        data=json.loads(b)
        if len(data)!=3 or len({len(x) for x in data})!=1:raise ValueError('Indian national monthly chart schema changed')
        for label,exp,imp in zip(*data):
            mo=list(calendar.month_name).index(label['label'])
            d=apac35.end(urls[url],mo)
            out[d]=(float(exp['value'])-(float(imp['value']) if p['measure']=='trade_balance' else 0))/1000
    if not out:raise ValueError('Empty national detailed trade archive')
    for d,v in press.items():
        if d==recent or d not in out:out[d]=v
    return sorted(out.items())

def korea_core(body,row):
    """Collect dated bulletins and parse the sign attached to the m/m phrase in Korean."""
    from urllib.parse import parse_qs,urlsplit
    base=row['url'];limit=row['params']['periods'];sources={}
    pages=[body]
    for page in range(1,6):
        if page>1:pages.append(fetch(base+'&nPage='+str(page)))
        for href,title in anchors(pages[-1]):
            name=re.search(r'(20\d\d)년\s*(\d{1,2})월(?:\s*(?:및|및\s*연간)\s*(?:연간)?|.*?)\s*소비자물가동향\s*$',title)
            if not name or (not href.startswith('javascript:') and 'act=view' not in href):continue
            mid=re.search(r'list_no=(\d+)',href)
            if not mid:continue
            query=parse_qs(urlsplit(base).query)
            link=base.split('?')[0]+'?'+urlencode({'act':'view','bid':query['bid'][0],'list_no':mid[1],'mid':query['mid'][0]})
            raw=re.search(r"""['\"]([^'\"]*?board\.es\?[^'\"]*?list_no=\d+[^'\"]*)['\"]""",href)
            source=urljoin(base,raw[1] if raw else href)
            sources[apac35.end(int(name[1]),int(name[2]))]=[source,link]
        if len(sources)>=limit:break
    dates=sorted(sources,reverse=True)[:limit]
    if len(dates)<limit:raise ValueError('Incomplete Ministry of Data and Statistics CPI bulletin listing')
    out=[]
    def read(pair):
        d,urls=pair
        for url in dict.fromkeys(urls):
            try:text=apac35.clean(fetch(url).decode('utf-8','replace'))
            except Exception:continue
            if '식료품' in text:break
        else:raise ValueError('CPI summary unavailable '+d)
        m=re.search(r'식료품\s*및\s*에너지\s*제외\s*지수는\s*전월대비\s*([^,□]{1,34}),?\s*전년동월대비\s*([^□]{1,35})',text)
        if not m:raise ValueError('Missing core CPI monthly comparison for '+d)
        first,next_clause=m.groups()
        if '변동 없' in first or '보합' in first:val=0.
        else:
            rate=re.search(r'([0-9.]+)\s*%',first)
            direction=re.search('상승|하락',first) or re.search('상승|하락',next_clause)
            if not rate or not direction:raise ValueError('Unrecognized Korean CPI direction '+d)
            val=float(rate[1])*(-1 if direction[0]=='하락' else 1)
        return d,val
    with ThreadPoolExecutor(max_workers=3) as pool:out=list(pool.map(read,[(d,sources[d]) for d in dates]))
    return sorted(out)

class PublicForm(HTMLParser):
    def __init__(self,source):
        super().__init__()
        self.fields={};self.action=''
        self.feed(source.decode('utf-8','replace'))
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form' and a.get('action'):self.action=a['action']
        if tag=='input' and a.get('type') in ('hidden','submit') and a.get('name'):
            self.fields[a['name']]=a.get('value','')

def post_form(url,fields):
    import pub35_aux
    return pub35_aux.request('POST',url,headers={'Content-Type':'application/x-www-form-urlencoded'},data=urlencode(fields))

def india_quarter(label):
    m=re.match(r'^\s*([A-Za-z]{3})[a-z.]*\s*[-–/]\s*([A-Za-z]{3})[a-z.]*\s*[,\s]*(\d{4})',label,re.I)
    if m:
        mo=list(calendar.month_abbr).index(m[2].title())
        start=list(calendar.month_abbr).index(m[1].title())
        if mo in (3,6,9,12) and start==mo-2:return apac35.end(int(m[3]),mo)
    return None

def india_bop_cells(b,measure,presentation):
    out={};ds=[]
    for r in national_china.table_rows(b):
        times=[d for cell in r if (d:=india_quarter(cell))]
        if times or (len(r)<10 and sum(bool(re.search(r'(?:April|Apr|Jan|July|Jul|Oct)[a-z.]*[-–]',c,re.I)) for c in r)>=2):
            ds=times
            continue
        if not ds or len(r)<1+3*len(ds):continue
        fields=r[-3*len(ds):];label=' '.join(r[:-3*len(ds)]).lower()
        if measure=='current_account':
            ok='total current account' in label if presentation=='handbook' else re.search(r'(?:^|\s)a[.]\s*current account\s*$',label)
        else:
            ok=('portfolio investment' in label and (presentation=='handbook' or label.strip().startswith('2. portfolio'))) 
        if not ok:continue
        for j,d in enumerate(ds):
            t=fields[3*j+2].replace(',','').replace('−','-').strip()
            if not re.fullmatch(r'[-+]?\d+(?:\.\d+)?',t):continue
            out[d]=float(t)*(-1 if measure=='portfolio_bop' else 1)/(1000 if presentation=='handbook' else 1)
    return out

def rbi_bop(body,row):
    p=row['params'];measure=p['measure'];catalog=p['handbook'];book=fetch(catalog)
    form=PublicForm(book)
    years=sorted(set(map(int,re.findall(r"""GetYear\(["'](\d{4})["']\)""",book.decode('utf8','replace')))),reverse=True)
    if not years:raise ValueError('RBI year menu missing')
    # Each modern overall-BOP handbook contains four fiscal years. The 2006 issue
    # contains the earlier continuous national current account history since April 1990.
    selected={years[0],*(y for y in years if y>=2006 and (y-2006)%4==0)}
    def links_for(year):
        cat=book if year==years[0] else post_form(urljoin(catalog,form.action),{**form.fields,'hdnYear':year})
        for link,title in anchors(cat):
            t=title.lower()
            if 'overall balance of payments' in t and 'quarterly' in t and 'dollar' in t:
                return year,urljoin(catalog,link)
        raise ValueError('RBI quarterly USD handbook missing for '+str(year))
    with ThreadPoolExecutor(max_workers=3) as ex:editions=sorted(ex.map(links_for,selected))
    out={};latest_book_date=None
    def issue_date(table):
        from datetime import datetime
        for r in national_china.table_rows(table):
            if len(r)==1 and (m:=re.fullmatch(r'Date\s*:\s*([A-Za-z]{3} \d{1,2}, \d{4})',r[0].strip(),re.I)):
                return datetime.strptime(m[1],'%b %d, %Y').date()
        raise ValueError('RBI issue date absent')
    for (_,url),(_,table) in zip(editions,get_many([q for _,q in editions])):
        out.update(india_bop_cells(table,measure,'handbook'))
        latest_book_date=issue_date(table)
    if not out:raise ValueError('RBI historical time series is empty')
    listing=p['press_index'];ix=fetch(listing);frm=PublicForm(ix)
    release_urls={};month_urls={}
    for y in (years[0]-1,years[0]):
        ls=post_form(urljoin(listing,frm.action),{**frm.fields,'hdnYear':y,'hdnMonth':0})
        for link,title in anchors(ls):
            if 'balance of payments' not in title.lower():continue
            monthly=re.search(r'for the month of ([A-Za-z]+) (20\d{2})',title,re.I)
            if monthly:
                mo=list(calendar.month_name).index(monthly[1].title())
                month_urls[apac35.end(int(monthly[2]),mo)]=urljoin(listing,link)
            if 'quarter' not in title.lower():continue
            m=re.search(r'[?&]prid=(\d+)',link,re.I)
            if m:release_urls[int(m[1])]=urljoin(listing,link)
    first=next((urljoin(row['url'],l) for l,t in anchors(body) if re.fullmatch(r'Balance of Payments\s*\(2\)',t,re.I)),None)
    if not first:raise ValueError('RBI national release link missing')
    purls=[x[1] for x in sorted(release_urls.items())]+[first]
    for _,table in get_many(purls):
        vals=india_bop_cells(table,measure,'press')
        for d,v in vals.items():
            if d not in out or (issue_date(table)>latest_book_date and abs(v-out[d])>.0500001):out[d]=v
    if measure=='current_account':
        for r in national_china.table_rows(body):
            if len(r)>=5 and r[0].strip().lower().endswith('current account balance') and 'million' in r[1].lower():
                m=re.fullmatch(r'[A-Za-z]{3}/(\d{2})-([A-Za-z]{3})/(\d{2})',r[2])
                if not m:raise ValueError('Unexpected RBI NSDP quarter')
                year=2000+int(m[3]);month=list(calendar.month_abbr).index(m[2].title())
                for yy,v in [(year,r[3]),(year-1,r[4])]:out[apac35.end(yy,month)]=float(v.replace(',',''))/1000
                break
    if p.get('early_complete_quarters'):extend_india_monthly(out,month_urls,measure)
    return sorted(out.items())

def nbs_yoy(table,benchmark=False):
    out={}
    for t in re.finditer(r'<table\b.*?</table>',table.decode('utf-8','replace'),re.I|re.S):
        rs=national_china.table_rows(t[0].encode())
        if not rs:continue
        if benchmark:
            if not any('比上年同期增长' in x for x in rs[0]):continue
            skip=6
        else:
            if not any('同比增长速度' in x for x in rs[-1]):continue
            skip=1
        for r in rs:
            if len(r)<skip+4 or not re.fullmatch(r'(?:19|20)\d{2}',r[0]):continue
            for j,val in enumerate(r[skip:skip+4],1):
                if re.fullmatch(r'[-+]?\d+(?:\.\d+)?',val):out[apac35.end(int(r[0]),3*j)]=float(val)
    if not out:raise ValueError('NBS quarterly real year-on-year grid missing')
    return out

def china_gdp_yoy(body,row):
    p=row['params'];latest=nbs_yoy(body);out={}
    fixed=p['historical_sources']
    for ix,(_,b) in enumerate(get_many(fixed)):
        out.update(nbs_yoy(b,ix==0))
    # Five-year retrospective windows. Once the present rolling table ages beyond
    # the stored benchmark, discover the intervening five-year year-end releases.
    from urllib.parse import parse_qs
    current_min=min(latest);last=max(out)
    while apac35.offset(last,3)<current_min:
        boundary=int(last[:4])+5
        q={k:v[0] for k,v in parse_qs(row['payload']).items()}
        q['qt']=str(boundary)+'年四季度和全年国内生产总值初步核算结果'
        u=apac35.discover(post_form(row['url'],q),{**row,'params':{'kind':'cn_gdp'}})
        vals=nbs_yoy(fetch(u))
        if int(max(vals)[:4])!=boundary or min(vals)>apac35.offset(last,3):raise ValueError('Unexpected NBS archive coverage')
        out.update(vals);last=max(out)
    out.update(latest)
    ds=sorted(out)
    if any(apac35.offset(a,3)!=b for a,b in zip(ds,ds[1:])):raise ValueError('Gap in NBS real GDP y/y archive')
    return sorted(out.items())

def india_monthly_flow(table,measure):
    rs=national_china.table_rows(table)
    hdr=next((r for r in rs if len(r)>=3 and r[0]=='Item' and re.fullmatch(r'[A-Za-z]+\s+(?:19|20)\d{2}\s*(?:P|PR|R)?',r[2].strip(),re.I)),None)
    if not hdr:raise ValueError('RBI monthly issue has no individual latest month column')
    mm=re.fullmatch(r'([A-Za-z]+)\s+(\d{4})\s*(?:P|PR|R)?',hdr[2].strip(),re.I)
    mo=list(calendar.month_name).index(mm[1].title());d=apac35.end(int(mm[2]),mo)
    token='current account (net)' if measure=='current_account' else 'foreign portfolio investment (net)'
    rr=next(r for r in rs if len(r)==len(hdr) and token in r[0].lower());sign=1 if measure=='current_account' else -1
    return d,float(rr[2].replace(',',''))*sign

def extend_india_monthly(out,monthly_urls,measure):
    latest=max(out)
    periods={d:u for d,u in monthly_urls.items() if d>latest}
    for quarter in sorted(d for d in periods if int(d[5:7])%3==0):
        dates=[apac35.offset(quarter,-i) for i in (2,1,0)]
        if not all(d in periods for d in dates):raise ValueError('RBI quarterly sum has one or more unpublished constituent months')
        actual=[india_monthly_flow(b,measure) for _,b in get_many([periods[d] for d in dates])]
        if [t[0] for t in actual]!=dates:raise ValueError('RBI monthly title/table date mismatch')
        out[quarter]=round(sum(v for d,v in actual),4)
    return out
