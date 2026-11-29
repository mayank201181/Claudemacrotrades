"""Parse Korea Customs Service final monthly customs trade release listings and tables."""
import calendar
import concurrent.futures
import datetime
import html
from html.parser import HTMLParser
import re
from urllib.parse import urlencode
from pub35_aux import request


class Announcements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.finals = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag != 'a' or not a.get('data-url'):
            return
        title = a.get('title', '')
        month = re.search(r'(20\d{2})년\s*(\d{1,2})월\s*월간\s*수출입\s*현황',title)
        if not month or '확정치' not in title:
            return
        if not (a.get('data-id','').isdigit() and re.fullmatch(r'[a-fA-F0-9]+',a['data-url'])):
            return
        q = dict(bbsId=a['data-bbs'],mi=a['data-mi'],nttSn=a['data-id'],nttSnUrl=a['data-url'])
        period = tuple(map(int,month.groups()))
        self.finals[period] = 'https://customs.go.kr/kcs/na/ntt/selectNttInfo.do?' + urlencode(q)


def releases(body):
    parser=Announcements()
    parser.feed(body.decode('utf-8'))
    if len(parser.finals) < 12:
        raise ValueError('Insufficient KCS confirmed monthly editions in publisher listing')
    return sorted(parser.finals.items(),reverse=True)[:14]


def _rows(body):
    for row in re.findall(r'<tr\b[^>]*>((?:(?!<tr\b).)*?)</tr\s*>',body.decode('utf-8'),flags=re.I|re.S):
        cells = []
        for attr,text in re.findall(r'<t[hd]\b([^>]*)>(.*?)</t[hd]\s*>',row,flags=re.I|re.S):
            span=re.search(r'colspan\s*=\s*["\']?(\d+)',attr,re.I)
            label=''.join(html.unescape(re.sub(r'<[^>]*>', '',text)).split())
            cells.append((label,int(span[1]) if span else 1))
        if cells:
            yield cells


def _million(label):
    num=re.match(r'^(?:\()?([△▲−-]?[\d,]+)',label.replace('+',''))
    if not num:
        raise ValueError('Unrecognised KCS USD-million cell: '+label)
    return float(num[1].replace('△','-').replace('▲','-').replace('−','-').replace(',','')) / 1000


def trade(body, reference):
    rows=list(_rows(body))
    for n,header in enumerate(rows[:-4]):
        if not header or header[0][0] != '구분':
            continue
        year_columns=[]
        for label,span in header[1:]:
            year=re.fullmatch(r'((?:20)?\d{2})년',label)
            if year:
                year_columns.extend([int(year[1]) % 100 + 2000]*span)
        months=[label for label,span in rows[n+1]]
        if len(year_columns)!=len(months) or not year_columns:
            continue
        columns={}
        for i,(year,label) in enumerate(zip(year_columns,months),1):
            mon=re.fullmatch(r'(\d{1,2})월(?:[pP])?',label)
            if mon:
                month=int(mon[1])
                columns[i]=datetime.date(year,month,calendar.monthrange(year,month)[1]).isoformat()
        out={}
        for row in rows[n+2:n+7]:
            if len(row)!=len(months)+1:
                continue
            title=row[0][0]; indicator='exports' if title.startswith('수출') else 'imports' if title.startswith('수입') else 'trade_balance' if title=='무역수지' else None
            if indicator:
                out[indicator]={date:_million(row[i][0]) for i,date in columns.items()}
        if len(out)!=3:
            continue
        date=datetime.date(*reference,calendar.monthrange(*reference)[1]).isoformat()
        if date not in out['exports']:
            continue
        for date,exports in out['exports'].items():
            if abs(exports-out['imports'][date]-out['trade_balance'][date]) > 0.0021:
                raise ValueError('KCS reported balance does not reconcile to exports less imports '+date)
        return out
    raise ValueError('Could not identify the labelled KCS merchandise trade table for '+str(reference))


def parse(body,row):
    selected = releases(body)
    indicator=row['params']['indicator']
    def one(release):
        period,url=release
        return trade(request('GET',url),period)[indicator]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        editions=list(pool.map(one,selected))
    merged = {}
    # Use the last published number for each date, including updated prior-month values.
    for edition in reversed(editions):
        merged.update(edition)
    series=sorted(merged.items())[-24:]
    if len(series) < 24:
        raise ValueError('KCS archive no longer contains a 24-month tail')
    for (first,_),(second,_) in zip(series,series[1:]):
        a=datetime.date.fromisoformat(first);b=datetime.date.fromisoformat(second)
        if (b.year-a.year)*12+b.month-a.month!=1:
            raise ValueError('KCS confirmed monthly archive contains a gap')
    return series
