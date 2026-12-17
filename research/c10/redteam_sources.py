"""Quarterly MoF publication dates and monthly zero-disclosure intervals.

Only releases published by CUT. Archives rotate. redteam_disclosures.csv
is a pinned snapshot for network-free analysis. Reuters metadata copied by
the Exa search connector dates two quarters no longer on the English site.
The original rolling archive cannot be reconstructed once a quarter expires.
"""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
import html
import json
import unicodedata
import re
from datetime import datetime
from hashlib import sha256
import pandas as pd

from fetch import ROOT, CUT, MOF, LAST, fetch
from redteam_clock import hourly_url

Q_INDEX = MOF + 'quarter/index.html'
M_INDEX = MOF + 'monthly/index.html'
HIST = 'https://doi.org/10.6000/1929-7092.2014.03.07'
FAQ = 'https://www.mof.go.jp/faq/statistics/12sc.htm'


def clean(body):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<.*?>', ' ', body, flags=re.S))).strip()


def links(section):
    url = MOF + section + '/index.html'
    body = fetch('redteam_' + section + '.html', url).decode('utf-8-sig', errors='replace')
    pat = r"""<a\s[^>]*?href=['"]([^"']+)['"][^>]*>(.*?)</a>"""
    return [(urljoin(url, href), clean(label)) for href,label in re.findall(pat, body, flags=re.S | re.I)]


def parse_date(s):
    return datetime.strptime(re.sub(r'\s*,\s*', ', ', clean(s)), '%B %d, %Y').date()


def read_release(pair):
    url, label = pair
    q = re.search(r'/(\d{4})_(\d)Qe\.html$', url)
    m = re.search(r'/(\d{8})e?\.html$', url)
    if q:
        period = pd.Period('Q'.join(q.groups()), freq='Q')
        start, end = period.start_time.date(), period.end_time.date()
        if start.year < 2022 or end > CUT.date():
            return
    elif m:
        if datetime.strptime(m.group(1), '%Y%m%d').date() > CUT.date():
            return
        start,end = map(parse_date,re.split(r'\s+[-–]\s+',label))
    else:
        return
    tag = 'redteam_' + url.rsplit('/',1)[-1]
    raw = fetch(tag, url, retries=1)
    if raw is None:
        if q and start.year==2022:
            return
        raise OSError(url)
    body = raw.decode('utf-8-sig', errors='replace')
    ds = re.findall(r'class="writeDate"[^>]*>(.*?)</p>', body, flags=re.S|re.I)
    if not ds:
        raise ValueError(f'No press date {url} {clean(body)[1000:1300]}')
    release = parse_date(ds[0])
    assert release > end, (end, release)
    if release > CUT.date():
        return
    if m:
        amounts = re.findall(r'¥\s*([\d,.]+)',clean(body))
        assert len(amounts)==1, (url, amounts)
        is_zero = int(float(amounts[0].replace(',',''))==0)
    else:
        is_zero = 0
    return dict(period_end=end, date=release, source=url, zero_month=is_zero, period_start=start,
                basis='monthly' if m else 'quarterly', sha256=sha256(raw).hexdigest())


def supplement(quarter_dates):
    press = json.loads((ROOT/'redteam_release_evidence.json').read_text())
    releases = {p['period']:dict(row.split(': ',1) for row in p['article'].splitlines()) for p in press}
    for p in pd.period_range('1991Q2', max(quarter_dates), freq='Q'):
        start,end = p.start_time.date(),p.end_time.date()
        if end in quarter_dates:
            continue
        if str(p) in releases:
            news = releases[str(p)]
            date = pd.Timestamp(news['Published']).tz_convert('Asia/Tokyo').date()
            url = news['URL']
            basis = 'quarterly_via_Reuters'
        elif p < pd.Period('2000Q2'):
            date = pd.Period('2001-07').end_time.date()
            url = HIST
            basis = 'retroactive_month_end_proxy'
        else:
            assert p.year < 2022 or str(p)=='2022Q2', p
            date = (p.end_time + pd.offsets.MonthEnd(2)).date()
            url = FAQ
            basis = 'quarter_plus_two_month_ends_proxy'
        assert end < date <= CUT.date()
        yield dict(period_end=end, date=date, source=url, zero_month=0,
                   period_start=start,basis=basis,sha256='')


