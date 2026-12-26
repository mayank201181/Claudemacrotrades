"""Price-free source receipts. Parse SDMX/CSV, Fed XML, JGB and workbook data independently.
A minority of heterogeneous readers use the exact production extractor and are labelled replay.
Run publishers.py --fetch first. Does not save any prices, levels or raw content in Git.
"""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from functools import lru_cache
import importlib
import io
import json
import math
import re
import sys
import unicodedata
from urllib.parse import urlsplit
import zipfile

from dateutil.relativedelta import relativedelta
from lxml import etree
import openpyxl
import requests

import publishers as pub
from publishers import ROOT, OUT, feeds

sys.path.insert(0, str(OUT.parent))
from snapshot import get

snap = get('countries', 'snapshot.json')
CEILING = snap['as_of']
series = snap['series']
trace = json.loads((pub.CACHE / 'trace.json').read_text())
rows = {r['country'] + '/' + r['indicator']: r for r in feeds.read_map()}


def no_network(*args, **kwargs):
    raise requests.RequestException('offline replay')


def write(name, records):
    with (OUT / name).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, list(records[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def monthly(day):
    return (date.fromisoformat(day[:7] + '-01') + relativedelta(day=31)).isoformat()


@lru_cache(maxsize=50000)
def period(code, start=False):
    if len(code) == 10:
        return date.fromisoformat(code).isoformat()
    if '-W' in code:
        return date.fromisocalendar(*map(int, code.split('-W')), 5).isoformat()
    if '-Q' in code:
        year, q = map(int, code.split('-Q'))
        d = date(year, 3 * q - (2 if start else 0), 1)
        return d.isoformat() if start else monthly(d.isoformat())
    return monthly(code.replace('-M', '-') if '-' in code else code + '-12')


def lagged(values, months, diff=False, week=False):
    by = {(d if week else d[:7]): v for d, v in sorted(values.items())}
    result = {}
    for d, v in values.items():
        prior = date.fromisoformat(d) - (timedelta(weeks=52) if week else relativedelta(months=months))
        base = by.get(prior.isoformat() if week else prior.isoformat()[:7])
        if base is not None and (diff or base):
            result[d] = v - base if diff else 100 * (v / base - 1)
    return result


def record(values, day, amount):
    if day in values and values[day] != amount:
        raise ValueError('duplicate')
    values[day] = amount


@lru_cache(maxsize=1)
def text_rows(body):
    return list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))


def sdmx(body, r, p):
    kind = p.get('kind')
    conditions = dict(p.get('keys') or p.get('where') or p.get('dimensions') or p.get('filter') or {})
    if r['module'] == 'crosscountry':
        conditions.update(REF_AREA=p['area'], FREQ=p['freq'])
    if kind == 'turn':
        conditions.update(DER_REP_CTY=p['country'], UNIT_MULT='6')
    if kind == 'oecdmoney':
        conditions.update(REF_AREA=p['iso'], MEASURE=p['code'])
    if kind == 'ecbfx':
        us = {e['TIME_PERIOD']: float(e['OBS_VALUE']) for e in text_rows(body)
              if e['CURRENCY'] == 'USD' and e['OBS_VALUE']}
        if p['currency'] == 'EUR':
            return {day: 1 / x for day, x in us.items()}
        return {e['TIME_PERIOD']: float(e['OBS_VALUE']) / us[e['TIME_PERIOD']] for e in text_rows(body)
                if e['CURRENCY'] == p['currency'] and e['TIME_PERIOD'] in us and e['OBS_VALUE']}
    values, components = {}, defaultdict(dict)
    for item in text_rows(body):
        if any(item.get(k) != v for k, v in conditions.items()):
            continue
        if not item.get('OBS_VALUE') or item.get('OBS_STATUS') in ('L', 'M'):
            continue
        v = float(item['OBS_VALUE'])
        if not math.isfinite(v):
            continue
        day = item['TIME_PERIOD']
        d = day + '-04-30' if kind == 'turn' else period(day, kind == 'ecb_bls')
        if p.get('natural_unit') or p.get('scale_oecd'):
            v *= 10 ** int(item['UNIT_MULT'] or 0)
        if p.get('unit_multiplier') is not None:
            assert int(item['UNIT_MULT']) == p['unit_multiplier']
        if kind == 'ecb_weekly':
            if item['BS_ITEM'] in p['items']:
                components[d][item['BS_ITEM']] = v
        else:
            record(values, d, v)
    if kind == 'ecb_weekly':
        values = {day: sum(items.values()) / p.get('divisor', 1) for day, items in components.items()
                  if set(items) == set(p['items'])}
    if kind in ('yoy', 'oecdmoney') or p.get('transform') == 'growth_12m':
        values = lagged(values, 12)
    elif p.get('growth_months') or p.get('difference') or p.get('change_months'):
        values = lagged(values, p.get('step_months') or p.get('growth_months') or p.get('change_months'),
                        bool(p.get('difference')))
    if r['indicator'] == 'last_rate_change':
        ordered = sorted(values.items())
        return {day: day for (_, a), (day, b) in zip(ordered, ordered[1:]) if a != b}
    return values


