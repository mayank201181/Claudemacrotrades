"""Reserve Bank of India publisher feeds for the India lines that went stale (16 Dec 2026).

A friend of the owner saw the Countries page show India's policy rate at 5.50 (BIS stopped at 19 Oct; the MPC raised
the repo rate to 6.00 on 4 Dec), an "overnight" line that was OECD's monthly 3-month interbank average, and an INR
fix that was the ECB cross, not the RBI/FBIL reference rate. Every line here is read from web.rbi.org.in, the RBI's
"Classic Website": on 1 Jan 2027 www.rbi.org.in became a new site that refuses every old page address:

- kind `policy`: Policy Repo Rate from the "Current Rates" box of the RBI home page, dated today (IST). When the home
  page still links the latest MPC resolution, that resolution is read and its decision date is added with the same
  rate (the resolution's own rate must match the home page, else the read fails). Spliced onto the BIS history.
- kind `change`: the latest MPC resolution's decision date when it changed the repo rate (spliced onto BIS's
  last_rate_change). A hold raises, so the BIS line stands.
- kind `mmo`: daily "Money Market Operations" press releases: weighted average call money rate (WACR, the RBI's
  operating target), TREPS (triparty repo) and the whole overnight segment. History from `rbi_mmo_history.json`
  (built from the archive on 16 Dec 2026); each run adds every release after it, month by month from the press
  release archive. A release covers the previous business day: the official print is T-1 by construction.
- kind `refrate`: RBI/FBIL USD reference rate (13:30 IST) from the RBI reference rate archive, 2004 to today.
"""
import csv
import datetime as dt
import io
import html
import json
import re
from pathlib import Path
from urllib.parse import urljoin

import requests

UA = {'User-Agent': 'Mozilla/5.0 (country-dashboard)'}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
BASE = 'https://web.rbi.org.in/'
LIST = 'https://web.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx'
REFARCH = 'https://web.rbi.org.in/scripts/ReferenceRateArchive.aspx'
HIST = Path(__file__).with_name('rbi_mmo_history.json')
MONTHS = {m: i for i, m in enumerate('January February March April May June July August September October November December'.split(), 1)}
_cache = {}


def today():
    return dt.datetime.now(IST).date()


def flat(s):
    s = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', s, flags=re.S | re.I)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


def table(s):
    for row in re.findall(r'<tr\b.*?</tr>', s, re.S | re.I):
        yield [' '.join(html.unescape(re.sub('<[^>]+>', ' ', c)).split()) for c in re.findall(r'<t[dh]\b.*?</t[dh]>', row, re.S | re.I)]


def classic(url):
    """The classic site still prints links to its old host, which refuses them since 1 Jan 2027."""
    return re.sub(r'^https?://(?:www\.)?rbi\.org\.in/', BASE, url, flags=re.I)


def get(url, **kw):
    r = requests.get(url, headers=UA, timeout=60, **kw)
    r.raise_for_status()
    return r.text


