"""G10 release and rate-decision archives. No market data or scoring.

See g10_sources.md for vintage limits and the optional document replay.
The timestamped survey panel is built separately, after event-time validation.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from design import BANKS, C02, CUTOFF
from g10_official import HERE, ensure, iso, load_csv, obtain, write_csv

END = datetime.fromisoformat(CUTOFF)
SG = timezone(timedelta(hours=8))
TIMEZONE = {k: ZoneInfo(v) for k, v in dict(
    US='America/New_York', CA='America/Toronto', GB='Europe/London',
    JP='Asia/Tokyo', EA='Europe/Brussels', CH='Europe/Zurich',
    AU='Australia/Sydney', NZ='Pacific/Auckland', NO='Europe/Oslo',
    SE='Europe/Stockholm').items()}
# Explicit keys. No country inferred from a substring of an ambiguous title.
FF = {
    ('USD', 'CPI m/m'): 'US_CPI', ('USD', 'Core CPI m/m'): 'US_CORE_CPI',
    ('USD', 'Non-Farm Employment Change'): 'US_NFP',
    ('USD', 'Core PCE Price Index m/m'): 'US_CORE_PCE',
    ('USD', 'Retail Sales m/m'): 'US_RETAIL', ('USD', 'ISM Manufacturing PMI'): 'US_ISM',
    ('EUR', 'CPI Flash Estimate y/y'): 'EA_HICP',
    ('GBP', 'CPI y/y'): 'GB_CPI', ('GBP', 'Unemployment Rate'): 'GB_UNEMP',
    ('JPY', 'National Core CPI y/y'): 'JP_CPI', ('JPY', 'Tokyo Core CPI y/y'): 'JP_TOKYO_CPI',
    ('AUD', 'CPI y/y'): 'AU_CPI_M', ('AUD', 'Employment Change'): 'AU_EMP',
    ('AUD', 'Unemployment Rate'): 'AU_UNEMP', ('NZD', 'CPI q/q'): 'NZ_CPI',
    ('NZD', 'Unemployment Rate'): 'NZ_UNEMP', ('CAD', 'CPI m/m'): 'CA_CPI',
    ('CAD', 'Employment Change'): 'CA_EMP', ('USD', 'Federal Funds Rate'): 'US_FED',
    ('GBP', 'Official Bank Rate'): 'GB_BOE', ('EUR', 'Main Refinancing Rate'): 'EA_ECB',
    ('JPY', 'Overnight Call Rate'): 'JP_BOJ', ('JPY', 'BOJ Policy Rate'): 'JP_BOJ',
    ('AUD', 'Cash Rate'): 'AU_RBA', ('NZD', 'Official Cash Rate'): 'NZ_RBNZ',
    ('CAD', 'Overnight Rate'): 'CA_BOC', ('CHF', 'SNB Policy Rate'): 'CH_SNB',
    ('CHF', 'Libor Rate'): 'CH_SNB'
}
# Exact event-equivalent categories in the C02 extension. Dates in these
# Investing.com calendars use fixed UTC+8 including North American summer.
INV = {
    ('NOK', 'Interest Rate Decision'): 'NO_NORGES',
    ('SEK', 'Interest Rate Decision'): 'SE_RIKS',
    ('NZD', 'Unemployment Rate'): 'NZ_UNEMP',
    ('JPY', 'National Core CPI (YoY)'): 'JP_CPI', ('JPY', 'Tokyo Core CPI (YoY)'): 'JP_TOKYO_CPI',
    ('JPY', 'BoJ Interest Rate Decision'): 'JP_BOJ', ('CHF', 'SNB Interest Rate Decision'): 'CH_SNB',
    ('AUD', 'CPI (QoQ)'): 'AU_CPI_Q', ('CAD', 'Employment Change'): 'CA_EMP',
    ('AUD', 'Employment Change'): 'AU_EMP', ('AUD', 'Unemployment Rate'): 'AU_UNEMP',
    ('AUD', 'RBA Interest Rate Decision'): 'AU_RBA', ('NZD', 'CPI (QoQ)'): 'NZ_CPI',
    ('NZD', 'RBNZ Interest Rate Decision'): 'NZ_RBNZ', ('CAD', 'CPI (MoM)'): 'CA_CPI',
    ('CAD', 'BoC Interest Rate Decision'): 'CA_BOC', ('GBP', 'CPI (YoY)'): 'GB_CPI',
    ('GBP', 'Unemployment Rate'): 'GB_UNEMP', ('GBP', 'BoE Interest Rate Decision'): 'GB_BOE',
    ('EUR', 'ECB Interest Rate Decision'): 'EA_ECB',
    ('USD', 'CPI (MoM)'): 'US_CPI', ('USD', 'Core CPI (MoM)'): 'US_CORE_CPI',
    ('USD', 'Core PCE Price Index (MoM)'): 'US_CORE_PCE',
    ('USD', 'ISM Manufacturing PMI'): 'US_ISM', ('USD', 'Nonfarm Payrolls'): 'US_NFP',
    ('USD', 'Retail Sales (MoM)'): 'US_RETAIL', ('USD', 'Fed Interest Rate Decision'): 'US_FED',
}
WIRE = {
    'Japanese Core CPI Nationwide YoY': 'JP_CPI', 'Tokyo Core CPI YoY': 'JP_TOKYO_CPI',
    'Australian CPI QoQ': 'AU_CPI_Q', 'Norwegian Key Policy Rate': 'NO_NORGES',
    'Swedish Riksbank Rate': 'SE_RIKS', 'Canadian CPI MoM': 'CA_CPI',
}
UK = {'awe_whole_3m': 'GB_PAY', 'services_yoy': 'GB_SERVICES'}
# Conservatively withhold inherited calendar forecasts on emergency and
# brought-forward decisions, including months with several rate actions.
EMERGENCY = {
    'US_FED': {'2020-03-03', '2020-03-15'},
    'CA_BOC': {'2020-03-13', '2020-03-27'},
    'GB_BOE': {'2020-03-11', '2020-03-19'},
    'AU_RBA': {'2020-03-19'}, 'NZ_RBNZ': {'2020-03-16'},
    'CH_SNB': {'2011-08-03', '2014-12-18', '2015-01-15'},
    'NO_NORGES': {'2020-03-13', '2020-03-20'}, 'SE_RIKS': {'2015-03-18'},
    'JP_BOJ': {'2009-12-01', '2010-05-10', '2010-08-30', '2011-03-14',
               '2020-03-16', '2020-05-22'},
}
# These transitions mix old and new rate concepts in a single survey.
# Keep levels and original text, but never compare those unlike targets.
SWITCH = {('JP_BOJ', '2016-01-29'), ('JP_BOJ', '2024-03-19'), ('CH_SNB', '2019-06-13')}
DISPUTED_CLOCK = {
    ('US_ISM', '2015-08-03'), ('US_CORE_PCE', '2012-10-29'),
    ('GB_PAY', '2019-03-19'), ('GB_UNEMP', '2019-03-19'),
}
C02_HASH = {
    'monthly.csv': 'f825ca3eaa272906b1bd6aa0ba16a2149e32a6e65330ea7041a7bd7cf0f27783',
    'observations.csv': '394369dd1cb08d226484c835c1445b5f2e0d2473bde9a28e8f7a39039d31d42c',
    'sources.csv': 'f9e6f65c2ca94513f783fe7e3913ca20a0d61702134da7b9cf237982df738b0b',
}
C02_BASE = f'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/{C02}/research/c02/consensus/'
FIELDS = ('event', 'release_utc', 'actual', 'consensus', 'capture_utc', 'source', 'locator',
          'clock_basis', 'actual_basis', 'unscheduled', 'commit_utc', 'capture_basis',
          'archive_status', 'release_local_date', 'source_event_utc', 'actual_source',
          'actual_locator', 'calendar_evidence', 'calendar_file', 'calendar_locator',
          'raw_actual', 'raw_consensus', 'survey_source_utc')
WARM = datetime(2009, 1, 1, tzinfo=UTC)


def utc(value):
    stamp = datetime.fromisoformat(value)
    ensure(stamp.tzinfo is not None, f'No UTC offset in {value}')
    return stamp.astimezone(UTC)


def local_day(event, stamp):
    return stamp.astimezone(TIMEZONE[event[:2]]).date().isoformat()


def numeric(event, raw):
    if not raw or raw == '-':
        return ''
    unit = 'K' if event in {'US_NFP', 'AU_EMP', 'CA_EMP'} else '' if event == 'US_ISM' else '%'
    marker = '<?' if event in {'US_FED', 'CH_SNB', 'JP_BOJ'} else ''
    if unit == 'K' and re.fullmatch(r'[+-]?\d{1,3}(,\d{3})+(?:\.\d+)?K', raw):
        raw = raw.replace(',', '')
    m = re.fullmatch(marker + r'([+-]?\d+(?:\.\d+)?)' + unit, raw)
    ensure(m, f'Wrong units {event} {raw!r}')
    return format(Decimal(m[1]), 'f')


def prepare(cache, offline):
    """Read C02's archived quote selection, verifying only the underlying files used here."""
    uk = cache / 'research/c02/consensus'
    extra = cache / 'g10'
    raw = cache / 'raw'
    receipt = [obtain(uk, dict(file=name, url=C02_BASE + name, sha256=h), offline)
               for name, h in C02_HASH.items()]
    survey = [x for x in load_csv(uk / 'observations.csv') if x['target'] in UK and x['archive'] == '1']
    history = [x for x in load_csv(uk / 'monthly.csv') if x['target'] in UK]
    files = {x['file'] for x in survey} | {'gb_events.csv'}
    files |= {f'ff-year-{y}.csv' for y in range(2012, 2024)}
    files |= {f'calendar-{y}.csv' for y in range(2009, 2027)}
    candidates = load_csv(uk / 'sources.csv') + load_csv(HERE / 'asia_xau.csv')
    archive = {x['file']: x for x in candidates if x['file'] in files}
    ensure(set(archive) == files, 'Missing C02 or Investing.com pin')
    new_pins = load_csv(HERE / 'g10_pins.csv')
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipt.extend(pool.map(lambda pin: obtain(raw, pin, offline), archive.values()))
        receipt.extend(pool.map(lambda pin: obtain(extra, pin, offline), new_pins))
    cols = ['file', 'url', 'sha256', 'retrieved_utc']
    write_csv(extra / 'sources.csv', [{k: x[k] for k in cols} for x in receipt], cols)
    return archive, new_pins, survey, history


