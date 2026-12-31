"""Translate episode clocks into annual bridge rows and prospective dates."""
from pathlib import Path
import pandas as pd
import numpy as np
from common import END, D
from t06_inputs import write, OUT, EXTENDED
from t06_paths import PRICES,OUTCOMES,BINARY


def bridge():
    base = 't06_long_' if EXTENDED else 't06_'
    cases = pd.read_csv(OUT/(base+'episodes.csv'),parse_dates=['signal','end','calendar_turn'])
    splits = []
    for _,r in cases[cases.calendar_turn.notna()].iterrows():
        for leg,left,right in [('a',r.signal,r.calendar_turn),('b',r.calendar_turn,r.end)]:
            vals = {v:r[v+'_'+leg] for v in OUTCOMES+BINARY}
            splits.append(dict(rule=r.rule,h=r.h,entry_clock=r.entry_clock,basket=r.basket,
                signal=r.signal,end=r.end,part=leg,from_day=left,through_day=right,
                complete=r.complete,**vals))
    write(pd.DataFrame(splits),'yearlegs')


def projection():
    import exchange_calendars as xc
    ix = xc.get_calendar('XNYS',start='2026-11-01',end='2027-05-01').sessions
    sessions = pd.bdate_range('2026-12-03','2027-04-30')
    sessions = sessions[~sessions.strftime('%m-%d').isin(['01-01','12-25'])]
    dec = pd.Timestamp('2026-12-31')
    end_q = pd.Timestamp('2027-03-31')
    proj = []
    screen = pd.read_csv(OUT/'t06_pairs.csv',parse_dates=['signal'])
    root = screen[(screen.pooled_anchor)&(screen.rule=='52w')].signal.max()
    for t,key in [(root,'40-session anchor'),(pd.Timestamp('2026-12-29'),'AEX standalone only'),
                  (END,'joint repetition, no new episode')]:
        entry = ix.searchsorted(t,side='right')
        for h in [5,21,63,int((ix>t).sum()-(ix>end_q).sum())]:
            end = ix[entry+h-1]
            mid = min(dec,end)
            proj.append(dict(decision=t,definition=key,fx_steps_since_anchor=
                sessions.get_loc(t)-sessions.get_loc(root),
                eligible_again_from=sessions[sessions.get_loc(root)+40],
                sp_open=ix[entry],h=h,first_end=mid,
                first_sessions=((ix>t)&(ix<=mid)).sum(),
                second_start=mid if mid<end else pd.NaT,
                second_sessions=((ix>mid)&(ix<=end)).sum(),end=end,
                within_window=end<=end_q,observed=end<=END))
    write(pd.DataFrame(proj),'clock')


if __name__=='__main__':
    bridge()
    if not EXTENDED:
        projection()
