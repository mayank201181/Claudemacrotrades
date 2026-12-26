"""Build the public row ledger. Only committed data-branch inputs, no private market history.
Display units are labels, not vendor levels. A match to an intermediary or to the chart's
own data is intentionally never counted as a match to a national release.
"""
import calendar
from collections import Counter
import csv
from datetime import date, datetime, timedelta
import json
import math
import re
from statistics import mean
from urllib.parse import urlsplit

from dateutil.relativedelta import relativedelta

from check_feeds import rows as source_map, snap, series, get, write, CEILING
from publishers import ROOT, OUT

doc = get('countries', 'countries.json')
assert (doc['fetch_utc'], doc['as_of']) == (snap['fetch_utc'], CEILING)
day = date.fromisoformat(CEILING)
fetch_time = datetime.fromisoformat(doc['fetch_utc'])
raw = {(r['country'], r['indicator']): r for r in series.values()}
rows = {(r['c'], r['i']): r for r in doc['rows']}
assert len(rows) == doc['total']
countries = sorted(set(c for c, _ in rows))
hist = {}
for c in countries:
    slug = re.sub('[^a-z]+', '_', c.lower()).strip('_')
    for i, rec in get('countries', f'hist/{slug}.json').items():
        hist[c, i] = rec
source_checks = {r['key']: r for r in csv.DictReader((OUT / 'feed_checks.csv').open())}
policies = {r['country']: r for r in csv.DictReader((OUT.parent / 'policy' / 'decisions.csv').open())}
daily = {r['key']: r for r in csv.DictReader((OUT / 'daily.csv').open())}
annex = {r['key']: r for r in csv.DictReader((OUT / 'annex.csv').open())}
alternatives = {r['key']: r for r in csv.DictReader((OUT / 'alternatives.csv').open())}
notices = {r['key']: r for r in csv.DictReader((OUT / 'notices.csv').open())}
legs = {r['key']: r for r in csv.DictReader((OUT / 'legs.csv').open())}
hidden = set(re.findall(r"'([^']+)'", next(x for x in (ROOT/'site/countries.js').read_text().splitlines()
                                          if 'const HIDE = new Set' in x)))
glance = [['real_gdp_yoy'], ['core_cpi_3m_ann', 'core_cpi_yoy', 'cpi_yoy'], ['real_policy_rate'],
          ['y2_less_policy'], ['unemployment'], ['current_account_gdp'], ['budget_balance_gdp'], ['reer_monthly']]
tiles = {(c, next(i for i in ids if (c,i) in rows)) for c in countries for ids in glance if any((c,i) in rows for i in ids)}
packed = {k for k,r in rows.items() if isinstance(r['v'], str) and r['v'].startswith(('[','{'))}
spreads = {'real_broad_money_yoy': ('broad_money_headline_yoy', 'cpi_yoy'),
           'real_m1_yoy': ('m1_yoy', 'cpi_yoy'), 'narrow_less_broad': ('m1_yoy', 'broad_money_headline_yoy'),
           'base_less_broad': ('monetary_base_yoy', 'broad_money_headline_yoy')}
ratios = {'broad_money_gdp_chg12m': 'broad_money_gdp', 'private_credit_gdp_chg12m': 'private_credit_stock_gdp',
          'monetary_base_gdp_chg12m': 'monetary_base_gdp'}


def equal(a, b):
    return math.isclose(a, b, abs_tol=5.001e-5, rel_tol=1e-10) if isinstance(a, (float, int)) and isinstance(b, (float, int)) else a == b


def months_ago(d, n):
    old = d - relativedelta(months=n)
    return (old + relativedelta(day=31)) if (d + timedelta(days=1)).day == 1 else old