def row(event, stamp, actual, consensus, pin, locator, *, basis='calendar_first_proxy',
        capture='', status='retrospective', clock='archive', source_time=None):
    day = local_day(event, stamp)
    if event == 'GB_UNEMP' and '2023-10' <= day < '2024-02':
        basis = 'temporary_experimental_proxy'
    unscheduled = int(day in EMERGENCY.get(event, ()))
    if unscheduled:
        status = 'emergency_no_verified_poll'
    value = numeric(event, actual)
    quote = '' if unscheduled else numeric(event, consensus)
    cap = capture or pin['snapshot_utc']
    ensure(WARM <= stamp <= END, f'Clock bounds {event} {stamp}')
    ensure(utc(pin['commit_utc']) <= END, f'Source beyond cutoff {pin["file"]}')
    if quote:
        ensure(utc(cap) <= END and utc(cap).replace(microsecond=0) <= utc(pin['commit_utc']),
               f'Capture {pin["file"]}')
    return dict(event=event, release_utc=iso(stamp), actual=value, consensus=quote,
                capture_utc=cap if quote else '', source=pin['file'], locator=locator,
                clock_basis=clock, actual_basis=basis, unscheduled=unscheduled,
                commit_utc=pin['commit_utc'], capture_basis=pin['clock_basis'] if quote else '',
                archive_status=status, release_local_date=day,
                source_event_utc=iso(source_time or stamp),
                actual_source=pin['file'], actual_locator=locator,
                calendar_evidence='', calendar_file='', calendar_locator='',
                raw_actual=actual, raw_consensus=consensus,
                survey_source_utc=iso(source_time or stamp) if consensus else '')


