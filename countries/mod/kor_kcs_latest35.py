"""First-day and confirmed Korea Customs merchandise trade, using the actual statistical exhibits."""
import calendar
import datetime
from html.parser import HTMLParser
import re
from urllib.parse import urlencode
from kor_kcs35 import _million, _rows, releases, trade
from pub35_aux import request


class FullMonths(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links={}

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag!='a' or not a.get('data-url'):
            return
        match=re.fullmatch(r"\s*['’]?(\d{2}|20\d{2})년\s*(\d{1,2})월(?:\s*및\s*연간)?\s*수출입\s*현황\s*[\[(]잠정치[\])]\s*",a.get('title',''))
        if not match:
            return
        if not (a.get('data-id','').isdigit() and re.fullmatch(r'[a-fA-F0-9]+',a['data-url'])):
            return
        q=dict(bbsId=a['data-bbs'],mi=a['data-mi'],nttSn=a['data-id'],nttSnUrl=a['data-url'])
        self.links[(2000+int(match[1])%100,int(match[2]))]='https://customs.go.kr/kcs/na/ntt/selectNttInfo.do?'+urlencode(q)


def annual_panel(body,reference):
    rows=list(_rows(body))
    months=[str(m)+'월' for m in range(1,13)]
    result={'exports':{},'imports':{},'trade_balance':{}}
    for n,header in enumerate(rows):
        names=[v for v,span in header]
        if names[:13]!=['구분']+months:
            continue
        active=None
        for line in rows[n+1:n+13]:
            v=[x for x,span in line]
            if not v or '금액' not in v:
                continue
            if v[0] in ('수출','수입','무역수지'):
                active={'수출':'exports','수입':'imports','무역수지':'trade_balance'}[v.pop(0)]
            if not active or len(v)<14 or not re.fullmatch(r'20\d{2}',v[0]) or v[1]!='금액':
                continue
            for month,amount in enumerate(v[2:14],1):
                if not amount or amount in ('-','…'):
                    continue
                y=int(v[0]);date=datetime.date(y,month,calendar.monthrange(y,month)[1]).isoformat()
                result[active][date]=_million(amount)
        break
    date=datetime.date(*reference,calendar.monthrange(*reference)[1]).isoformat()
    if not all(date in series for series in result.values()):
        raise ValueError('Missing KCS full-month preliminary exhibit for '+str(reference))
    if set(result['exports'])!=set(result['imports']) or set(result['exports'])!=set(result['trade_balance']):
        raise ValueError('KCS annual panel has inconsistent dimensions')
    for d,ex in result['exports'].items():
        if abs(ex-result['imports'][d]-result['trade_balance'][d]) > .0021:
            raise ValueError('KCS monthly gross flows do not reconcile '+d)
    return result


def collect(body,params,get):
    flash=FullMonths();flash.feed(body.decode('utf-8'))
    latest=max(flash.links)
    # The regular November bulletin carries a full previous calendar year. December
    # editions can report annual totals in place of the usual two-year panel.
    prior=max(k for k in flash.links if k[0]<latest[0] and k[1]<12)
    indicator=params['indicator']
    points=annual_panel(get(flash.links[prior]),prior)[indicator]
    body_new=get(flash.links[latest])
    if latest[1]==12:
        november=(latest[0],11)
        points.update(annual_panel(get(flash.links[november]),november)[indicator])
        points.update(trade(body_new,latest)[indicator])
    else:
        points.update(annual_panel(body_new,latest)[indicator])
    final_period,final_url=releases(get(params['confirmed_index']))[0]
    if final_period>latest:
        raise ValueError('KCS preliminary index lags confirmed directory')
    if final_period==latest:
        points.update(trade(get(final_url),final_period)[indicator])
    series=sorted(points.items())[-24:]
    if len(series)<24:
        raise ValueError('KCS monthly panel too short')
    for (d1,_),(d2,_) in zip(series,series[1:]):
        a=datetime.date.fromisoformat(d1);b=datetime.date.fromisoformat(d2)
        if (b.year-a.year)*12+b.month-a.month!=1:
            raise ValueError('KCS monthly archive has a gap')
    return series


def parse(body,row):
    return collect(body,row['params'],national_file)


def national_file(url):
    """The customs service publishes each bulletin at both of its documented hostnames."""
    try:
        return request('GET',url)
    except (OSError, RuntimeError) as exc:
        from urllib.parse import urlsplit, urlunsplit
        parts = urlsplit(url)
        if parts.hostname not in ('customs.go.kr','www.customs.go.kr'):
            raise
        other = 'www.customs.go.kr' if parts.hostname=='customs.go.kr' else 'customs.go.kr'
        return request('GET',urlunsplit((parts.scheme,other,parts.path,parts.query,parts.fragment)))
