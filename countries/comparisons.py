"""Comparable observations only. Never replace a displayed reading or publish market history."""
import csv
from datetime import date, timedelta
import math
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
PROFILE = {'government_debt_average_maturity': 'years', 'gross_financing_need_gdp': '% GDP',
           'nonresident_government_debt_share': '% total general government debt'}
with (ROOT / 'fm_oct_minus_apr_2026.csv').open() as file:
    FM = {r['country']: r for r in csv.DictReader(file)}
FM_SOURCE = 'https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/october/english/msa.pdf'


def valid(v):
    return type(v) in (int, float) and math.isfinite(v)


def rate_context(s, points, spec, last):
    """Compute in the private fetch process. Only a dated difference leaves it."""
    i = s['indicator']
    freq = s.get('frequency', '').lower().split(';')[0]
    monthly = freq == 'monthly'
    ois = i.startswith('ois_meeting_')
    if not (i.startswith(('yield_', 'real_yield_', 'breakeven_')) or i in ('overnight_fix', 'interbank_3m') or ois):
        return
    if not (monthly or freq.startswith('daily')):
        return
    basis = ('monthly mean' if monthly else 'daily fixing' if i == 'overnight_fix' else
             'daily implied rate' if ois else 'daily transaction' if i == 'interbank_3m' else
             'daily close' if 'closing' in spec.get('notes', '').lower() else 'daily curve / benchmark')
    s['rate_context'] = result = {'basis': basis}
    if not (s.get('unit') in ('%', '% p.a.', '% per annum', '% p.a., 252-day basis')
            and points and tuple(points[-1]) == (s['observation_date'], s['value']) and valid(s['value'])):
        return
    end = date.fromisoformat(s['observation_date'])
    if ois:
        # A constant slot number changes its economic exposure on a meeting day.
        p = spec.get('params') or {}
        if (not isinstance(p, dict) or p.get('kind') not in ('ukpath', 'asx')
                or not isinstance(p.get('meeting'), int) or p['meeting'] < 1):
            return
        n = p['meeting'] - 1
        meetings = p.get('_meeting_dates', [])
        if not meetings or any(type(day) is not date for day in meetings) or meetings != sorted(set(meetings)):
            return
        def window(at):
            count = 2 if p['kind'] == 'ukpath' else 1
            dates = [day.isoformat() for day in meetings if day > at][n:n+count]
            return '–'.join(dates) if len(dates) == count else None
        result['meeting'] = window(end)
        if not result['meeting']:
            return
        # ASX publishes one date. Compare only the identical meeting on the prior accepted run.
        if p['kind'] == 'asx':
            prior = last.get('rate_context', {})
            if (not last.get('observation_date') or last.get('unit') != s['unit'] or not s.get('source_url')
                    or last.get('source_url') != s['source_url']
                    or result['meeting'] != prior.get('meeting') or not valid(last.get('value'))):
                return
            start = date.fromisoformat(last['observation_date'])
            bp = (s['value'] - last['value']) * 100
            if start == end and prior.get('date') and valid(prior.get('bp')):
                start = date.fromisoformat(prior['date'])
                bp += prior['bp']
            if 0 < (end-start).days <= 7:
                result.update(date=start.isoformat(), bp=round(bp, 4))
            return
    if monthly:
        target = end.replace(day=1) - timedelta(days=1)
    else:
        target = end - timedelta(days=7)
    for day, value in reversed(points[:-1]):
        start = date.fromisoformat(day)
        if start > target:
            continue
        if (target-start).days > (0 if monthly else 3) or not valid(value):
            return
        if ois and window(start) != result['meeting']:
            return
        result.update(date=day, bp=round((s['value'] - value)*100, 4))
        return


def capture(series, histories, specs, previous):
    for key, spec in specs.items():
        c, i = key
        code = '/'.join(key)
        s = series.get(code)
        if c == 'India' or not s or s.get('state') != 'ok' or not valid(s['value']):
            continue
        last = previous.get(code, {})
        rate_context(s, histories.get(key), spec, last)
        if (i in PROFILE and s['unit'] == last.get('unit') == PROFILE[i] and valid(last.get('value'))
                and s.get('module') == 'fd_fm_pdf' and last.get('module') == 'fd_fm_pdf'):
            # Preserve the prior edition through same-edition rereads and revisions.
            old, current = last.get('observation_date'), s['observation_date']
            if old == current:
                old = last.get('fm_prior', {}).get('date')
            if old and 150 <= (date.fromisoformat(current)-date.fromisoformat(old)).days <= 210:
                base = last.get('fm_prior', {}).get('value') if last['observation_date'] == current else last['value']
                if valid(base):
                    s['fm_prior'] = dict(date=old, value=base)