def dates(rows):
    keyed = {}
    for r in rows:
        key = (r['event'], r['release_local_date'])
        ensure(key not in keyed, f'Duplicate event {key}')
        keyed[key] = r
    return keyed


def ff(raw, archive):
    file = 'gb_events.csv'
    with (raw / file).open(encoding='utf-8-sig', newline='') as f:
        for n, r in enumerate(csv.reader(f), 1):
            if r[0] < '2009':
                continue
            pair = (r[1], r[3])
            event = FF.get(pair)
            stamp = utc(r[0])
            if pair == ('AUD', 'CPI m/m') and r[0] < '2025-11':
                # Retrospective name. Every such record is independently matched
                # to CPI (QoQ) and the original FF q/q series where it exists.
                event = 'AU_CPI_Q'
            if pair == ('JPY', 'Monetary Policy Statement') and '2013-04-04' <= r[0] < '2016':
                yield row('JP_BOJ', stamp, '', '', archive[file], f'record {n}',
                          basis='monetary_base_no_target', status='no_rate_target')
                continue
            if not event or (event == 'JP_BOJ' and '2013-04-04' <= r[0] < '2016'):
                continue
            clock, source = 'archive', stamp
            if event in {'GB_CPI', 'GB_UNEMP'}:
                local = stamp.astimezone(TIMEZONE['GB'])
                if (local.hour, local.minute) == (7, 2):
                    stamp, clock = stamp.replace(minute=0), 'archive_c02_normalised'
            yield row(event, stamp, r[4], r[5], archive[file], f'record {n}',
                      clock=clock, source_time=source)


