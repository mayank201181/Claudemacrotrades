"""Public decisions are evidence alongside the source observation, never a splice."""
import csv
from datetime import date, datetime, timedelta
from fractions import Fraction
import html
import math
from pathlib import Path
import re
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
SGT = ZoneInfo('Asia/Singapore')
FED, BOE, RBA = 'United States', 'United Kingdom', 'Australia'


def release_clock(day, clock, zone, now):
    """Use a publisher's day, not SGT midnight. An undated hour needs a completed local day."""
    local = now.astimezone(ZoneInfo(zone))
    if not clock:
        return {} if day < local.date().isoformat() else None
    stamp = datetime.fromisoformat(day + 'T' + clock).replace(tzinfo=local.tzinfo)
    if stamp <= now:
        name = stamp.tzname()
        zone_name = 'UTC'+name if name.startswith(('+', '-')) else name
        return dict(local=clock + ' ' + zone_name, sgt=stamp.astimezone(SGT).strftime('%Y-%m-%d %H:%M'))


def instant(snap):
    if not snap.get('fetch_utc'):
        return None
    now = datetime.fromisoformat(snap['fetch_utc'])
    if now.tzinfo:
        end = datetime.fromisoformat(snap['as_of'] + 'T23:59:59').replace(tzinfo=SGT)
        return min(now, end)


def archive(snap):
    with (ROOT / 'policy_decisions.csv').open() as f:
        results = {}
        for row in csv.DictReader(f):
            for k in ('rate', 'prior', 'bp'):
                row[k] = float(row[k]) if row[k] else None
            c = row.pop('country')
            latest = snap.get('decisions', {}).get(c, {})
            if latest.get('date', '') > row['date'] and latest.get('instrument') == row['instrument']:
                row = latest.copy()
            results[c] = row
        return results


def text(body):
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', body)).split())


def fed_rate(statement):
    lo, hi = re.search(r'target range for the federal funds rate (?:at|by .{1,30}? to) ([\d/-]+) to ([\d/-]+) percent',
                       statement, re.I).groups()
    def as_rate(quoted):
        return sum(Fraction(x) for x in quoted.split('-'))
    if as_rate(hi) <= as_rate(lo):
        raise ValueError('Invalid target corridor')
    return float((as_rate(lo) + as_rate(hi)) / 2), lo + ' to ' + hi


def verify_move(bank, statement, rate, previous):
    """Midpoints and level histories alone can miss an intervening decision."""
    if bank == FED:
        vote = re.search(r'Committee decided to (raise|lower|maintain) the target range for the '
                         r'federal funds rate (?:at |by ([\d./-]+) percentage points? to )', statement, re.I)
    else:
        vote = re.search(r'(?:Committee \(MPC\)|the MPC) voted (?:unanimously |by a majority of [\d –-]+)?'
                         r'to (increase|raise|reduce|cut|maintain) Bank Rate '
                         r'(?:at |by ([\d.]+) percentage points?,? to )([\d.]+)%', statement, re.I)
    if not vote or (bank == BOE and float(vote[3]) != rate):
        raise ValueError('Unverified majority decision')
    action = vote[1].lower()
    if (action == 'maintain') != (vote[2] is None):
        raise ValueError('Decision size missing or contradictory')
    magnitude = float(sum(Fraction(x) for x in (vote[2] or '0').split('-')))
    change = magnitude if action in ('raise','increase') else -magnitude
    if abs(rate-previous-change) > 1e-6:
        raise ValueError('Announced move inconsistent with prior decision')


def current(c, day, last, read):
    """Strict release templates for the three direct publishers with reachable archives."""
    when = date.fromisoformat(day)
    if day <= last['date']:
        raise ValueError('Decision dates out of order')
    evidence = last['evidence']
    if c == FED:
        url = 'https://www.federalreserve.gov/newsevents/pressreleases/monetary' + when.strftime('%Y%m%d') + 'a.htm'
        evidence = url[:-4] + '1.htm'
        stmt = text(read(url))
        if when.strftime('%B %-d, %Y') not in stmt or 'For release at 2:00 p.m.' not in stmt:
            raise ValueError('Unverified Fed date or statement time')
        rate, span = fed_rate(stmt)
        verify_move(c, stmt, rate, last['rate'])
        match = re.search(r'Effective ([A-Z][a-z]+ \d+, \d{4}), the Federal Open Market Committee directs '
                          r'the Desk to:.{1,190}?target range of ([\d/-]+ to [\d/-]+) percent', text(read(evidence)))
        if not match or span != match[2]:
            raise ValueError('Implementation range mismatch')
        effective = datetime.strptime(match[1], '%B %d, %Y').date()
    elif c == BOE:
        url = 'https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/' + when.strftime('%Y/%B-%Y').lower()
        stmt = text(read(url))
        if not any(when.strftime(fmt) in stmt for fmt in ('Published on %d %B %Y', 'Published on %-d %B %Y')):
            raise ValueError('Unverified publication')
        title = re.search(r'Bank rate (maintained at|(?:increased|reduced|cut) to) ([\d.]+)%', stmt, re.I)
        rate = float(title[2])
        verify_move(c, stmt, rate, last['rate'])
        direction = title[1].lower().split()[0]
        expected = 'maintained' if rate == last['rate'] else 'increased' if rate > last['rate'] else 'reduced'
        if ('reduced' if direction == 'cut' else direction) != expected:
            raise ValueError('Prior Bank Rate inconsistent with announcement')
        effective = None
        if last['rate'] != rate:
            changed = re.search(when.strftime('%d %b %y') + r' ([\d.]+)', text(read(evidence)))
            if not changed or float(changed[1]) != rate:
                raise ValueError('No corresponding Bank Rate change')
            effective = when
    elif c == RBA:
        table = read(evidence)
        if 'taking effect the following day' not in text(table):
            raise ValueError('Unverified effective date convention')
        effective = when + timedelta(days=1)
        row, = [r for r in re.findall(r'<tr\b[^>]*>(.*?)</tr>', table, re.S)
                if text(r).startswith(effective.strftime('%-d %b %Y '))]
        change, rate = map(float, text(row).split()[3:5])
        if abs(rate-last['rate']-change) > 1e-6:
            raise ValueError('Inconsistent RBA prior')
        url = urljoin(evidence, re.search(r'href="(/media-releases/[^"]+\.html)"', row)[1])
        stmt = text(read(url))
        value = re.search(r'cash rate target.{0,40}? (?:to|at) ([\d.]+) per cent', stmt)
        if when.strftime('Date %-d %B %Y') not in stmt or not value or float(value[1]) != rate:
            raise ValueError('RBA statement and table disagree')
    else:
        raise ValueError('Missing publisher')
    if effective and not when <= effective <= when + timedelta(days=7):
        raise ValueError('Invalid implementation date')
    return dict(last, date=day, rate=rate, link=url, effective=effective.isoformat() if effective else '',
                evidence=evidence, previous=last['date'], prior=last['rate'], prior_link=last['link'],
                bp=round(100*(rate-last['rate']), 4), time_source=url if c == FED else last['time_source'])


