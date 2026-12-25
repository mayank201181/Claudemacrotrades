"""Collect published monthly and annual histories. No matching or scoring."""
from pathlib import Path
import argparse
import json
import pandas as pd

import run_current
import stage

MACRO_FILES={
    'macro_calendar.py':'fe5f532d50a5315ffda9f7c7c1e1d76d460d39f29c9742e90143555348401ad5',
    'macro.py':'e54380729321c26093ca2293054b9fb021cad07444f58d58f432ccde63d728a3',
    'macro_cpi_events.csv':'012688c10ca2a86fb565cefd64de848a34146f46fdbe61ea84de078bd02c2e7b',
    'macro_current_dates.csv':'ca6facdcdc0a1213d294a1a634e63df8f36ca7b318df1ffd80dccf8b4a1a0822'}


def build(work,core,history,cutoff,fetch):
    raw=work/'raw'
    location=stage.restore(work,fetch)
    run_current.pinned(work,fetch,MACRO_FILES)
    import macro_source,long_source
    import valuation,fiscal,history_uk,history_jst,history_us,long_activity,event_policy
    core.mkdir(exist_ok=True,parents=True)
    history.mkdir(exist_ok=True,parents=True)
    for key,kind in [('macro',macro_source),('long',long_source),('event_policy',event_policy)]:
        print('Build',key,flush=True)
        kind.build(raw/key,core,cutoff,fetch)
    for key,kind in [('valuation',valuation),('fiscal',fiscal),('history_us',history_us),
                     ('long_activity',long_activity)]:
        print('Build',key,flush=True)
        kind.build(raw/key,history,cutoff,fetch)
    for kind in (history_uk,history_jst):
        print('Build',kind.__name__,flush=True)
        kind.build(location,history)
    import uk_tail
    uk_tail.build(raw/'uk_tail',history,cutoff,fetch)
    (history/'as_of.txt').write_text(cutoff.isoformat()+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--name',default='history')
    p.add_argument('--core',default='core')
    p.add_argument('--replay',action='store_true')
    args=p.parse_args()
    work=args.work.resolve()
    if work.is_relative_to(run_current.REPO):
        p.error('Keep raw inputs outside the checkout')
    stamp=pd.Timestamp((work/'raw'/'as_of.txt').read_text().strip())
    build(work,work/args.core,work/args.name,stamp,not args.replay)