def latest_ff(path, pin):
    data = json.loads(path.read_bytes())
    ensure(data['updated_at'] == pin['snapshot_utc'], 'QuarkFX snapshot')
    for x in data['events']:
        event = FF.get((x['country'], x['title']))
        if not event or not x['actual']:
            continue
        stamp = utc(x['datetime'])
        ensure(x['timezone'] == 'UTC' and stamp.timestamp() == x['timestamp']
               and stamp < utc(data['updated_at']), 'QuarkFX clock')
        yield row(event, stamp, x['actual'], x['consensus'], pin, x['id'],
                  basis='weekly_calendar_proxy')


def investing(raw, archive):
    """Group on the local decision/release date. Keep duplicate monthly prints distinct."""
    groups = defaultdict(list)
    for year in range(2009, 2027):
        name = f'calendar-{year}.csv'
        with (raw / name).open(encoding='utf-8-sig', newline='') as f:
            for n, x in enumerate(csv.DictReader(f), 2):
                title = x['Event'].strip()
                if not x['Actual'] or not re.fullmatch(r'\d{2}:\d{2}', x['Time']):
                    continue
                match = re.fullmatch(r'(.*?)(?:\s+\(([A-Z][a-z]{2}|Q[1-4])\))?', title)
                event = INV.get((x['Cur.'], match[1]))
                if not event:
                    continue
                if event == 'AU_CPI_Q' and match[2] and not match[2].startswith('Q'):
                    continue
                if event in {'NO_NORGES', 'SE_RIKS'} and title != 'Interest Rate Decision':
                    continue  # first-of-month placeholders have a month tag
                stamp = datetime.fromisoformat(x['Date'] + 'T' + x['Time']).replace(tzinfo=SG)
                if stamp < WARM:
                    continue
                data = (stamp, x['Actual'], x['Forecast'], archive[name], f'record {n}')
                groups[event, local_day(event, stamp)].append(data)
    return groups


def fill_investing(rows, groups):
    for key, group in groups.items():
        event, day = key
        if len(group) != 1:
            continue
        stamp, a, q, pin, loc = group[0]
        if key not in rows:
            if event in {'NO_NORGES', 'SE_RIKS', 'JP_CPI', 'JP_TOKYO_CPI', 'NZ_UNEMP', 'AU_CPI_Q'}:
                rows[key] = row(event, stamp, a, q, pin, loc)
            continue
        existing = rows[key]
        if event in {'JP_BOJ', 'CH_SNB'} and not existing['consensus'] and existing['actual'] and q \
                and not existing['unscheduled']:
            ensure(Decimal(existing['actual']) == Decimal(numeric(event, a)), f'Bank conflict {key}')
            replace = row(event, stamp, a, q, pin, loc)
            # Vendor decision clocks can be rounded. Preserve FF's actual statement minute.
            for field in ('source', 'locator', 'consensus', 'capture_utc', 'capture_basis', 'commit_utc',
                          'raw_consensus', 'survey_source_utc'):
                existing[field] = replace[field]
        if key == ('CA_EMP', '2014-08-08'):
            # StatCan re-released July employment a week later. FF backfilled
            # the correction into the 8th. Never attach that correction to the 8th.
            amended, = groups[event, '2014-08-15']
            ensure(amended[1] == existing['raw_actual'] != a, 'Canada LFS revision')
            existing.update(actual_source=pin['file'], actual_locator=loc, actual=numeric(event, a),
                            actual_basis='calendar_before_correction', raw_actual=a)