def acknowledgements():
    """Exact official excerpts captured by web fetch. No date inferred from a chart."""
    path = ROOT/'redteam_announcements.txt'
    jp, en = unicodedata.normalize('NFKC',path.read_text()).strip().split('\n\n')
    assert '本日為替介入を実施いたしました' in jp
    yr, month, day, hour, minute = map(int,re.search(
        r'令和(\d+)年(\d+)月(\d+)日.*?(\d+)時(\d+)分',jp).groups())
    conference = pd.Timestamp(2018+yr,month,day,hour,minute,tz='Asia/Tokyo')
    release = conference.tz_convert('America/New_York')
    assert release.hour < 17 and release.date()==conference.date()
    published = pd.Timestamp(re.search(r'Published: (.+)',en).group(1)).date()
    day, month_name = re.search(r'On Friday (\d+)st, (\w+) \(U.S. Eastern Time\)',en).groups()
    event = datetime.strptime(f'{day} {month_name} {published.year}', '%d %B %Y').date()
    assert event.weekday()==4 and event<=published
    return [
        (conference.date(),release.date(),jp.splitlines()[0],'Joint conference, explicit same-day confirmation'),
        (event,published,en.splitlines()[0],'MoF statement identifies one Eastern Time action, not all surrounding dates'),
    ]


def main():
    pairs = links('quarter') + links('monthly')
    with ThreadPoolExecutor(max_workers=3) as pool:
        data = [r for r in pool.map(read_release,pairs) if r]
    qdates={r['period_end'] for r in data if r['basis']=='quarterly'}
    data.extend(supplement(qdates))
    df = pd.DataFrame(data).sort_values('period_end')
    df = df.loc[(df.basis!='monthly') | (df.zero_month==1)]
    q = df.loc[df.zero_month==0]
    assert not q.period_end.duplicated().any()
    assert (q.period_start.astype('datetime64[ns]').diff().iloc[1:].dt.days.between(90,92)).all()
    df.to_csv(ROOT/'redteam_disclosures.csv',index=False)
    sources = [dict(source='MoF '+s+' releases',url=u,start='',end='',rows='',notes='Rolling archive index')
               for s,u in [('quarterly',Q_INDEX), ('monthly',M_INDEX)]]
    for url, group in df.groupby('source'):
        basis=group.basis.iloc[0]
        note = (('Proxy only. Takagi (2014) intro n.1 dates the retrospective release to July 2001' if url==HIST else
                 'Proxy only. FAQ establishes cadence. Quarter plus two month ends is assumed, not an exact publication date')
                if 'proxy' in basis else f'{basis}, {group.date.iloc[0]}')
        sources.append(dict(source='FX intervention disclosure',url=url,start=group.period_start.min(),
                            end=group.period_end.max(),rows=len(group),notes=note))
    for url,_ in pairs:
        if re.search(r'/2022_[2-4]Qe\.html$',url) and url not in set(df.source):
            sources.append(dict(source='MoF retired quarterly page',url=url,start='',end='',rows=0,
                                notes='Linked from the quarterly index, returned 404. See disclosure basis for replacement'))
    sources.append(dict(source='Yahoo hour close check',url=hourly_url(),
                        start=(pd.Timestamp(CUT)-pd.Timedelta(days=30)).date(),end=LAST,
                        rows='',notes='Only completed NY 17 marks to test the Yahoo daily date label'))
    for date, released, url, comment in acknowledgements():
        sources.append(dict(source='Explicit official acknowledgment',url=url,start=date,end=date,
                            rows=1,notes=f'{released}. {comment}. Web fetch excerpts in redteam_announcements.txt'))
    pd.DataFrame(sources).to_csv(ROOT/'redteam_coverage.csv',index=False)
    print(df.basis.value_counts())
    print(df[['period_start','period_end','date','basis']].tail(8).to_string(index=False))


if __name__ == '__main__':
    main()
