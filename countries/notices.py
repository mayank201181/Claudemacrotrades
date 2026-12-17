"""Keep a quoted publication distinct from a later observation on the same indicator."""
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path

from comparisons import valid
from decisions import SGT, instant, release_clock

ROOT = Path(__file__).resolve().parent
with (ROOT / 'calendar.csv').open() as f:
    CALENDAR = {(r['country'], r['indicator']) for r in csv.DictReader(f) if r['country'] != 'India'}
with (ROOT / 'release_notices.csv').open() as f:
    PUBLICATIONS = {r['key']: r for r in csv.DictReader(f)}


def capture(series, histories, specs, previous):
    """Track first accepted observations across runs, not a synthetic real-time backfill."""
    for key in CALENDAR.intersection(specs):
        spec = specs[key]
        if spec.get('block') not in ('growth_slow', 'inflation', 'external', 'labour', 'activity_detail', 'housing'):
            continue
        code = '/'.join(key)
        s, points = series.get(code), histories.get(key)
        if (not s or s.get('state') != 'ok' or not s.get('last_success_utc') or not valid(s.get('value'))
                or not points or tuple(points[-1]) != (s['observation_date'], s['value'])):
            continue
        step = {'monthly': 1, 'quarterly': 3}.get(s['frequency'].split(';')[0].lower())
        if not step:
            continue
        # A new definition, unit, spliced source or agency starts a clean chain.
        definition = (spec.get('url'), spec.get('params'), spec.get('agency'), s.get('module'), s['unit'],
                      s['frequency'], s.get('source_agency'), bool(s.get('splice_date')),
                      spec.get('adjustment'), spec.get('parser_indicator'))
        fingerprint = hashlib.sha256(json.dumps(definition, sort_keys=True, default=str).encode()).hexdigest()
        day, value = points[-1]
        stamp = s['last_success_utc']
        v = dict(identity=fingerprint, period=day, first=value, first_seen=stamp)
        s['vintage'] = v
        old = previous.get(code, {}).get('vintage', {})
        if (old.get('identity') != fingerprint or not old.get('first_seen') or old['first_seen'] > stamp
                or not old.get('period') or not valid(old.get('first'))):
            continue
        if old['period'] == day:
            v.update(old)
            # A single-print release may omit the previous observation in this response.
            if not old.get('previous'):
                continue
        else:
            current, prior = date.fromisoformat(day), date.fromisoformat(old['period'])
            if (current.year-prior.year)*12 + current.month-prior.month != step:
                continue
            v.update(previous=old['period'], prior=old['first'], prior_seen=old['first_seen'])
        revised = dict(points).get(v['previous'])
        if valid(revised):
            v.update(revised=revised, revised_seen=stamp)


def published(p, now):
    if not p or not p['previous'] < p['period'] <= p['released'] or not (
            p['previous'] <= p['prior_date'] <= (p['revision_date'] or p['released']) <= p['released']):
        return None
    stamp = release_clock(p['released'], p['clock'], p['tz'], now)
    if stamp is None:
        return None
    result = dict(p, **stamp)
    for field in ('value', 'prior', 'revised', 'forecast'):
        try:
            number = float(p[field])
            result[field] = number if valid(number) else None
        except (KeyError, TypeError, ValueError):
            result[field] = None
    if not p['revision_date'] or not p.get('revision_link'):
        result['revised'] = None
    if not all(valid(result[k]) for k in ('value', 'prior')):
        return None
    # Only use forecasts available before the release. A date without a clock
    # must be a completed earlier day. A date alone never certifies a same-day call.
    cutoff = p.get('cutoff')
    try:
        if 'T' in cutoff:
            receipt = datetime.fromisoformat(cutoff)
            precedes = len(cutoff) in (16, 19) and receipt < datetime.fromisoformat(p['released']+'T'+p['clock'])
        else:
            precedes = len(cutoff) == 10 and date.fromisoformat(cutoff) < date.fromisoformat(p['released'])
    except (TypeError, ValueError):
        precedes = False
    fields = ('forecast_source', 'forecast_link', 'cutoff')
    verified = precedes and p['clock'] and p.get('forecast_source') and p.get('forecast_link', '').startswith('https://')
    # Polls sometimes name another quantity from the same release. Never
    # convert the survey into an estimated dollar amount using revised data.
    actual, unit, expected = (result.pop('other_'+k, '') for k in ('actual', 'unit', 'forecast'))
    if verified and unit and not p.get('forecast'):
        basis = {'Canada/building_permits': '% m/m SA', 'South Africa/current_account': '% GDP'}
        try:
            actual, expected = float(actual), float(expected)
            if unit == basis.get(p.get('key')) and valid(actual) and valid(expected):
                result['comparison'] = dict(value=actual, unit=unit, forecast=expected, **{k:p[k] for k in fields})
        except (TypeError, ValueError):
            pass
    if not (verified and valid(result['forecast'])) or unit:
        for k in ('forecast', *fields):
            result.pop(k, None)
    return result


def known(v, s, snap):
    """The refresh timestamp is its start. Still require every input by completion and desk cutoff."""
    try:
        end = datetime.fromisoformat(snap.get('fetch_complete_utc') or snap['fetch_utc'])
        latest = datetime.fromisoformat(s['last_success_utc'])
        first = datetime.fromisoformat(v['first_seen'])
        if not first <= latest <= end or latest.astimezone(SGT).date().isoformat() > snap['as_of']:
            return False
        if v.get('previous') and not (v['previous'] < v['period'] and
                                      datetime.fromisoformat(v['prior_seen']) <= first):
            return False
        if 'revised' in v and not first <= datetime.fromisoformat(v['revised_seen']) <= latest:
            return False
        return all(t.tzinfo for t in (end, first, latest))
    except (ValueError, TypeError, KeyError):
        return False


def attach(rows, snap):
    now = instant(snap)
    if not now:
        return
    for r in rows:
        if r['c'] == 'India':
            continue
        code = r['c']+'/'+r['i']
        p = published(PUBLICATIONS.get(code), now)
        if p:
            r['notice'] = dict(p, archived=bool(r['d'] and r['d'] > p['period']))
        s = snap['series'].get(code, {})
        v = s.get('vintage')
        if (v and r.get('d') and v['period'] == r['d'] <= snap['as_of'] and s.get('last_success_utc')
                and known(v, s, snap) and (v['first'] != s['value'] or v.get('previous'))):
            # Display on changed or recently scheduled lines without claiming a release stage.
            changed = v['first'] != s['value'] or ('revised' in v and v['revised'] != v.get('prior'))
            if changed or r.get('scheduled') and (not p or p['period'] < r['d']):
                r['vintage'] = {k: x for k, x in v.items() if k != 'identity'}
                r['vintage']['observed'] = s['last_success_utc']