@lru_cache(maxsize=2)
def xls(body, sheet):
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    ws = wb[sheet]
    if ws.max_row == 1:
        ws.reset_dimensions()
    data = list(ws.values)
    wb.close()
    return data


def workbook(body, r, p):
    if p.get('prefix'):
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            item, = [x for x in z.namelist() if x.startswith(p['prefix']) and x.endswith('.xlsx')]
            vals = xls(z.read(item), '4. spot curve')
        index = next(row.index(p['maturity']) for row in vals if row[0] == 'years:')
    else:
        vals = xls(body, p.get('sheet', 'Data'))
        sid = p.get('series', 'Value of purchases')
        index = next(line.index(sid) for line in vals[:20] if sid in line)
    out = {}
    for row in vals:
        if not row or not isinstance(row[index], (float, int)):
            continue
        stamp = row[0]
        if isinstance(stamp, (int, float)):
            stamp = openpyxl.utils.datetime.from_excel(stamp)
        if isinstance(stamp, (date, datetime)):
            day = stamp.isoformat()[:10]
            if r['frequency'].lower() == 'monthly':
                day = monthly(day)
            out[day] = row[index]
    if p.get('mode') == 'growth_52w' or r['module'] == 'a46_rba_levels':
        return lagged(out, 12, week=p.get('mode') == 'growth_52w')
    return out


@lru_cache(maxsize=3)
def fed_data(body):
    data = {}
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        member, = [n for n in z.namelist() if n.endswith('_data.xml')]
        with z.open(member) as stream:
            for _, x in etree.iterparse(stream, tag='{*}Series'):
                code = x.get('SERIES_NAME')
                records = {period(o.get('TIME_PERIOD')): float(o.get('OBS_VALUE')) for o in x
                           if o.get('TIME_PERIOD') and re.fullmatch(r'-?\d+(?:\.\d+)?', o.get('OBS_VALUE') or '')}
                if records:
                    data[code] = records
                x.clear()
    return data


def independent(body, r, p):
    kind = p.get('kind')
    if kind == 'spread':
        a, b = [independent(body, r, p[name]) for name in ('long', 'short')]
        return {d: 100 * (a[d] - b[d]) for d in a.keys() & b.keys()}
    if (kind in ('ecb', 'ecbfx', 'ecb_bls', 'turn', 'sdmx', 'oecdmoney', 'ecb_weekly') or
            r['module'] in ('bis_credit', 'crosscountry', 'detail_micro', 'a46_bis_monthly')):
        return sdmx(body, r, p)
    if kind == 'jgb':
        it = csv.reader(io.StringIO(body.decode('cp932')))
        next(it)
        col = next(it).index(p['col'])
        out = {}
        for item in it:
            if len(item) <= col or not re.fullmatch(r'-?\d+(?:\.\d+)?', item[col]):
                continue
            year, month, day = map(int, item[0][1:].split('.'))
            year += {'R': 2018, 'H': 1988, 'S': 1925}[item[0][0]]
            out[date(year, month, day).isoformat()] = float(item[col])
        return out
    if kind == 'twse':
        j = json.loads(body)
        x, = [item for item in j['data'] if 'Foreign Investors include' in item[0] and 'excluded' in item[0]]
        assert float(x[1].replace(',', '')) - float(x[2].replace(',', '')) == float(x[-1].replace(',', ''))
        return {datetime.strptime(j['date'], '%Y%m%d').date().isoformat(): float(x[-1].replace(',', ''))}
    if kind == 'jp':
        src = list(csv.reader(io.StringIO(unicodedata.normalize('NFKC', body.decode('cp932')))))
        header = next(line for line in src if any(p['group'] in x for x in line))
        idx = max(i for i, v in enumerate(header) if p['group'] in v)
        out = {}
        for item in src:
            columns = re.findall(r'\d+', item[0]) if item else []
            if len(columns) not in (5, 6) or len(columns[0]) != 4:
                continue
            y, m, d = map(int, columns[-3:]) if len(columns) == 6 else (int(columns[0]), *map(int, columns[-2:]))
            if len(columns) == 5 and int(columns[1]) > m:
                y += 1
            out[date(y, m, d).isoformat()] = float(item[idx+2].replace(',', ''))
        return out
    if kind == 'boe_base' or (kind == 'boe' and p.get('sid')):
        ids = [p['sid']] if p.get('sid') else ['RPWB55A', 'RPWB56A']
        return {datetime.strptime(x['DATE'], '%d %b %Y').date().isoformat(): sum(float(x[k]) for k in ids)
                for x in text_rows(body) if all(x.get(k) for k in ids)}
    if kind in ('bank_xlsx', 'rba', 'abwork') or (kind == 'boe' and 'prefix' in p):
        return workbook(body, r, p)
    if kind in ('frb_xml', 'frb_csv'):
        if kind == 'frb_xml':
            data = dict(fed_data(body)[p['code']])
        else:
            it = csv.reader(io.StringIO(body.decode('utf-8-sig')))
            k = next(x for x in it if x and x[0] == 'Time Period').index(p['code'])
            data = {monthly(x[0]): float(x[k]) / p.get('output_divisor', 1) for x in it
                    if len(x) > k and re.fullmatch(r'-?\d+(?:\.\d+)?', x[k])}
        if p.get('chain'):
            index = 100
            for d in sorted(data):
                index *= (1 + data[d] / 1200)
                data[d] = index
        if p.get('operation') in ('year_week', 'year'):
            data = lagged(data, 12, week=p['operation'] == 'year_week')
        return data
    return None


