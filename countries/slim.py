#!/usr/bin/env python3
"""Cut the fetch snapshot to what the app's Countries page shows. python3 slim.py snapshot.json countries.json"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import derive
import comparisons
snap = json.loads(Path(sys.argv[1]).read_text())
_all = list(csv.DictReader((ROOT / 'source_map.csv').open(encoding='utf-8')))
pub_ag = {(r['country'], r['splice_into']): r['agency'] for r in _all if r.get('splice_into') and r['status'] == 'PASS'}
meta = {(r['country'], r['indicator']): r for r in csv.DictReader((ROOT / 'source_map.csv').open(encoding='utf-8'))}
# Lines found to carry the wrong series (e.g. a different index than the publisher's headline) are withheld
# until a verified publisher feed replaces them; reasons in withheld.csv.
_wf = ROOT / 'withheld.csv'
withheld = {(r['country'], r['indicator']): r['reason'] for r in csv.DictReader(_wf.open(encoding='utf-8'))} if _wf.exists() else {}
# Unit text corrected line by line (audit, 30 Nov 2026): unit_overrides.csv, then the general rules in unit_text().
_uf = ROOT / 'unit_overrides.csv'
unit_fix = {(r['country'], r['indicator']): r['unit'] for r in csv.DictReader(_uf.open(encoding='utf-8'))} if _uf.exists() else {}


def unit_text(country, ind, unit, agency):
    """The unit the page prints. The map's unit is wrong or bare on some aggregator lines."""
    if (country, ind) in unit_fix:
        return unit_fix[(country, ind)]
    u = (unit or '').strip()
    oecd = (agency or '').startswith('OECD')
    if ind == 'capacity_utilisation' and u.startswith('OECD unit'):
        return '% of capacity (national business survey, via OECD)'
    if ind in ('consumer_confidence', 'business_confidence', 'manufacturing_confidence') and oecd and u.lower() == 'percentage balance':
        return 'national survey reading via OECD (a balance or an index, by country)'
    if ind == 'participation_rate' and u.startswith('Percentage of working age population'):
        return '% of population aged 15 to 64 (OECD definition; national headlines often use 15+)'
    if ind in ('yield_10y', 'rates_curve_yield_10y') and oecd:
        return '% p.a., OECD monthly average' if country in ('Australia', 'South Korea') else '% p.a., monthly average'
    if u.lower() in ('%', 'percent', 'per cent'):
        if ind == 'real_gdp_qoq':
            return '% q/q (unannualised)'
        if ind.endswith('_yoy'):
            return '% y/y'
        if ind.endswith('_mom'):
            return '% m/m'
        if ind == 'unemployment':
            return '% of labour force'
    return u


def too_old(s):
    """A number far older than its own frequency allows is a dead feed, not a reading (audit, 30 Nov 2026):
    daily, weekly and monthly lines older than nine months and quarterly lines older than 500 days are left out."""
    f = (s.get('frequency') or '').lower().split(';')[0]
    age = s.get('observation_age_days')
    if age is None or not isinstance(s.get('value'), (int, float)) or any(t in f for t in ('annual', 'semi', 'trienn', 'irregular')):
        return False
    return age > 270 if any(t in f for t in ('dai', 'week', 'month')) else age > 500 if 'quarter' in f else False


def national_config(row):
    params = row.get('params') or '{}'
    return derive.money.options({'params':json.loads(params)}) if isinstance(params,str) else derive.money.options(row)