def form_fields(s):
    return {k: html.unescape(v) for k, v in re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', s) if k.startswith('__')}


def home_rate(text, label):
    m = re.search(re.escape(label) + r'\s*:\s*([\d.]+)\s*%', text)
    if not m:
        raise ValueError(label + ' not found on the RBI home page')
    return float(m[1])


def resolution(body):
    """(decision date, rate, changed) from the latest MPC resolution linked on the home page, or None."""
    s = body.decode('utf-8', 'ignore') if isinstance(body, bytes) else body
    m = re.search(r'href=["\']?([^"\' >]*prid=\d+)["\']?[^>]*>\s*[^<]*Resolution of the Monetary Policy Committee[^<]*?'
                  r'([A-Z][a-z]+)\s+\d{1,2}\s+(?:to|-|and)\s+(?:([A-Z][a-z]+)\s+)?(\d{1,2}),\s*(\d{4})', s)
    if not m:
        return None
    month = MONTHS[m[3] or m[2]]
    day = dt.date(int(m[5]), month, int(m[4]))
    url = classic(urljoin(BASE, m[1]))
    text = flat(get(url))
    r = re.search(r'MPC (?:unanimously )?voted to (increase|reduce|cut|raise|keep)[^.]*?(?:by \d+ (?:bps|basis points) )?'
                  r'(?:to|at|unchanged at) ([\d.]+) per cent', text)
    if not r:
        raise ValueError('MPC decision sentence not found in ' + url)
    return day, float(r[2]), r[1] != 'keep'


def policy(body, p):
    text = flat(body.decode('utf-8', 'ignore'))
    rate = home_rate(text, p.get('label', 'Policy Repo Rate'))
    out = {today().isoformat(): rate}
    res = resolution(body)
    if res and res[0] <= today():
        if abs(res[1] - rate) > 1e-9:
            raise ValueError(f'home page repo {rate} differs from the latest MPC resolution {res[1]}')
        out[res[0].isoformat()] = rate
    return sorted(out.items())


def change(body):
    res = resolution(body)
    if not res:
        raise ValueError('no MPC resolution linked on the RBI home page')
    if not res[2]:
        raise ValueError('latest MPC held the rate; the BIS change date stands')
    return [(res[0].isoformat(), res[0].isoformat())]


def mmo_parse(s):
    """One Money Market Operations release -> (date, {'call','treps','overnight'})."""
    t = flat(s)
    m = re.search(r'Money Market Operations as on ([A-Z][a-z]+) (\d{1,2}), (\d{4})', t)
    if not m:
        raise ValueError('not a Money Market Operations release')
    day = dt.date(int(m[3]), MONTHS[m[1]], int(m[2])).isoformat()
    vals = {}
    for c in table(s):
        if len(c) < 3:
            continue
        label = c[0]
        try:
            v = float(c[2].replace(',', ''))
        except ValueError:
            continue
        if label.startswith('A. Overnight Segment'):
            vals.setdefault('overnight', v)
        elif re.match(r'I\. Call Money', label):
            vals.setdefault('call', v)
        elif re.match(r'II\. (Triparty Repo|Collateralised Borrowing|CBLO)', label):
            vals.setdefault('treps', v)
    return day, vals


def month_releases(session, year, month):
    """{date: prid} of the Money Market Operations releases listed for one archive month."""
    first = session.get(LIST, timeout=60).text
    f = form_fields(first)
    f.update(hdnYear=str(year), hdnMonth=str(month))
    s = session.post(LIST, data=f, timeout=60).text
    out = {}
    for prid, mon, d, y in re.findall(r'prid=(\d+)>\s*Money Market Operations as on ([A-Z][a-z]+) (\d{1,2}), (\d{4})', s):
        out.setdefault(dt.date(int(y), MONTHS[mon], int(d)).isoformat(), prid)
    return out


def mmo_history(listing):
    key = 'mmo'
    if key in _cache:
        return _cache[key]
    hist = json.loads(HIST.read_text()) if HIST.exists() else {}
    last = max(hist) if hist else '2015-12-31'
    s = listing.decode('utf-8', 'ignore')
    wanted = {}
    for prid, mon, d, y in re.findall(r'prid=(\d+)>\s*Money Market Operations as on ([A-Z][a-z]+) (\d{1,2}), (\d{4})', s):
        wanted.setdefault(dt.date(int(y), MONTHS[mon], int(d)).isoformat(), prid)
    # Months between the stored history and the listing's oldest release come from the archive.
    session = requests.Session(); session.headers.update(UA)
    oldest = min(wanted) if wanted else today().isoformat()
    y, m = int(last[:4]), int(last[5:7])
    while (y, m) <= (int(oldest[:4]), int(oldest[5:7])):
        for d, prid in month_releases(session, y, m).items():
            wanted.setdefault(d, prid)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    for d, prid in sorted(wanted.items()):
        if d <= last:
            continue
        day, vals = mmo_parse(session.get(LIST + '?prid=' + prid, timeout=60).text)
        if vals:
            hist[day] = vals
    _cache[key] = hist
    return hist


def refrate(p):
    key = 'ref' + p.get('currency', 'USD')
    if key in _cache:
        return _cache[key]
    s = requests.Session(); s.headers.update(UA)
    out = {}
    end = today()
    for a, b in ((dt.date(2004, 1, 1), dt.date(2015, 12, 31)), (dt.date(2016, 1, 1), end)):
        page = s.get(REFARCH, timeout=60).text
        f = form_fields(page)
        f.update(txtFromDate=a.strftime('%d/%m/%Y'), txtToDate=b.strftime('%d/%m/%Y'), btnSubmit='Submit')
        f['chk' + p.get('currency', 'USD')] = 'on'
        for c in table(s.post(REFARCH, data=f, timeout=90).text):
            if len(c) == 2 and re.fullmatch(r'\d{2}/\d{2}/\d{4}', c[0]):
                try:
                    out[dt.datetime.strptime(c[0], '%d/%m/%Y').date().isoformat()] = float(c[1].replace(',', ''))
                except ValueError:
                    pass
    if len(out) < 1000:
        raise ValueError('RBI reference rate archive returned too little history')
    # The archive has no rows from July 2018 (FBIL took the fix over) to early 2022. Those dates only are filled with
    # the ECB cross (INR per EUR / USD per EUR, within about 0.1% of the fix) so the 5- and 10-year reads stay whole.
    gap = [d for d in out if '2018-06-01' <= d <= '2022-12-31']
    first_after = min((d for d in out if d >= '2019-01-01'), default='2022-12-31')
    if p.get('gap_fill') == 'ecb' and first_after > '2019-01-01':
        url = ('https://data-api.ecb.europa.eu/service/data/EXR/D.USD+INR.EUR.SP00.A?startPeriod=2018-06-01'
               '&endPeriod=' + first_after + '&detail=dataonly&format=csvdata')
        rates = {}
        for line in csv.DictReader(io.StringIO(get(url))):
            if line.get('OBS_VALUE'):
                rates.setdefault(line['TIME_PERIOD'], {})[line['CURRENCY']] = float(line['OBS_VALUE'])
        last_rbi = max((d for d in gap if d < '2019-01-01'), default='2018-06-01')
        for d, r in rates.items():
            if last_rbi < d < first_after and 'USD' in r and 'INR' in r and d not in out:
                out[d] = round(r['INR'] / r['USD'], 4)
    _cache[key] = sorted(out.items())
    return _cache[key]


def parse(body, row):
    p = row['params']
    kind = p['kind']
    if kind == 'policy':
        return policy(body, p)
    if kind == 'change':
        return change(body)
    if kind == 'mmo':
        hist = mmo_history(body)
        return sorted((d, v[p['col']]) for d, v in hist.items() if v.get(p['col']) is not None)
    if kind == 'refrate':
        return refrate(p)
    raise ValueError('Unsupported RBI feed ' + kind)
