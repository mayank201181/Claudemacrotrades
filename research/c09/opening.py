"""Single joint opening of A3, A4 and the B transfers. Refuse existing results or locks."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import os

import pandas as pd

from protocol import HERE, REPO, WORK, save_new, git, stamp, digest
from seal_questions import confirm
from validation_grid import run_broad
from validation_primary import primary
import transfer
import forward

LOCK=WORK/'holdout.lock'
CODE=['opening.py','transfer.py','forward.py','counterparts.py','validation_primary.py','validation_grid.cpp',
      'validation_grid.py','seal_questions.py','validation_plan.md','detail.py','panels_b.py']
FILES={
    'A3':['untouched.csv','crosscountry.csv'],
    'A4':['forward.csv'],
    'B_questions':['odds_comparisons.csv','transfer_markets.csv','odds_episodes.csv','odds_splits.csv',
                   'odds_moves.csv','failures.csv'],
    'B_projections':['holdout_surface.csv','projection_receipt.json'],
}


def guard():
    if not __debug__ or git('branch','--show-current').decode().strip()!='astra/c09-confirm-leads':
        raise ValueError('Require research branch and checks enabled')
    if LOCK.exists() or (WORK/'confirmation').exists():
        raise FileExistsError('A validation run was already reserved')
    planned=[f for v in FILES.values() for f in v]+['opening.json','opening_receipt.json']
    for name in planned:
        if (HERE/name).exists():
            raise FileExistsError(name)
    proof=confirm()
    rev=git('rev-parse','HEAD').decode().strip()
    for k in CODE:
        if digest(HERE/k)!=sha256(git('show',rev+':research/c09/'+k)).hexdigest():
            raise ValueError('Uncommitted opening code '+k)
    return dict(commit=proof['commit'],shortlist_sha256=proof['sha256']['shortlist.csv'],
                shortlist_recorded=proof['utc'],runner=rev,code={k:digest(HERE/k) for k in CODE},
                discovery_receipt=digest(HERE/'discovery_receipt.json'),
                questions=len(pd.read_csv(HERE/'shortlist.csv')),utc=stamp())


def run():
    info=guard()
    if pd.Timestamp(info['utc'])<=pd.Timestamp(info['shortlist_recorded']):
        raise ValueError('Opening must follow the recorded lock')
    LOCK.parent.mkdir(exist_ok=True,parents=True)
    with LOCK.open('x') as f:
        json.dump(info,f,indent=2,sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    save_new('opening.json',info)
    print(stamp(),'Opening reserved',info['shortlist_sha256'],flush=True)
    log={}
    for key,action in [('A3',lambda:transfer.main(LOCK)),('A4',forward.run),
                       ('B_questions',primary),('B_projections',run_broad)]:
        start=stamp()
        action()
        out={f:digest(HERE/f) for f in FILES[key]}
        assert all((HERE/f).stat().st_size>0 for f in FILES[key])
        log[key]=dict(start=start,end=stamp(),sha256=out)
        with (WORK/(key+'_completed.json')).open('x') as f:
            json.dump(log[key],f,indent=2,sort_keys=True)
        print(stamp(),key,'persisted',flush=True)
    save_new('opening_receipt.json',dict(opened_sha256=digest(HERE/'opening.json'),phases=log,closed=stamp()))


if __name__=='__main__':
    run()