def read_mapped(r):
    """Resolve the same public URLs. Force every unsupported auxiliary call offline."""
    k = feeds.spec(r)
    body, meta = pub.fetch(k)
    mod = importlib.import_module(r['module'])
    for flag in ('discover', 'discover_second'):
        if not r.get(flag) or meta.get('error'):
            break
        dest = getattr(mod, flag)(body, r)
        k = ('GET', dest, json.dumps(r.get('detail_headers') or r.get('headers') or {}, sort_keys=True), 'null')
        body, meta = pub.fetch(k)
    return body, meta


def check(code):
    r = rows[code]
    target = r['country'] + '/' + (r['splice_into'] or r['indicator'])
    old = series.get(target, {})
    info = dict(key=code, target=target, stage='mapped', host=urlsplit(r['url']).hostname, utc='',
                http='', digest='', method='', old=old.get('observation_date', ''), latest='',
                comparison='', old_match='', detail='')
    try:
        body, meta = read_mapped(r)
        info.update(http=meta.get('http'), utc=meta.get('fetch_utc'), digest=meta.get('sha256', '')[:16])
        if meta.get('error'):
            return dict(info, comparison='source_blocked', detail='secondary' if not meta.get('http') else 'HTTP')
        info['method'] = 'independent'
        values = independent(body, r, r['params'])
        if values is None:
            info['method'] = 'reader_replay'
            if r['params'].get('kind') == 'calendar':
                r['params']['as_of'] = CEILING
            values = dict(mod_parse(body, r))
        if r['module'] == 'a46_from_stock':
            values = lagged(values, 12, week='week' in r['frequency'].lower())
        values = {d: v for d, v in values.items() if d <= CEILING}
        if not values:
            return dict(info, comparison='unresolved', detail='no eligible observation')
        # Reapply the dashboard's level transform to the observations as dated by the source.
        unit = old.get('unit') or ''
        if '(from ' in unit and unit.startswith(('% y/y', '% change over 3 months')):
            if 'week' in r['frequency'].lower():
                values = lagged(values, 12, week=True)
            else:
                values = lagged(values, 3 if '3 months' in unit else 12)
        latest = max(values)
        d = old.get('observation_date')
        info.update(latest=latest)
        if not d:
            return dict(info, comparison='internal_input' if r['indicator'].startswith('a46_input_') else 'unpublished')
        if d in values:
            a, b = old['value'], values[d]
            same = math.isclose(a, b, abs_tol=.000051, rel_tol=1e-10) if isinstance(a, (float, int)) else a == b
            info['old_match'] = 'yes' if same else 'no'
        if latest == d:
            result = 'match' if info['old_match'] == 'yes' else 'different'
        else:
            result = 'feed_newer' if latest > d else 'feed_older'
        return dict(info, comparison=result)
    except Exception as exc:
        return dict(info, comparison='unresolved', detail=type(exc).__name__)


def mod_parse(body, r):
    return importlib.import_module(r['module']).parse(body, {**r, 'indicator': r.get('parser_indicator') or r['indicator']})


if __name__ == '__main__':
    requests.sessions.Session.send = no_network
    out = [check(code) for code in sorted(trace, key=lambda c: (rows[c]['url'], c))]
    write('feed_checks.csv', sorted(out, key=lambda x: x['key']))
    print(Counter((r['method'], r['comparison']) for r in out))
    print(Counter((rows[r['key']]['module'], r['detail']) for r in out if r['comparison'] == 'unresolved'))
