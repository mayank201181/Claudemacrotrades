"""Commit-bound discovery receipts. This script cannot run a holdout."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
from hashlib import sha256

import pandas as pd

from protocol import HERE, WORK, verify, digest, git, receipt, stamp
from grid import verify_grid
from surface import CHOICES, N_B

PROOF='shortlist_receipt.json'
LIST='shortlist.csv'
HASH='shortlist.sha256'
EVIDENCE='discovery_receipt.json'


def inputs():
    fixed=['grid_receipt.json','grid.json','corrections_b.json','global_audit.json',
           'projection_audit.json','null_top3_b.csv','bootstrap_max_b.csv','sweep_log.csv',
           'shortlist_selection.json','archive.csv','distributions.csv','surface.csv',
           'anchor_neighbours.csv','discovery_clocks.csv.gz','common_clocks.csv.gz',
           'event_masks.csv.gz','market_signs.csv.gz','state_clocks.csv.gz',
           'run_grid.cpp','c09_core.hpp','stepdown.cpp','build_sweep.py','panels_b.py',
           'sweep_run.py','corrections.py','surface.py','detail.py','archive.py',
           'audit_cells.csv','replication_b.csv','redteam_b.csv',
           'replay_full_agreement.csv','replay_full_precision.csv','replay_full_mc.csv']
    table=pd.read_csv(HERE/'archive.csv')
    assert table.rows.iloc[0]==table.rows.iloc[1:].sum()==N_B
    return sorted(set(fixed+table.file.tolist()))


def prove(name):
    x=json.loads((HERE/name).read_text())
    base=x['commit']
    for file,expected in x['sha256'].items():
        if digest(HERE/file)!=expected or sha256(git('show',base+':research/c09/'+file)).hexdigest()!=expected:
            raise ValueError('Changed commitment '+file)
    return x


def check_ids(path):
    x=pd.read_csv(path)
    assert 1<=len(x)<=20 and x.cell.is_unique and x.id.is_unique
    assert x.utility.is_monotonic_decreasing and x.discovery_rank.tolist()==list(range(1,len(x)+1))
    assert (x.lift_pp>0).all() and (x.n_episodes>=10).all() and (x.multiyear>=5).all()
    assert x.id.tolist()==[f'Q{i+1:02d}' for i in range(len(x))]
    review=pd.read_csv(HERE/'redteam_b.csv')
    assert review.cell.tolist()==x.cell.tolist()
    return x


def prepare():
    verify_grid()
    if (WORK/'holdout.lock').exists():
        raise ValueError('The opening already exists')
    check_ids(CHOICES)
    for member in inputs():
        assert (HERE/member).is_file()
    log=pd.read_csv(HERE/'sweep_log.csv')
    assert len(log)==16 and log.cells.sum()==log.cumulative_cells.iloc[-1]==N_B
    for r in pd.read_csv(HERE/'archive.csv').itertuples():
        assert digest(HERE/r.file)==r.sha256
    with (HERE/LIST).open('xb') as out:
        out.write(CHOICES.read_bytes())
    sha=digest(HERE/LIST)
    with (HERE/HASH).open('x') as out:
        out.write(sha+'  '+LIST+'\n')
    print(sha,stamp(),flush=True)


def log_commit():
    receipt(EVIDENCE,inputs())
    receipt(PROOF,[LIST,HASH,'grid_receipt.json','shortlist_selection.json','corrections_b.json',
                   'archive.csv','sweep_log.csv','projection_audit.json'])


def confirm():
    if not __debug__:
        raise ValueError('Assertions disabled')
    verify()
    verify_grid()
    a=prove(PROOF)
    b=prove(EVIDENCE)
    assert set(inputs())==set(b['sha256'])
    assert a['commit']==b['commit'] and pd.Timestamp(a['utc'])>=pd.Timestamp(b['utc'])
    assert a['sha256'][LIST]==(HERE/HASH).read_text().split()[0]
    assert pd.Timestamp(a['utc'])>=pd.Timestamp(json.loads((HERE/'grid_receipt.json').read_text())['utc'])
    check_ids(HERE/LIST)
    return a


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','receipt','verify'])
    task=p.parse_args().action
    if task=='prepare':
        prepare()
    elif task=='receipt':
        log_commit()
    else:
        print(confirm()['commit'])