def prepare_money_rows(rows):
    """A national aggregate with two roles has one display row; paired stock/GDP rows need a common period."""
    records={(r['c'],r['i']):r for r in rows}
    missing=set()
    for (c,ind), row in records.items():
        if ind in derive.money.RATIO_PAIRS:
            other=derive.money.RATIO_PAIRS[ind]
            change=records.get((c,other))
            if not change or row['d']!=change['d'] or any(r['v'] is None for r in (row,change)):
                missing.update(((c,ind),(c,other)))
        elif ind in derive.money.RATIO_PAIRS.values():
            base=next(k for k,v in derive.money.RATIO_PAIRS.items() if v==ind)
            if (c,base) not in records:missing.add((c,ind))
    for (c,ind), row in records.items():
        if ind not in derive.money.GROWTH.values() or ind=='broad_money_headline_yoy':continue
        headline=records.get((c,'broad_money_headline_yoy'))
        if not headline or headline['v'] is None:continue
        opts=national_config(meta.get((c,ind),{}))
        equivalent=national_config(meta.get((c,'broad_money_headline_yoy'),{})).get('concept')
        # Suppress only an explicitly certified identity. Two coincident printed values prove nothing.
        if equivalent and equivalent==opts.get('concept'):
            missing.add((c,ind))
            family=next(k for k,v in derive.money.GROWTH.items() if v==ind)
            if (c,'broad_money_3m_ann') in records:missing.add((c,family+'_3m_ann'))
    # The legacy NZ “OECD” key actually carries the national RBNZ C50 rate.
    # Use its newer dated reading once; retain the older IMF series for history.
    legacy_national=records.get(('New Zealand','oecd_broad_money_yoy'))
    legacy_imf=records.get(('New Zealand','broad_money_yoy'))
    if (legacy_national and legacy_imf and legacy_national.get('ag')=='Reserve Bank of New Zealand'
            and legacy_national.get('v') is not None and legacy_national.get('d','')>=legacy_imf.get('d','')):
        missing.add(('New Zealand','broad_money_yoy'))
    rows=[r for r in rows if (r['c'],r['i']) not in missing]
    # Respect the relative order of existing rows outside the money block.
    by_country={}
    for r in rows:
        if r['b']=='money_banking':by_country.setdefault(r['c'],[]).append(r)
    for group in by_country.values():
        group.sort(key=lambda r: r['i']!='broad_money_headline_yoy')
    groups={c:iter(group) for c,group in by_country.items()}
    return [next(groups[r['c']]) if r['b']=='money_banking' else r for r in rows]


rows = []
skipped = 0
held = 0
stale = 0
for code, s in sorted(snap['series'].items()):
    if s['indicator'].startswith(derive.money.PREFIX):
        continue
    if (s['country'], s['indicator']) in withheld:
        held += 1
        continue
    if too_old(s):
        stale += 1
        continue
    m = meta.get((s['country'], s['indicator'])) or s.get('meta') or {}
    if s['country'] == 'Singapore' and s['indicator'] == derive.SG_REVENUE_YOY:
        m = dict(m, fallback=meta[('Singapore', 'monthly_fiscal')]['fallback'])
    # Owner's rule (29 Nov 2026): a trending level whose source gives no year-ago value is not shown at all.
    if meta.get((s['country'], s['indicator'])) and derive.planned(m) and '(from' not in (s.get('unit') or ''):
        skipped += 1
        continue
    v = s.get('value')
    if isinstance(v, float):
        v = round(v, 4 if abs(v) < 10 else 2)
    chg = s.get('three_month_change')
    note = (m.get('notes') or '')[:220]
    target = None
    if s['country'] != 'India' and s['indicator'].startswith('imf_') and s['indicator'].endswith(('_this_year','_next_year')):
        # An outage at New Year can leave the prior target in one slot only.
        # Neither today's date nor the WEO issue date determines the retained target.
        year = s.get('weo_year')
        if isinstance(year,int) and 1900 <= year <= 9999:
            target = year
        note = ('WEO reference year ' + (str(target) if target else 'unverified')
                + '. Date is the WEO publication date. Fiscal years follow IMF labels.'
                + (' Inflation is the annual average.' if s['indicator'].startswith('imf_inflation_') else ''))
    rows.append({
        'c': s['country'], 'b': m.get('block', ''), 'i': s['indicator'], 'v': v, 'u': (m.get('unit_text') if str(m.get('row_origin','')).upper().startswith('A46') else '') or unit_text(s['country'], s['indicator'], s.get('unit'), m.get('agency', '')),
        'd': s.get('observation_date'), 'age': s.get('observation_age_days'), 'dir': s.get('three_month_direction'),
        'chg': round(chg, 4) if isinstance(chg, float) else chg, 'pct': s.get('percentile_10y'), 'pcts': s.get('percentile') or {}, 'n10': s.get('n_10y'),
        'st': s.get('state'), 'f': s.get('frequency') or '', 'ag': s.get('source_agency') or (pub_ag.get((s['country'], s['indicator'])) if s.get('splice_date') else None) or m.get('agency', ''),
        # The map's fallback column is a readable page on some rows and plain text on others: only a URL makes a link.
        'src': s.get('source_url', '') if s.get('splice_date') or not (m.get('fallback') or '').startswith('http') else m['fallback'],
        'sj': s.get('splice_date'),
        **({'survey': s['survey']} if s.get('survey') and s['country'] == 'United Kingdom' else {}),
        **({'prev': s['previous_observation']} if s.get('previous_observation')
           and chg is None and not s.get('percentile') and s['country'] != 'India' else {}),
        'note': note,
        **({'weo_year': target} if target else {}),
        # Why the last fetch failed ("HTTP 403", TLS error), for the daily desk health check (13 Dec 2026).
        'e': (str(s.get('error'))[:90] if s.get('state') != 'ok' and s.get('error') else None),
        **({'last_good_utc': s['last_success_utc']} if s['country'] != 'India' and s.get('state') == 'retained'
           and s.get('last_success_utc') else {}),
        **({'benchmark_date': s['benchmark_date']} if s.get('benchmark_date') else {}),
    })