def history(k):
    r, full = rows[k], raw[k]
    values = hist.get(k, {}).get('p', [])
    out = dict(history='no_public_series', checks_3m='', checks_pct=0, unit_display='', anomalies='')
    if not values:
        return out
    issues = []
    d, value = values[-1]
    if any(a[0] >= b[0] for a, b in zip(values,values[1:])):
        issues.append('chronology')
    if d != r['d'] or not equal(value, full.get('value')):
        issues.append('last_point')
    latest = date.fromisoformat(d)
    for years, published in r['pcts'].items():
        cutoff = months_ago(latest, 12*int(years)).isoformat()
        sample = [v for when, v in values if when > cutoff]
        rank = (sum(x <= value for x in sample) + sum(x < value for x in sample))*50 / len(sample)
        if abs(published - rank) > 0.00500001:
            issues.append('percentile_' + years)
        out['checks_pct'] += 1
    if r['chg'] is not None:
        cutoff = months_ago(latest, 3)
        if re.search(r'month|quarter', r['f'], re.I):
            candidates = [(d, v) for d, v in values if d[:7] == cutoff.isoformat()[:7]]
        else:
            candidates = [(d, v) for d, v in values if (cutoff - timedelta(days=7)).isoformat() <= d <= cutoff.isoformat()]
        out['checks_3m'] = 'checked'
        if not candidates:
            issues.append('missing_base')
        else:
            target, base = candidates[-1]
            sign = 'up' if value > base else ('down' if value < base else 'flat')
            if target != full['comparison_date'] or not equal(value-base, r['chg']) or sign != r['dir']:
                issues.append('change')
    out.update(history='checked', unit_display='same' if hist[k]['u'] == r['u'] else 'chart_label_differs',
               anomalies='|'.join(issues))
    return out


def asof(c, i, d, by_month=False):
    observations = hist.get((c,i), {}).get('p', [])
    matches = [(when, value) for when,value in observations if (when[:7] == d[:7] if by_month else when <= d)]
    if matches:
        return matches[-1]
    r = raw.get((c,i), {})
    key = r.get('observation_date')
    if key and (key[:7] == d[:7] if by_month else key == d):
        return key, r['value']
    raise LookupError('missing input')


def reprice_core(c, d):
    values = hist[c,'core_cpi_mom']['p']
    obs = [(date.fromisoformat(when), v) for when,v in values if when <= d]
    adj = source_map[c + '/core_cpi_mom']['adjustment'].upper()
    gross = 1
    for stamp, raw_value in obs[-3:]:
        if not adj.startswith(('SA','SCA')):
            prior = [(t,v) for t,v in obs if stamp.year-5 <= t.year and t < stamp]
            same = [v for t,v in prior if t.month == stamp.month]
            if len(prior) < 48 or len(same) < 4:
                raise LookupError('incomplete seasonal panel')
            raw_value += mean(v for t,v in prior)-mean(same)
        gross *= 1 + raw_value/100
    if obs[-1][0].isoformat() != d or obs[-3][0]+timedelta(days=75) < obs[-1][0]:
        raise LookupError('discontinuous')
    return 100*(gross**4-1)


def derived(k):
    c,i = k
    row = raw[k]
    d = row.get('observation_date')
    if not d:
        return 'not_displayed', ''
    date2 = ''
    try:
        if i in ('spread_10y_ust','spread_10y_bund'):
            main = raw[c,'yield_10y']
            if main['frequency'].lower().startswith('monthly'):
                return 'monthly_private_benchmark', ''
            ref = raw[('United States' if i.endswith('ust') else 'Germany'),'yield_10y']
            if ref['observation_date'] > d or main['observation_date'] != d:
                raise LookupError('older market history unavailable')
            date2 = ref['observation_date']
            calc = round(100*(main['value'] - ref['value']), 2)
        elif i == 'curve_2s10s':
            slope = raw.get((c, 'slope_2s10s'), {})
            short, long = raw.get((c,'yield_2y'),{}), raw.get((c,'yield_10y'),{})
            if short.get('observation_date') == long.get('observation_date') == d and short.get('frequency') == long.get('frequency'):
                calc = round(100*(long['value']-short['value']), 2)
            elif slope.get('observation_date') == d:
                return ('matched_publisher_slope' if equal(round(slope['value'],2), row['value']) else 'check_slope'), ''
            else:
                raise LookupError('not matched')
        elif i in ('real_policy_rate','y2_less_policy'):
            owner = c if (c,'policy_rate') in raw else 'Euro area'
            date2, pol = asof(owner, 'policy_rate', d)
            if i == 'real_policy_rate':
                _, inflation = asof(c, 'cpi_yoy' if 'headline' in row['unit'] else 'core_cpi_yoy', d)
                calc = round(pol-inflation, 4)
            else:
                _, y2 = asof(c, 'yield_2y', d)
                calc = round((y2-pol)*100, 2)
        elif i == 'core_cpi_3m_ann':
            calc = round(reprice_core(c,d),4)
        elif i in spreads:
            left, right = spreads[i]
            calc = asof(c,left,d,True)[1]-asof(c,right,d,True)[1]
        elif i in ratios:
            prev = months_ago(date.fromisoformat(d),12).isoformat()
            calc = asof(c,ratios[i],d,True)[1]-asof(c,ratios[i],prev,True)[1]
        else:
            return 'internal_inputs', ''
        return ('derived_match' if equal(calc,row['value']) else 'derived_difference'), date2
    except LookupError:
        return 'missing_leg', date2


