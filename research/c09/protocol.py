"""Bind the C09 design to public C08 bytes without scoring a lead."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = Path(os.environ.get('C09_WORK', REPO.parent / 'work')).resolve()
REF = WORK / 'research' / 'c08'
BASE = '7b0e103a6355dbc3bab1e98728c466082aa510b8'
V2 = 'a06e355e177b6b50634096ced34ae5e52911cdd0'
C08 = '8846f188b0bd13b90871bacee41f002330182bb3'
C01 = 'c6cfd84df28b3c2a50497035727c343dff599985'
SPEC = {
    'L1': ('PMI_USA', 'USA', 'macro', 'IP_USA', 'trough', 1),
    'L2': ('curve2', 'USA', 'equity10', 'SPX', 'stabilisation', 1),
    'L3': ('IP_USA', 'USA', 'fx', 'DXY', 'peak', -1),
}
BRIEFS = {
    BASE: ('astra_tasks/C09_confirm_top3_turning_point_leads.md',
           '2f4a663479391a4d985e6c4a3ad5fd96bdb4084329100e5ad2bfbfc2e82e7794'),
    V2: ('astra_tasks/C09_addendum_odds_map.md',
         'e9ecb5e1900e4d857700dff693c8d94bff72945d4c211cdf6a8d814e65a31bce'),
}
C08_FILES = (
    'definitions.md definitions_v2.md prior_research.csv manifest.json events/equity.csv '
    'events/fx.csv events/macro.csv events/policy.csv lead_calendar.csv.gz lead_coverage.csv '
    'macro_dates.csv.gz macro_map.csv phase_changes.csv.gz policy_moves.csv policy_coverage.csv '
    'market_map.csv markets_coverage.csv fx_coverage.csv classic_map.csv alt_map.csv '
    'C08_tables.zip grid_counts.csv joint_screen.csv shortlist.csv leads_for_pm.md '
    'panel.py leads.py turning.py stabilisation.py vintages.py pm.py screen.py policy.py '
    'snapshots.py positioning.py regimes.py markets.py macro_data.py macro_fetch.py '
    'fx_data.py joint_market.py freeze.py'
).split()
SAMPLES = {
    'L1': ['C08 all and strict', 'first-print ISM and same-vintage ALFRED IP trough',
           'before 1990 / 1990 onward', 'DEU JPN GBR KOR CHN BCICP, TWN PMI vs local IP',
           'US2Y and 10y minus 2y, 21/63/126 sessions'],
    'L2': ['C08 all and strict', '1953-04 to 1976-05 H.15 GS10 minus GS1, month end +7',
           'DEU JPN GBR CAN AUS local slope vs local equity10 stabilisation',
           'SP500TR and SPX change in 63-session RV, 21/63/126 sessions'],
    'L3': ['C08 all and strict', 'first-print ALFRED annual IP vs C08 DXY',
           'before 1990 / 1990 onward', 'JPN DEU/EUR GBR CAN AUS IP vs BIS broad nominal peak',
           'DXY, 21/63/126 sessions'],
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=REPO)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def save_new(name, values):
    with (HERE / name).open('x') as handle:
        json.dump(values, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write('\n')


def check_inputs():
    for rev, (path, expected) in BRIEFS.items():
        if sha256(git('show', rev + ':' + path)).hexdigest() != expected:
            raise ValueError(path)
    for file in C08_FILES:
        if (REF / file).read_bytes() != git('show', C08 + ':research/c08/' + file):
            raise ValueError(file)


def baseline():
    check_inputs()
    with zipfile.ZipFile(REF / 'C08_tables.zip') as z:
        body = z.read('turning_point_table.csv')
    keys = ('series', 'economy', 'family', 'instrument', 'event', 'period', 'direction')
    grid = sorted(tuple(r[k] for k in keys) for r in csv.DictReader(io.StringIO(body.decode())))
    assert len(grid) == len(set(grid)) == 14840 and len(set(k[:5] for k in grid)) == 3710
    leads = {}
    for lead, (series, iso, family, target, event, side) in SPEC.items():
        filename = 'events/' + ('equity' if family == 'equity10' else family) + '.csv'
        lines = (REF / filename).read_bytes().splitlines()
        prefix = (','.join((iso, family, target, event)) + ',').encode()
        subset = b'\n'.join([lines[0]] + [x for x in lines[1:] if x.startswith(prefix)]) + b'\n'
        assert len(subset.splitlines()) > 1
        leads[lead] = dict(series=series, economy=iso, family=family, instrument=target, event=event,
            calendar=filename, calendar_sha256=digest(REF / filename),
            event_rows_sha256=sha256(subset).hexdigest(), sign=side, window_days=[30, 270],
            rule='C08 ledger. MA3 at t-2 strict ' + ('minimum' if side == 1 else 'maximum') +
                 ' against t-4,t-3,t-1,t. Latest release of seven months. Seven reports required.',
            outcome='One hit at earliest eligible date per connected 270-day/shared-release episode',
            comparator='Exact month and prior-day source-phase control mean, C08 pools without replacement',
            samples=SAMPLES[lead], transfer_gate='early US' if lead == 'L2' else 'pooled countries')
    return dict(cut='2026-12-16', task_commit=BASE, task_sha256=BRIEFS[BASE][1],
                c08_commit=C08, c01_commit=C01, c08_sha256={k:digest(REF / k) for k in C08_FILES},
                c01_prior_sha256=sha256(git('show', C01 + ':research/c01/prior_research.csv')).hexdigest(),
                prior_extension_sha256=digest(HERE / 'prior_research.csv'),
                definitions_sha256=digest(HERE / 'definitions.md'), primaries=leads,
                c08_grid_sha256=sha256((''.join('|'.join(row)+'\n' for row in grid)).encode()).hexdigest(),
                c08_turn_rows=len(grid), c08_candidates=3710, c08_original_trials=87291,
                c08_including_joint=1121205, shift_draws=1000, joint_episode_bootstrap=2000,
                seed='20261217|C09', joint_statistic='sum of three original ranking scores')


def partition():
    with (REF / 'market_map.csv').open() as source:
        codes = sorted(r['economy'] for r in csv.DictReader(source) if r['economy'] != 'USA')
    groups = {}
    for iso in codes:
        b = sha256(('C09|' + iso).encode()).digest()[0]
        groups[iso] = dict(first_byte=b, sample='HOLDOUT' if b % 2 else 'DISCOVERY')
    return dict(economies=groups, us_discovery_from={'rates_and_curves':'1976-01-01',
                'other_including_IP_PMI':'1970-01-01'}, earlier_US='HOLDOUT',
                assignment='SHA-256 of C09|ISO3, first byte even discovery, odd holdout',
                cut='2026-12-16', max_shortlist=20, draws=1000, stepdown_draws=2000,
                protocol_sha256={k:digest(HERE / k) for k in ['definitions.md', 'definitions_v2.md']},
                input_map_sha256=digest(REF / 'market_map.csv'))


def receipt(name, files):
    commit = git('rev-parse', 'HEAD').decode().strip()
    for file in files:
        if (HERE / file).read_bytes() != git('show', commit + ':research/c09/' + file):
            raise ValueError(file + ' differs from committed design')
    values = dict(commit=commit, utc=stamp(), committed_utc=git('show', '-s', '--format=%ct', commit).decode().strip(),
                  sha256={k:digest(HERE / k) for k in files})
    values['committed_utc'] = datetime.fromtimestamp(int(values['committed_utc']), timezone.utc).isoformat()
    save_new(name, values)
    print(commit, values['utc'], name)


def verify():
    if baseline() != json.loads((HERE / 'manifest.json').read_text()):
        raise ValueError('Baseline mismatch')
    if partition() != json.loads((HERE / 'manifest_b.json').read_text()):
        raise ValueError('Partition mismatch')
    for file in ['analysis_start.json', 'analysis_start_v2.json']:
        info = json.loads((HERE / file).read_text())
        for name, expected in info['sha256'].items():
            if digest(HERE / name) != expected:
                raise ValueError('Frozen file changed: ' + name)
            data = git('show', info['commit'] + ':research/c09/' + name)
            if sha256(data).hexdigest() != expected:
                raise ValueError('Wrong freeze revision: ' + name)


if __name__ == '__main__':
    task = argparse.ArgumentParser(description=__doc__)
    task.add_argument('action', choices=['seal', 'record', 'seal-v2', 'record-v2', 'verify'])
    action = task.parse_args().action
    if action == 'seal':
        save_new('manifest.json', baseline())
    elif action == 'record':
        receipt('analysis_start.json', ['definitions.md', 'manifest.json', 'prior_research.csv'])
    elif action == 'seal-v2':
        save_new('manifest_b.json', partition())
        save_new('manifest_v2.json', dict(addendum_commit=V2, addendum_sha256=BRIEFS[V2][1],
            sealed_utc=stamp(), definitions_sha256=digest(HERE / 'definitions_v2.md'),
            original_sha256=digest(HERE / 'manifest.json'), partition_sha256=digest(HERE / 'manifest_b.json')))
    elif action == 'record-v2':
        receipt('analysis_start_v2.json', ['definitions_v2.md', 'manifest_b.json', 'manifest_v2.json'])
    else:
        verify()
        print('Both protocols and allocation verified')
