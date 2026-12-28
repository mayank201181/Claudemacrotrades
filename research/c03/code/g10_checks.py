"""Optional G10 event audit. Nothing here changes outcomes or survey selection."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import requests

from g10_events import SWITCH, dates
from g10_official import HERE, digest, ensure, iso, load_csv, ons_table, write_csv


NZ_URL = ('https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/'
          'NZL.Q.CP+UNEMP...201610+201611+201612+202004+202005'
          '?format=csvfile&startPeriod=2016-Q2&endPeriod=2020-Q1')


def nz_editions(base, records, offline):
    """Verify only the two NZ conflicts against the earliest relevant OECD editions."""
    path = base / 'oecd/nzq.csv'
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        reply = requests.get(NZ_URL, timeout=45, allow_redirects=False)
        ensure(reply.status_code == 200, f'NZ archive HTTP {reply.status_code}')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(reply.content)
    receipt = dict(file='oecd/nzq.csv', url=NZ_URL, sha256=digest(path),
                   retrieved_utc=iso(datetime.fromtimestamp(path.stat().st_mtime, UTC)))
    write_csv(base / 'nz_archive_source.csv', [receipt], list(receipt))
    cells = {}
    for r in load_csv(path):
        expected_units = {'CP': 'IX', 'UNEMP': 'PT_LF'}
        ensure(r['REF_AREA'] == 'NZL' and r['FREQ'] == 'Q'
               and r['UNIT_MEASURE'] == expected_units[r['MEASURE']], 'OECD series')
        key = r['MEASURE'], r['EDITION'], r['TIME_PERIOD']
        ensure(key not in cells, f'Duplicate OECD cell {key}')
        cells[key] = Decimal(r['OBS_VALUE'])
    prior, current = (cells['CP', '201611', q] for q in ('2016-Q2', '2016-Q3'))
    unemployment = cells['UNEMP', '202005', '2020-Q1']
    ensure((prior, current, unemployment) == tuple(map(Decimal, ['108.46', '108.82', '4.2'])),
           'OECD archived values changed')
    ensure(('CP', '201610', '2016-Q3') not in cells and ('UNEMP', '202004', '2020-Q1') not in cells,
           'An earlier OECD edition is now available')
    pct = (100 * (current / prior - 1)).quantize(Decimal('.1'), rounding=ROUND_HALF_UP)
    ensure(pct == Decimal(records['NZ_CPI', '2016-10-18']['actual']), 'NZ Q3 CPI')
    ensure(unemployment == Decimal(records['NZ_UNEMP', '2020-05-06']['actual']), 'NZ Q1 unemployment')


def audit(cache, offline):
    base = cache / 'g10'
    records = dates(load_csv(cache / 'g10_events.csv'))
    nz_editions(base, records, offline)
    checks = [{'check': 'nz_early_edition_matches', 'n': 2}]
    docs = {x['file']: x['sha256'] for x in load_csv(HERE / 'g10_documents.csv')}
    for source in ['agencies/ons-mm23.csv.gz', 'agencies/ons-lms.csv.gz']:
        path = base / source
        ensure(digest(path) == docs[source], f'Changed ONS file {source}')
        _, table = ons_table(path)
        for code, col in table.items():
            event, lag = {'D7G7': ('GB_CPI', 1), 'D7NN': ('GB_SERVICES', 1),
                          'KAI9': ('GB_PAY', 2), 'MGSX': ('GB_UNEMP', 3)}[code]
            compared = differs = missing = 0
            for (key, day), r in records.items():
                if key != event or not r['actual']:
                    continue
                t = datetime.fromisoformat(day)
                year, month = divmod(t.year * 12 + t.month - 1 - lag, 12)
                month_label = datetime(year, month + 1, 1).strftime('%Y %b').upper()
                if month_label not in col:
                    missing += 1
                    continue
                compared += 1
                differs += Decimal(r['actual']) != Decimal(col[month_label])
            checks.extend([{'check': code + '_snapshot_cells_checked', 'n': compared},
                           {'check': code + '_snapshot_differences', 'n': differs},
                           {'check': code + '_snapshot_missing', 'n': missing}])
            if code in ('D7G7', 'D7NN'):
                ensure(differs + missing == 0, f'Unexpected UK CPI discrepancy {code}')
    kinds = Counter(r['archive_status'] for r in records.values())
    ensure(kinds['target_switch'] == len(SWITCH), 'Target transition coverage')
    for key, r in records.items():
        if key in SWITCH or r['unscheduled'] == '1' or r['archive_status'] == 'no_rate_target':
            ensure(not r['consensus'], f'No comparable decision-specific poll {key}')
    checks.extend({'check': f'archive_{kind}', 'n': n} for kind, n in sorted(kinds.items()))
    write_csv(base / 'evidence_checks.csv', checks, ['check', 'n'])
    print(f'{len(checks)} G10 evidence counts under {base}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    audit(args.cache, args.offline)