def classify(k):
    c,i = k
    r = rows[k]
    code = '/'.join(k)
    mapped = source_map.get(code,{})
    tail = source_map.get(code + '__pub',{}) if r['sj'] else {}
    origin = urlsplit((tail or mapped).get('url','')).hostname or ''
    check = source_checks.get(code + '__pub' if tail else code, {})
    notice = notices.get(code,{})
    result = dict(endpoint=origin, basis='', source_date='', source_status='', benchmark_date='',
                  notice_period=notice.get('latest'), notice_check=notice.get('comparison'))
    if i == 'policy_rate' and c in policies:
        receipt = policies[c]
        assert receipt['observation'] == r['d']
        result.update(basis='decision', source_date=receipt['decision'], source_status='match_value'
                      if float(receipt['official_minus_published_bp']) == 0 else 'wrong_value')
    elif code in annex:
        result.update(basis='publisher',source_date=annex[code]['latest'], source_status=annex[code]['comparison'])
    elif code in alternatives:
        alt = alternatives[code]
        result.update(basis='intermediary' if alt['source']=='OECD FINMARK' else 'publisher',
                      source_date=alt['latest'], source_status=alt['comparison'])
    elif code in daily:
        rec = daily[code]
        result.update(basis='publisher',source_date=rec['latest'],
                      source_status='feed_newer' if rec['newer']=='True' else 'match' if rec['published_match']=='True' else 'different')
    elif r['ag'] == 'Desk calculation':
        result.update(basis='desk')
    elif r['st'] == 'calendar':
        result.update(basis='calendar', source_status='scheduled_local_or_sgt')
    elif check:
        role = 'intermediary' if (origin in ('sdmx.oecd.org','fred.stlouisfed.org')
                                 or i in ('rates_curve_policy_rate','last_rate_change')) else 'publisher'
        result.update(basis=role, source_date=check['latest'], source_status=check['comparison'])
    else:
        result.update(basis='mapped' if not tail else 'spliced', source_status='source_blocked')
    if r['ag'] == 'Desk calculation':
        status, second = derived(k)
        if code in legs:
            assert legs[code]['observation']==r['d']
            status = legs[code]['result']
        result.update(benchmark_date=second)
        if not result['source_status']:
            result['source_status'] = status
        result['formula'] = status
    else:
        result['formula'] = ''
    return result


def audit():
    result = []
    for k,r in sorted(rows.items()):
        c,i = k
        src = raw[k]
        age = (fetch_time - datetime.fromisoformat(src['last_success_utc'])).days if src.get('last_success_utc') else None
        rec = dict(country=c, indicator=i, block=r['b'], shown=int(i not in hidden), observation=r['d'], frequency=r['f'],
                   state=r['st'], days_since_success=age if r['st']=='retained' else '', tile=int(k in tiles),
                   packed=int(k in packed), lag_sessions=r.get('lag_sessions'), session=r.get('session_status'),
                   calendar_due=r.get('lag',''), unit=r['u'])
        rec.update(classify(k), **history(k))
        if isinstance(src.get('value'), (float,int)):
            v = src['value']
            if r['v'] != round(v,4 if abs(v)<10 else 2):
                rec['anomalies'] += '|rounding'
            rec['comparison'] = ('3m' if r['chg'] is not None else 'percentile' if r.get('pcts') else
                                 'transformed' if re.search('y/y|q/q|m/m|mom|yoy|change|less|growth|spread|3m ann|4 w',r['u'],re.I)
                                 else 'inspect')
        else:
            rec['comparison'] = ''
        if r['st'] not in ('calendar','unavailable') and r['d'] and r['age'] != (day-date.fromisoformat(r['d'])).days:
            rec['anomalies'] += '|age'
        result.append(rec)
    return result


if __name__ == '__main__':
    records = audit()
    write('ledger.csv', records)
    visible = [r for r in records if r['shown']]
    print('rows, visible, countries', len(records), len(visible), len(countries))
    for field in ('state','basis','source_status','formula','history','unit_display','anomalies','comparison'):
        print(field, dict(Counter(r[field] for r in visible)))
    print('3m checks', sum(bool(r['checks_3m']) for r in visible),
          'percentile checks',sum(r['checks_pct'] for r in visible))
    for r in visible:
        if r['anomalies'] or r['formula'] in ('derived_difference','check_slope'):
            print(r['country'], r['indicator'], r['anomalies'], r['formula'])