rows=prepare_money_rows(rows)
# Calendar (Astra A30, 29 Nov 2026): data releases and central bank decisions, next 120 days, times in SGT.
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
SGT = ZoneInfo('Asia/Singapore')
today = date.fromisoformat(snap.get('as_of') or date.today().isoformat())
end = today + timedelta(days=120)

# Bundle the A55 verdict with its exact input version. The site can age a
# cached reading across missed runs using the same calendar as the job.
sys.path.insert(0, str(ROOT.parent))
from scripts import freshness

sessions = {}
index = {'/'.join((r['c'], r['b'], r['i'])): r for r in rows}
for receipt in freshness.countries({'rows': rows}, ROOT, today):
    if receipt['cadence'] != 'daily':
        continue
    cal = receipt['calendar']
    if cal not in sessions:
        sessions[cal] = [(today + i * freshness.DAY).isoformat() for i in range(31)
                         if freshness.is_session(cal, today + i * freshness.DAY)]
    index[receipt['id']].update(session=cal, lag_sessions=receipt['lag_sessions'],
                                session_status=receipt['status'])



def when(d, t, tz):
    if not d:
        return None, ''
    if t and tz:
        try:
            x = datetime.fromisoformat(f'{d}T{t[:5]}').replace(tzinfo=ZoneInfo(tz)).astimezone(SGT)
            return x.date(), x.strftime('%H:%M')
        except Exception:
            pass
    return date.fromisoformat(d), ''


groups = {}
for r in csv.DictReader((ROOT / 'calendar.csv').open(encoding='utf-8')):
    if r['indicator'] in ('policy_rate', 'rates_curve_policy_rate', 'next_meeting', 'last_rate_change'):
        continue  # decisions come from cb_meetings.csv
    d, t = when(r['release_date'], r['release_time_local'], r['tz'])
    if not d or not (today - timedelta(days=1) <= d <= end):
        continue
    k = (r['country'], d, r['publisher_event'] or r['indicator'])
    g = groups.setdefault(k, {'c': r['country'], 'd': d.isoformat(), 't': t, 'k': 'data', 'ev': r['publisher_event'] or r['indicator'],
                              'per': r['period_covered'], 'i': [], 'src': r['source_url']})
    if r['indicator'] not in g['i']:
        g['i'].append(r['indicator'])
for r in csv.DictReader((ROOT / 'cb_meetings.csv').open(encoding='utf-8')):
    if r['event_type'] != 'policy decision':
        continue
    # Apply the regular Fed statement convention only to scheduled policy
    # decisions. Source https://www.federalreserve.gov/newsevents/pressreleases/monetary20250905a.htm
    standard = r['country'] == 'United States' and not r['decision_time_local']
    d, t = when(r['decision_date'], '14:00' if standard else r['decision_time_local'], r['tz'])
    if not d or not (today - timedelta(days=1) <= d <= end):
        continue
    groups[(r['country'], d, 'cb')] = {'c': r['country'], 'd': d.isoformat(), 't': t, 'k': 'cb', 'ev': r['event'] or 'Policy decision',
                                       'per': '', 'i': ['policy_rate'], 'src': r['source_url'],
                                       'local': r['decision_date'], 'standard': standard}