def fiscal_pair(s, following, cutoff):
    year = date.fromisoformat(cutoff).year
    # An unsuccessful request overwrites evidence_sha256 with the error response hash.
    if not (s.get('state') == following.get('state') == 'ok' and s.get('unit') == following.get('unit') == '% GDP'
            and s.get('module') == following.get('module') == 'fd30' and s['country'] == following.get('country')
            and following.get('indicator') == s['indicator'].replace('this_year', 'next_year')
            and s.get('source_url') and s['source_url'] == following.get('source_url')
            and s.get('evidence_sha256') and s['evidence_sha256'] == following.get('evidence_sha256')
            and s.get('observation_date') == following.get('observation_date') and s.get('observation_date')
            and s['observation_date'] <= cutoff and s.get('weo_year') == year and following.get('weo_year') == year+1
            and valid(s.get('value')) and valid(following.get('value'))):
        return {'missing': True}
    basis = {'United States': 'WEO calendar year', 'United Kingdom': 'WEO calendar year',
             'Thailand': 'WEO fiscal year', 'Singapore': 'WEO calendar mapping of fiscal years',
             'South Africa': 'WEO calendar mapping of fiscal years', 'New Zealand': 'WEO calendar conversion',
             'Australia': 'WEO calendar conversion'}.get(s['country'], 'WEO reference year')
    return dict(year=year, basis=basis, following=round(following['value'], 3),
                pp=round(following['value'] - s['value'], 3))


def attach(rows, snap, meta):
    lookup = {(r['c'], r['i']): r for r in rows if r['c'] != 'India'}
    series, cutoff = snap['series'], snap['as_of']
    profiles = {}
    for (c, i), row in lookup.items():
        s = series[c + '/' + i]
        # A retained pre-upgrade row has a verifiable frequency but no accepted comparison.
        context = s.copy()
        if not context.get('rate_context') and context.get('indicator') and context.get('frequency'):
            rate_context(context, [], meta.get((c, i), {}), {})
        if context.get('rate_context'):
            row['rate_context'] = context['rate_context']
        if i in ('imf_budget_balance_this_year', 'imf_government_debt_this_year'):
            other = i.replace('this_year', 'next_year')
            pair = series[c+'/'+other] if (c, other) in lookup else {}
            row['fiscal_pair'] = fiscal_pair(s, pair, cutoff)
        if i not in PROFILE or c not in FM or s.get('unit') != PROFILE[i] or not valid(s.get('value')):
            continue
        row['profile'] = {'missing': True}
        # An archived print is separate from a retained feed observation. Only publish the
        # verified October differences after edition end, and only against the exact April base.
        anchor, diff = meta.get((c, i), {}), FM[c].get(i)
        issue = s.get('observation_date') or ''
        prior = s.get('fm_prior', {})
        if (diff and cutoff >= '2026-10-31' and issue <= '2026-10-31' and anchor.get('obs_date') == '2026-04-15'
                and anchor.get('unit') == PROFILE[i] and anchor.get('module') == 'fd_fm_pdf'
                and s.get('module') in (None, 'fd_fm_pdf')):
            before = float(anchor['value'])
            after = round(before + float(diff), 3)
            if (issue == anchor['obs_date'] and before == s['value']) or (issue == '2026-10-31' and after == s['value']):
                profiles[c, i] = dict(issue='2026-10-31', current=after, prior=before, previous=anchor['obs_date'],
                                      link=FM_SOURCE, table=FM[c]['table'], archive=True)
        elif (issue > '2026-10-31' and issue <= cutoff and s.get('module') == 'fd_fm_pdf'
              and s['state'] == 'ok' and prior and valid(prior.get('value')) and prior.get('date')
              and 150 <= (date.fromisoformat(issue)-date.fromisoformat(prior['date'])).days <= 210):
            profiles[c, i] = dict(issue=issue, current=s['value'], prior=prior['value'], previous=prior['date'],
                                  link=s['source_url'], table=FM[c]['table'])
    for (c, i), p in profiles.items():
        peers = [x['current'] for (other, ind), x in profiles.items() if ind == i and c != other
                 and x['issue'] == p['issue'] and x['table'] == p['table']]
        p.update(n=len(peers), peer=round(median(peers), 3) if len(peers) >= 3 else None)
        lookup[c, i]['profile'] = p
