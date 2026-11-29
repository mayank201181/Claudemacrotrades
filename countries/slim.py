#!/usr/bin/env python3
"""Cut the fetch snapshot to what the app's Countries page shows. python3 slim.py snapshot.json countries.json"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import derive
snap = json.loads(Path(sys.argv[1]).read_text())
meta = {(r['country'], r['indicator']): r for r in csv.DictReader((ROOT / 'source_map.csv').open(encoding='utf-8'))}
rows = []
skipped = 0
for code, s in sorted(snap['series'].items()):
    m = meta.get((s['country'], s['indicator'])) or s.get('meta') or {}
    # Owner's rule (29 Nov 2026): a trending level whose source gives no year-ago value is not shown at all.
    if meta.get((s['country'], s['indicator'])) and derive.planned(m) and '(from' not in (s.get('unit') or ''):
        skipped += 1
        continue
    v = s.get('value')
    if isinstance(v, float):
        v = round(v, 4 if abs(v) < 10 else 2)
    chg = s.get('three_month_change')
    rows.append({
        'c': s['country'], 'b': m.get('block', ''), 'i': s['indicator'], 'v': v, 'u': s.get('unit') or '',
        'd': s.get('observation_date'), 'age': s.get('observation_age_days'), 'dir': s.get('three_month_direction'),
        'chg': round(chg, 4) if isinstance(chg, float) else chg, 'pct': s.get('percentile_10y'), 'pcts': s.get('percentile') or {}, 'n10': s.get('n_10y'),
        'st': s.get('state'), 'f': s.get('frequency') or '', 'ag': m.get('agency', ''), 'src': m.get('fallback') or s.get('source_url', ''),
        'note': (m.get('notes') or '')[:220],
    })
# Calendar (Astra A30, 29 Nov 2026): data releases and central bank decisions, next 120 days, times in SGT.
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
SGT = ZoneInfo('Asia/Singapore')
today = date.fromisoformat(snap.get('as_of') or date.today().isoformat())
end = today + timedelta(days=120)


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
    d, t = when(r['decision_date'], r['decision_time_local'], r['tz'])
    if not d or not (today - timedelta(days=1) <= d <= end):
        continue
    groups[(r['country'], d, 'cb')] = {'c': r['country'], 'd': d.isoformat(), 't': t, 'k': 'cb', 'ev': r['event'] or 'Policy decision',
                                       'per': '', 'i': ['policy_rate'], 'src': r['source_url']}
cal = sorted(groups.values(), key=lambda g: (g['d'], g['t'] or '99', g['c']))
out = {'as_of': snap.get('as_of'), 'cal': cal, 'fetch_utc': snap.get('fetch_utc'), 'rows': rows,
       'ok': sum(r['st'] == 'ok' for r in rows), 'total': len(rows)}
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
print(f"{out['ok']} of {out['total']} ok, {skipped} raw levels without a year-ago base left out, {len(json.dumps(out))} bytes")