# Lag check (29 Nov 2026): a release dated before today whose period is newer than the line shows means our feed
# is behind its publisher; the page flags it on the line ("newer print out").
import re
MON = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
ORD = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, '1st': 1, '2nd': 2, '3rd': 3, '4th': 4}


def period_end(t):
    """(year, month) a published period ends in, or None."""
    t = (t or '').lower().replace('.', '')
    if not t:
        return None
    m = re.search(r'q([1-4]),? fy (\d{4})', t)                    # India: Q3, FY 2026-27 = Oct-Dec 2026
    if m:
        q, y = int(m.group(1)), int(m.group(2))
        return (y, 3 * q + 3) if q < 4 else (y + 1, 3)
    m = re.search(r'q([1-4])\s*/\s*(\d{2,4})|(\d{4})\s*q([1-4])|q([1-4])\s+(\d{4})', t)
    if m:
        q, y = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3)) if m.group(3) else (m.group(5), m.group(6))
        y = int(y); y = y + 2000 if y < 100 else y
        return (y, 3 * int(q))
    m = re.search(r'(first|second|third|fourth|1st|2nd|3rd|4th|[1-4](?:st|nd|rd|th)?) quarter(?: and year)? (\d{4})', t)
    if m:
        k = m.group(1); q = ORD.get(k) or int(k[0])
        return (int(m.group(2)), 3 * q)
    m = re.search(r'(\d{4})-(\d{2})$', t)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    ms = re.findall(r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*', t)
    ys = re.findall(r'(\d{4})|/(\d{2})\b', t)
    if ms and ys:
        y = [int(a or ('20' + b)) for a, b in ys][-1]
        return (y, MON[ms[-1]])
    return None


def obs_end(d, f):
    x = date.fromisoformat(d)
    if 'quarter' in (f or '').lower():
        return (x.year, 3 * ((x.month - 1) // 3 + 1))
    return (x.year, x.month)


def matches_cadence(frequency, period):
    # A quarter-end month can describe a monthly or a quarterly series.
    # Only match an explicit quarter to quarterly observations. Do not tie
    # an annual stock ratio to a monthly or quarterly release of flows.
    freq = (frequency or '').split(';')[0].strip().lower()
    quarter = re.search(r'quarter|\bq[1-4]\b', period, re.I)
    return freq == ('quarterly' if quarter else 'monthly')


lag, recent = {}, {}
for r in csv.DictReader((ROOT / 'calendar.csv').open(encoding='utf-8')):
    released, _ = when(r['release_date'], r['release_time_local'], r['tz'])
    if not released or released >= today:
        continue
    pe = period_end(r['period_covered'])
    s = snap['series'].get(r['country'] + '/' + r['indicator'])
    if not pe or not s or not s.get('observation_date'):
        continue
    if not matches_cadence(s.get('frequency'), r['period_covered']):
        continue
    key = r['country'], r['indicator']
    obs = obs_end(s['observation_date'], s.get('frequency'))
    if obs < pe:
        lag[key] = max(lag.get(key, ()), (released, r['period_covered']))
    elif obs == pe and (today - released).days <= 7:
        recent[key] = max(recent.get(key, ''), released.isoformat())

cal = sorted(groups.values(), key=lambda g: (g['d'], g['t'] or '99', g['c']))
# Decision check (16 Dec 2026, India showed 5.50 after the 4 Dec hike to 6.00): a scheduled policy decision that has
# passed but is newer than a daily policy line's last observation means the source has not caught up (BIS publishes
# weekly and can lag weeks). The line keeps its value and is flagged, never shown as current.
decided = {}
untimed_today = {}
_now = datetime.fromisoformat(snap['fetch_utc']).astimezone(SGT) if snap.get('fetch_utc') else None
for r in csv.DictReader((ROOT / 'cb_meetings.csv').open(encoding='utf-8')):
    if r['event_type'] != 'policy decision' or not r['decision_date']:
        continue
    standard = r['country'] == 'United States' and not r['decision_time_local']
    d, t = when(r['decision_date'], '14:00' if standard else r['decision_time_local'], r['tz'])
    done = d < today or (d == today and t and _now is not None and _now.strftime('%H:%M') >= t)
    # An untimed meeting is unconfirmed throughout the publisher's day.
    # Use that same clock when switching to the completed-meeting warning.
    if _now and not t and r['tz'] and r['country'] != 'India':
        local_day = _now.astimezone(ZoneInfo(r['tz'])).date().isoformat()
        done = r['decision_date'] < local_day
        if r['decision_date'] == local_day:
            untimed_today[r['country']] = r['decision_date']
    if done and r['decision_date'] > decided.get(r['country'], ''):
        decided[r['country']] = r['decision_date']
for row in rows:
    if row['i'] in ('policy_rate', 'rates_curve_policy_rate') and 'daily' in (row.get('f') or '').lower() and row.get('d'):
        last = decided.get(row['c'])
        if last and last > row['d']:
            row['pending'] = last
instant = datetime.fromisoformat(snap['fetch_utc']).astimezone(SGT) if snap.get('fetch_utc') else None
clock = instant.strftime('%H:%M') if instant and instant.date() == today else ''
for row in rows:
    key = row['c'], row['i']
    if row['c'] != 'India' and row['i'] in ('policy_rate', 'last_rate_change', 'rates_curve_policy_rate',
                                               'y2_less_policy', 'overnight_less_policy'):
        owner = 'Euro area' if row['c'] in derive.EURO else row['c']
        policy = snap['series'].get(owner + '/policy_rate', {})
        through = policy.get('observation_date')
        # A change-only source can legitimately be old. The daily BIS
        # history, published weekly, is verified only up to its last point.
        decision = untimed_today.get(owner) or decided.get(owner)
        if (decision and not row.get('pending') and through and through < decision
                and 'weekly publication' in policy.get('frequency', '').lower()):
            row['policy_check'] = decision
    if key == ('Singapore', derive.SG_REVENUE_YOY):
        key = ('Singapore', 'monthly_fiscal')  # same SingStat release
    if key in lag:
        scheduled, period = lag[key]
        row['lag'] = f'{period} due {scheduled}'
    elif key in recent:
        row['scheduled'] = recent[key]
    if row['i'] != 'next_meeting':
        continue
    events = [e for e in cal if e['c'] == row['c'] and e['k'] == 'cb']
    upcoming = next((e for e in events if e['d'] > today.isoformat() or (
        e['d'] == today.isoformat() and (not e['t'] or e['t'] > clock))), None)
    elapsed = any(e['local'] == row['v'] and e['d'] == today.isoformat()
                  and e['t'] and e['t'] <= clock for e in events)
    # Preserve a fresh forward date supplied directly by the publisher.
    if not row['v'] or row['v'] < today.isoformat() or elapsed or (
            upcoming and row['v'] == upcoming['local']):
        if upcoming:
            row.update(v=upcoming['d'], d=upcoming['d'], src=upcoming['src'],
                       u='scheduled date (SGT)' if upcoming['t'] else 'scheduled date (local)',
                       scheduled_time=upcoming['t'], age=0, st='calendar',
                       ag='Policy calendar', note='Scheduled decision. Confirm time with the publisher.')
        else:
            row.update(v=None, d=None, age=None, st='unavailable', note='Next decision not confirmed.')
comparisons.attach(rows, snap, meta)
out = {'as_of': snap.get('as_of'), 'cal': cal, 'fetch_utc': snap.get('fetch_utc'), 'rows': rows,
       'ok': sum(r['st'] == 'ok' for r in rows), 'total': len(rows)}
out['sessions'] = sessions
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
print(f"{len(lag)} lines behind their publisher; {out['ok']} of {out['total']} ok, {skipped} raw levels without a year-ago base left out, {held} withheld (wrong or unverified series), {stale} left out as too old, {len(json.dumps(out))} bytes")