def update(snap, old, request):
    now = instant(snap)
    if not now:
        return 0
    latest = archive(old)
    pages = {}
    blocked = set()
    def read(url):
        if not url.startswith(('https://www.federalreserve.gov/', 'https://www.bankofengland.co.uk/',
                               'https://www.rba.gov.au/')):
            raise ValueError('Unexpected publisher')
        if url not in pages:
            pages[url] = request(url)
        body, info = pages[url]
        if info.get('http') != 200:
            raise ValueError('Release not retrieved')
        return body.decode('utf-8', 'replace')
    with (ROOT / 'cb_meetings.csv').open() as f:
        for event in sorted(csv.DictReader(f), key=lambda e: e['decision_date']):
            c, day = event['country'], event['decision_date']
            if c not in (BOE, FED, RBA) or event['event_type'] != 'policy decision':
                continue
            last = latest[c]
            if c in blocked or day <= last['date'] or release_clock(day, last['clock'], last['tz'], now) is None:
                continue
            try:
                latest[c] = current(c, day, last, read)
            except (ValueError, AttributeError, TypeError, IndexError, ZeroDivisionError):
                # No fabricated previous decision if an intermediate meeting could not be read.
                blocked.add(c)
    snap['decisions'] = {c: p for c, p in latest.items() if c in (FED, BOE, RBA)
                         and release_clock(p['date'], p['clock'], p['tz'], now) is not None}
    return len(pages)


def attach(rows, snap, euro, decided, untimed):
    now = instant(snap)
    if not now:
        return
    decisions = archive(snap)
    for r in rows:
        if r['c'] == 'India' or r['i'] not in ('policy_rate', 'last_rate_change', 'y2_less_policy',
                                                'overnight_less_policy', 'real_policy_rate'):
            continue
        c = 'Euro area' if r['c'] in euro else r['c']
        if c not in decisions:
            continue
        p = decisions[c]
        if p.get('evidence_after') and datetime.fromisoformat(p['evidence_after']) > now:
            p = dict(p, effective='', evidence='', evidence_after='')
        stamp = release_clock(p['date'], p['clock'], p['tz'], now)
        if stamp is None or p['previous'] >= p['date']:
            continue
        if not p['clock'] and p.get('news_utc') and p.get('news_link'):
            seen = datetime.fromisoformat(p['news_utc'])
            local = seen.astimezone(ZoneInfo(p['tz']))
            if seen <= now and local.date().isoformat() == p['date']:
                city = p['tz'].split('/')[-1].replace('_', ' ')
                stamp.update(news_local=local.strftime('%H:%M:%S ')+city,
                             news_sgt=seen.astimezone(SGT).strftime('%Y-%m-%d %H:%M:%S'))
                # Supplementary timing cannot lift the completed-local-day gate.
                if (re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', p.get('reference') or '')
                        and p.get('reference_kind') and p.get('reference_url')):
                    guide = release_clock(p['date'], p['reference'], p['tz'], seen)
                    if guide:
                        stamp.update(reference_local=p['reference']+' '+city, reference_sgt=guide['sgt'])
        s = snap['series'].get(c + '/policy_rate', {})
        day = s.get('observation_date')
        if (not day or day > snap['as_of'] or s.get('unit') != '% p.a.' or not all(
                type(v) in (int, float) and math.isfinite(v) for v in (s.get('value'), p.get('rate'), p.get('prior')))):
            continue
        basis = 'daily' if s.get('frequency', '').startswith('daily') else s.get('frequency', 'source')
        newer = (untimed.get(c) or decided.get(c) or '') > p['date']
        effective = p.get('effective')
        if effective and (effective < p['previous'] or p['rate'] != p['prior'] and effective < p['date']):
            effective = ''
        review = newer or (day >= (effective or p['date']) and abs(s['value']-p['rate']) > .0001)
        bp = p.get('bp') if (effective or p.get('quoted') == 'yes' or p.get('bp') == 0) else None
        if not p['instrument'] or (bp is not None and abs(bp-100*(p['rate']-p['prior'])) > .0001):
            continue
        r['decision'] = dict(p, bp=bp, effective=effective, **stamp, observed=day, fixing=s['value'], basis=basis, review=review,
                             retained=s.get('state') != 'ok')