def wires(path, pin):
    for n, x in enumerate(json.loads(path.read_bytes())):
        match = re.fullmatch(r'(.+?) Actual ([-+0-9.]+%) \(Forecast ([-+0-9.%]+), Previous .+\)',
                             x.get('headline') or '')
        if not match or match[1] not in WIRE:
            continue
        event = WIRE[match[1]]
        pub, captured = utc(x['published_at']), utc(x['fetched_at'])
        # Wire seconds are a dispatch time. Identify the preceding calendar
        # half-hour and admit only a dispatch within two minutes of that time.
        t = pub.replace(minute=pub.minute // 30 * 30, second=0, microsecond=0)
        ensure(t <= pub < t + timedelta(minutes=2) and pub <= captured, f'Wire lag {event} {pub}')
        yield row(event, t, match[2], match[3], pin, f'[{n}] {x["guid"]}',
                  basis='wire_print', capture=iso(captured), clock='wire_half_hour_proxy',
                  source_time=pub, status='post_release_wire')


def gb_archives(raw, archive, survey, history):
    """Check the C02 archive quotes and extract corresponding reported actuals.

    In particular do not inherit C02's later LMS estimate when its ex-bonus
    primary source has an ambiguous reference period. Use the exact alternative
    release record, including its actual, instead.
    """
    by_file = defaultdict(list)
    for x in survey:
        by_file[x['file']].append(x)
    quotes = {}
    for name, group in by_file.items():
        pin = archive[name]
        path = raw / name
        if name.endswith('.json'):
            data = json.loads(path.read_bytes())
        else:
            locators = {int(x['locator'].split()[1]) for x in group}
            with path.open(encoding='latin1' if name == 'rellis.csv' else 'utf-8-sig', newline='') as f:
                data = {i: r for i, r in enumerate(csv.DictReader(f), 2) if i in locators}
        for x in group:
            k, loc = x['kind'], x['locator']
            event = UK[x['target']]
            when = utc(x['release_utc'])
            basis = 'calendar_first_proxy'
            if k == 'tradingview':
                v = data['body']['result'][int(loc.split('[')[1][:-1])]
                ensure(v['title'] == x['event'] and v['unit'] == '%' and v['country'] == 'GB'
                       and utc(v['date']) == when, f'TradingView {name}')
                a = '' if v['actual'] is None else str(v['actual']) + '%'
                q = str(v['forecast']) + '%'
            elif k == 'wire':
                v = data[int(loc.split(']')[0][1:])]
                m = re.fullmatch(re.escape(x['event']) +
                                 r' Actual ([-+0-9.]+%) \(Forecast ([-+0-9.]+%), Previous .+\)', v['headline'])
                ensure(m and utc(v['fetched_at']) == utc(x['snapshot_utc'])
                       and when <= utc(v['published_at']) < when + timedelta(minutes=2), f'Wire {name}')
                a, q = m.groups()
                basis = 'wire_print'
            else:
                v = data[int(loc.split()[1])]
                if k == 'inv_history':
                    day = (v.get('Date') or v['DateTime'])[:10].replace('/', '-')
                    ensure(day == x['release_utc'][:10] and v['Event'].strip() == x['event']
                           and day != '2020-08-11', f'Investing pay {name}')
                    a, q = v['Actual'], v['Forecast']
                elif k == 'rellis':
                    ensure(v['event'] == 'Average Earnings excl. Bonus'
                           and v['date'] == x['release_utc'][:10] == '2020-08-11', 'Rellis pay')
                    a, q = v['actual'] + '%', v['consensus'] + '%'
                else:
                    ensure(k == 'gelonghui' and event == 'GB_SERVICES', f'Unexpected UK source {k}')
                    m = re.search(r'服务业CPI通胀年率.*?放缓至(\d+\.\d+%)，高于预期（共识：(\d+\.\d+%)', v['content'])
                    ensure(m, 'Reported services poll')
                    a, q = m.groups()
                    basis = 'news_print'
            ensure(Decimal(x['consensus']) == Decimal(numeric(event, q)), f'Unexpected C02 quote {loc}')
            key = (x['target'], x['month'])
            ensure(key not in quotes, f'Multiple C02 selections {key}')
            quotes[key] = row(event, when, a, q, pin, loc, capture=x['snapshot_utc'],
                              status=x['timing'], basis=basis, clock='archive_c02',
                              source_time=utc(x['published_utc']) if x['published_utc'] else None)
    for x in history:
        key = x['target'], x['month']
        event = UK[x['target']]
        if key in quotes:
            r = quotes.pop(key)
            ensure(r['release_utc'] == x['release_utc'] and x['archive_consensus'] == r['consensus'],
                   f'Changed UK selection {key}')
            if r['actual']:
                ensure(Decimal(r['actual']) == Decimal(x['actual']), f'C02 initial print mismatch {key}')
            else:
                ensure(event == 'GB_SERVICES', f'Potentially revised outcome {key}')
                r.update(actual=x['actual'], actual_basis='ons_d7nn_c02_snapshot',
                         actual_source='C02/monthly.csv', actual_locator='|'.join(key))
            yield r
        elif event == 'GB_SERVICES':
            # The ONS rate is observed in this backfile even before consistent
            # services surveys begin. Never substitute a Bank forecast.
            pin = dict(file='C02/monthly.csv', snapshot_utc='',
                       commit_utc='2026-12-14T17:42:44Z', clock_basis='')
            yield row(event, utc(x['release_utc']), x['actual'] + '%', '', pin, '|'.join(key),
                      basis='ons_d7nn_c02_snapshot', status='missing_poll', clock='archive_c02')
    ensure(not quotes, 'Unmapped UK survey records')


def evidence(rows):
    for ref in load_csv(HERE / 'g10_official.csv'):
        key = ref['event'], ref['release_local_date']
        r = rows[key]
        r.update(calendar_evidence=ref['evidence'], calendar_file=ref['file'],
                 calendar_locator=ref['locator'])
        if ref['reported_value']:
            ensure(Decimal(ref['reported_value']) == Decimal(r['actual']), f'Release value mismatch {key}')
            basis = 'bank_statement' if key[0] in {'AU_RBA', 'US_FED'} else (
                'archived_bank_release' if key[0] in BANKS else 'archived_agency_release')
            r.update(actual_basis=basis, actual_source=ref['file'], actual_locator=ref['locator'])
        if ref['release_utc']:
            ensure(abs(utc(r['release_utc']) - utc(ref['release_utc'])) <= timedelta(minutes=5),
                   f'Agency clock difference {key}')
            clock = 'official' if key[0] in {'US_FED', 'AU_RBA'} else 'archived_agency_time'
            if ref['evidence'].startswith('the_daily'):
                clock = 'archive_day_agency_rule'
            r.update(clock_basis=clock, release_utc=ref['release_utc'])
        elif key[0] in {'GB_BOE', 'EA_ECB'}:
            # ECB schedule changed on 21 July 2022. Keep the three early
            # BoE MPR announcements in 2020 and the two March emergencies.
            t = utc(r['release_utc']).astimezone(TIMEZONE[key[0][:2]])
            if r['unscheduled'] or key[1] in {'2020-05-07', '2020-08-06', '2020-11-05'}:
                r['clock_basis'] = 'archive_day_corroborated'
                continue
            hour, minute = (12, 0) if key[0] == 'GB_BOE' else (
                (13, 45) if key[1] < '2022-07-21' else (14, 15))
            schedule = t.replace(hour=hour, minute=minute)
            ensure(abs(t - schedule) <= timedelta(minutes=2), f'European bank clock {key}')
            r.update(clock_basis='archive_day_agency_rule', release_utc=iso(schedule))
        elif key[0] == 'US_FED':
            r['clock_basis'] = 'official_day_archive_time'
        else:
            r['clock_basis'] = 'archive_day_corroborated'


def secondary_bank_calendar(rows, path, pin):
    """Corroborate matching dates and rates using InterestRateDecision.com.

    No change of survey source. The calendar also contains estimated times
    and the ECB deposit rate. Never select a decision by that other rate.
    """
    codes = {'rbnz': 'NZ_RBNZ', 'boc': 'CA_BOC', 'snb': 'CH_SNB',
             'riksbank': 'SE_RIKS', 'norges': 'NO_NORGES'}
    for i, item in enumerate(load_csv(path), 2):
        event = codes.get(item['bank'])
        if not event or not item['rate']:
            continue
        t = utc(item['time_utc'])
        key = event, local_day(event, t)
        if key not in rows:
            continue
        r = rows[key]
        if r['calendar_file'] or Decimal(item['rate']) != Decimal(r['actual']):
            continue
        if key == ('SE_RIKS', '2026-08-20'):
            # A delayed, survey-free FJ dispatch. Retain its raw timestamp.
            ensure(not r['consensus'] and r['actual_basis'] == 'wire_print'
                   and timedelta(minutes=30) < utc(r['source_event_utc']) - t < timedelta(minutes=35),
                   'Swedish dispatch changed')
            r.update(release_utc=iso(t), clock_basis='secondary_calendar')
        exact = t == utc(r['release_utc'])
        r.update(calendar_evidence='secondary_date_time' if exact else 'secondary_date',
                 calendar_file=pin['file'], calendar_locator=f'record {i}')


def check_quarters(rows, raw, groups):
    relabelled = {k: r for k, r in rows.items() if k[0] == 'AU_CPI_Q' and r['source'] == 'gb_events.csv'}
    ensure(len(relabelled) == 68, 'Australian CPI archive changed')
    for key, r in relabelled.items():
        match, = groups[key]
        ensure(match[1] == r['raw_actual'], f'Quarterly CPI disagreement {key}')
    early = {}
    for year in range(2012, 2024):
        for x in load_csv(raw / f'ff-year-{year}.csv'):
            if x['Currency'] == 'AUD' and x['Event'] == 'CPI q/q':
                early[x['Date']] = x
    ensure(len(early) == 48, 'Old Australian q/q calendar coverage')
    for day, x in early.items():
        r = rows['AU_CPI_Q', day]
        ensure(x['Actual'] == r['raw_actual'] and x['Forecast'] == r['raw_consensus'],
               f'Informal monthly relabel {day}')


def crosscheck(rows, groups, base):
    """Keep conflicts visible and never select a consensus by its proximity to an actual."""
    report = []
    counts = Counter()
    for (event, day), r in rows.items():
        if not r['actual'] or r['actual_source'].startswith('calendar-') or day < '2012':
            continue
        pool = [v for v in groups[event, day] if abs(v[0] - utc(r['release_utc'])) < timedelta(hours=4)]
        if len(pool) != 1:
            continue
        stamp, a, q, pin, loc = pool[0]
        if not a or not q:
            continue
        actual_match = Decimal(r['actual']) == Decimal(numeric(event, a))
        quote_match = '' if not r['consensus'] else int(Decimal(r['consensus']) == Decimal(numeric(event, q)))
        counts['compared'] += 1
        counts['actual_agree'] += int(actual_match)
        if not actual_match or quote_match == 0:
            report.append(dict(event=event, day=day, actual=r['actual'], alternate_actual=a,
                               consensus=r['consensus'], alternate_consensus=q,
                               file=pin['file'], locator=loc))
    write_csv(base / 'calendar_differences.csv', report, [
        'event', 'day', 'actual', 'alternate_actual', 'consensus', 'alternate_consensus', 'file', 'locator'])
    return dict(counts)


def build(cache, offline):
    base, raw = cache / 'g10', cache / 'raw'
    archive, additions, surveys, history = prepare(cache, offline)
    rows = dates(ff(raw, archive))
    for pin in additions:
        path = base / pin['file']
        if pin['kind'] == 'ff_quark':
            for key, r in dates(latest_ff(path, pin)).items():
                rows.setdefault(key, r)
    groups = investing(raw, archive)
    fill_investing(rows, groups)
    for pin in additions:
        if pin['kind'] == 'fj':
            for key, r in dates(wires(base / pin['file'], pin)).items():
                rows.setdefault(key, r)
    rows.update(dates(gb_archives(raw, archive, surveys, history)))
    check_quarters(rows, raw, groups)
    evidence(rows)
    bank_pin, = [p for p in additions if p['kind'] == 'ird']
    secondary_bank_calendar(rows, base / bank_pin['file'], bank_pin)
    for key in DISPUTED_CLOCK:
        rows[key]['clock_basis'] = 'archive_time_conflict'
    for key in SWITCH:
        rows[key].update(archive_status='target_switch', consensus='')
    for k, r in rows.items():
        ensure(not r['unscheduled'] or not r['consensus'], f'Emergency poll {k}')
        ensure(not r['consensus'] or (r['capture_utc'] and r['actual']), f'Missing metadata {k}')
        if k[0] in BANKS:
            ensure(not r['actual'] or -2 <= Decimal(r['actual']) <= 10, f'Policy units {k}')
    print('Calendar comparison', crosscheck(rows, groups, base))
    return sorted(rows.values(), key=lambda r: (r['release_utc'], r['event']))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--offline', action='store_true')
    args = p.parse_args()
    records = build(args.cache, args.offline)
    write_csv(args.out, records, FIELDS)
    print(f'{len(records)} G10 observations, {sum(bool(r["consensus"]) for r in records)} quotes')
