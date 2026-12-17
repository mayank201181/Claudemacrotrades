"""Rolling event slice for outside trackers (Grok Data Desk).

Reads the Countries calendar (countries-data/countries.json: 24 economies, releases and
central bank decisions, refreshed several times a day) and the 2027 rows of dash.event_cal
(migrations 032 and 039, for times and for event types the Countries calendar lacks).
Writes next48h.txt and next48h.json: every event from 12 hours ago to 48 hours ahead,
Singapore time, with status. Prior and consensus are not held here, so the reader is told to source them.
Stdlib only.
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import urllib.request

SGT = dt.timezone(dt.timedelta(hours=8))
COUNTRIES_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/countries-data/countries.json'
CODE = {'US': 'United States', 'EZ': 'Euro area', 'UK': 'United Kingdom', 'JP': 'Japan', 'AU': 'Australia',
        'NZ': 'New Zealand', 'CA': 'Canada', 'CH': 'Switzerland', 'CN': 'China', 'IN': 'India', 'ID': 'Indonesia',
        'KR': 'South Korea', 'MY': 'Malaysia', 'PH': 'Philippines', 'SG': 'Singapore', 'TH': 'Thailand',
        'TW': 'Taiwan', 'NO': 'Norway', 'SE': 'Sweden', 'XX': 'Global'}
# event_cal types to add as their own lines (the Countries calendar does not carry them)
EXTRA_TYPES = {'US_EIA_CRUDE', 'OPEC_MEETING', 'NO_NORGES', 'SE_RIKSBANK', 'US_REFUNDING_FINANCING',
               'US_REFUNDING_STATEMENT', 'US_FOMC_MINUTES', 'CN_LPR'}
ROW = re.compile(r"^\s*\('([^']*)', '([A-Z0-9_]+)', '(\d{4}-\d\d-\d\d)', (NULL|null|'[^']*'), (NULL|null|'[^']*'), (true|false)")


def load_event_cal(paths):
    names = {}
    out = []
    for p in paths:
        text = pathlib.Path(p).read_text()
        for m in re.finditer(r"\('([A-Z0-9_]+)', '([^']+)', '([A-Z]{2})', '([a-z]+)'", text):
            names[m.group(1)] = (m.group(2), m.group(3), m.group(4))
        for line in text.splitlines():
            m = ROW.match(line)
            if not m:
                continue
            ts = m.group(4)
            ts = None if ts.lower() == 'null' else dt.datetime.fromisoformat(ts.strip("'").replace('+00', '+00:00'))
            out.append({'type': m.group(2), 'date': m.group(3), 'ts': ts, 'proxy': m.group(6) == 'true'})
    return out, names


def build(countries, event_rows, type_names, now):
    lo, hi = now - dt.timedelta(hours=12), now + dt.timedelta(hours=48)
    lo_d, hi_d = lo.date().isoformat(), hi.date().isoformat()
    ts_by = {}
    for r in event_rows:
        name, cc, kind = type_names.get(r['type'], (r['type'], 'XX', 'other'))
        if r['ts'] is not None and kind == 'cb':
            ts_by[(CODE.get(cc, cc), r['date'], kind)] = r['ts'].astimezone(SGT)
    items = []
    for e in countries.get('cal', []):
        d = e['d']
        if not lo_d <= d <= hi_d:
            continue
        t = e.get('t') or ''
        when = None
        if t:
            when = dt.datetime.fromisoformat(f'{d}T{t}').replace(tzinfo=SGT)
        elif e['k'] == 'cb' and (e['c'], d, 'cb') in ts_by:
            # one policy decision per country per day, so the event_cal decision time is the same event;
            # data releases share country/date/kind with other releases and are never time-filled
            when = ts_by[(e['c'], d, e['k'])]
        if when is not None and not lo <= when <= hi:
            continue
        items.append({'date': when.date().isoformat() if when else d, 'time_sgt': when.strftime('%H:%M') if when else None,
                      'country': e['c'], 'kind': e['k'], 'event': e['ev'], 'period': e.get('per'),
                      'source': e.get('src')})
    for r in event_rows:
        if r['type'] not in EXTRA_TYPES or not lo_d <= r['date'] <= hi_d:
            continue
        name, cc, kind = type_names.get(r['type'], (r['type'], 'XX', 'other'))
        when = r['ts'].astimezone(SGT) if r['ts'] else None
        if when is not None and not lo <= when <= hi:
            continue
        items.append({'date': when.date().isoformat() if when else r['date'], 'time_sgt': when.strftime('%H:%M') if when else None,
                      'country': CODE.get(cc, cc), 'kind': kind, 'event': name + (' (date rule-derived)' if r['proxy'] else ''),
                      'period': None, 'source': None})
    items.sort(key=lambda x: (x['date'], x['time_sgt'] or '99:99', x['kind'] != 'cb', x['country']))
    for x in items:
        if x['time_sgt']:
            start = dt.datetime.fromisoformat(f"{x['date']}T{x['time_sgt']}").replace(tzinfo=SGT)
            x['status'] = 'DUE' if start > now else 'CHECK OUTCOME'
        else:
            # the date is the issuer's local date: it has ended everywhere only once UTC-12 has passed it
            last_day = now.astimezone(dt.timezone(dt.timedelta(hours=-12))).date().isoformat()
            x['status'] = 'CHECK OUTCOME' if x['date'] < last_day else 'TIME NOT HELD, CHECK IF OUT'

    return items, lo, hi


def render(items, now, lo, hi, as_of):
    lines = [
        'MACRO DESK EVENT TRACKER — next 48 hours (Singapore time, SGT = UTC+8)',
        f'Built {now:%a %d %b %Y %H:%M} SGT. Window {lo:%d %b %H:%M} to {hi:%d %b %H:%M} SGT. Calendar as of {as_of}.',
        'Dates with a time are Singapore dates; "time?" lines sit on the issuer\'s local date.',
        f'{len(items)} events. CB = central bank decision (tier 1, always report). Prior and consensus are not held here:',
        'take both from the publisher release and consensus sources at release time.',
        'Status: DUE = not out yet; CHECK OUTCOME = scheduled time has passed, report actual vs consensus and prior;',
        'TIME NOT HELD, CHECK IF OUT = due that day (issuer local date) at a time this calendar does not hold: look up the time, report it if already out, else track it.',
        '',
    ]
    day = None
    for x in items:
        if x['date'] != day:
            day = x['date']
            lines.append(f"=== {dt.date.fromisoformat(day):%a %d %b %Y} ===")
        tag = 'CB  ' if x['kind'] == 'cb' else 'DATA' if x['kind'] == 'data' else 'OTHR'
        t = x['time_sgt'] or 'time?'
        per = f" [{x['period']}]" if x.get('period') else ''
        line = f"{t:>5} SGT  {tag}  {x['country']}: {x['event']}{per}  | {x['status']}"
        lines.append(line)
    lines += ['', 'Source: Macro Desk calendar (publisher release calendars and central bank schedules).']
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--countries', help='local countries.json (default: fetch the countries-data branch)')
    ap.add_argument('--now', help='ISO time, for tests')
    ap.add_argument('--out', default='out')
    a = ap.parse_args()
    root = pathlib.Path(__file__).resolve().parents[2]
    if a.countries:
        countries = json.loads(pathlib.Path(a.countries).read_text())
    else:
        with urllib.request.urlopen(COUNTRIES_URL, timeout=60) as r:
            countries = json.loads(r.read())
    mig = root / 'supabase' / 'migrations'
    rows, names = load_event_cal([mig / '016_event_library.sql', mig / '032_event_cal_2027.sql',
                                  mig / '039_event_cal_2027_gapfill.sql'])
    now = dt.datetime.fromisoformat(a.now).astimezone(SGT) if a.now else dt.datetime.now(SGT)
    items, lo, hi = build(countries, rows, names, now)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'next48h.txt').write_text(render(items, now, lo, hi, countries.get('as_of')))
    (out / 'next48h.json').write_text(json.dumps({'built_sgt': now.isoformat(timespec='minutes'),
                                                  'calendar_as_of': countries.get('as_of'), 'events': items}, indent=1))
    print(f'{len(items)} events written')


if __name__ == '__main__':
    main()
