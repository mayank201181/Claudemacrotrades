"""French M3 contribution. Discover the latest Stat Info, then read its numeric chart."""
import calendar
import html
import re
from datetime import date, datetime
from functools import lru_cache
from urllib.parse import urljoin

import requests
from a46_fr_mon_archive import M3_HISTORY

HOST = 'https://www.banque-france.fr'
PATH = '/en/statistics/money/money-and-financing-economy-'
SERIES = 'French contribution to euro area monetary aggregate M3'


def discover(body,row):
    links=re.findall(r'/en/statistics/money/money-and-financing-economy-\d{4}-\d{2}(?!\d)',body.decode())
    if not links:
        raise ValueError('No dated French money releases in Banque de France publication listing')
    return urljoin(HOST,max(links))


def chart(body):
    text=html.unescape(body.decode())
    match=re.search(r"name:\s*'"+re.escape(SERIES)+r"'.*?data:\s*\[([^\]]+)\]",text,re.S)
    if not match:
        raise ValueError('French M3 contribution series absent from release')
    labels=re.search(r"categories:\s*\[([^\]]+)\]",text[match.end():])
    dates=[datetime.strptime(v.strip("' \r\n"),'%b %Y').date() for v in labels[1].split(',')]
    vals=[v.strip() for v in match[1].split(',')]
    if len(dates)!=len(vals):raise ValueError('Unequal monthly labels and observations')
    return {d.replace(day=calendar.monthrange(d.year,d.month)[1]).isoformat():float(v) for d,v in zip(dates,vals) if v!='null'}


@lru_cache(maxsize=16)
def prior_release(month):
    # Long-term support if the as-built archive eventually drops outside the
    # publisher's rolling five-year release chart. Normally no extra HTTP calls.
    r=requests.get(HOST+PATH+month,headers={'User-Agent':'country-dashboard/2.0'},timeout=20)
    r.raise_for_status()
    return chart(r.content)


def parse(body,row):
    current=chart(body)
    history=dict(M3_HISTORY)
    first=min(current)
    high=max(history)
    if max(current)<high:raise ValueError('Dated French release predates verified archive endpoint')
    # If at least one entire calendar month lies between the archive and current
    # report, retrieve overlapping older national charts, newest vintage wins.
    frames=[]
    for _ in range(16):
        f=date.fromisoformat(first)
        h=date.fromisoformat(high)
        diff=(f.year-h.year)*12+f.month-h.month
        if diff<=1:break
        old=prior_release(first[:7]);before=min(old)
        if before>=first:raise ValueError('No advance in archived Banque de France coverage')
        frames.append(old);first=before
    else:raise ValueError('French M3 archive coverage exceeded')
    for frame in reversed(frames):history.update(frame)
    history.update(current)
    return sorted(history.items())
