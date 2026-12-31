"""Hold the opening execution model fixed when testing the longer record history."""
import numpy as np
import pandas as pd
from t06_inputs import MARKETS, HORIZONS, OUT, EXTENDED, write
from t06_paths import PRICES, basket, path, finish
from t06_study import row


def run():
    assert not EXTENDED
    data = pd.read_csv(OUT/'t06_long_episodes.csv',parse_dates=['signal','end','calendar_turn'])
    revised = data[data.rule=='ATH'].copy()
    out,summary = [],[]
    for h in HORIZONS:
        q = revised.loc[revised.h.eq(h)].set_index('signal')
        # Keep signal metadata from the longer history and the exact same
        # constituent weights. Reprice only from primary opening quotes.
        for start,r in q.iterrows():
            members = r.basket.split('+')
            p = pd.DataFrame([path(k,h).loc[start] for k in members])
            assert p.end.eq(r.end).all() or (pd.isna(r.end) and p.end.isna().all())
            for key in PRICES:
                for suffix in ('','_a'):
                    q.at[start,key+suffix] = p[key+suffix].mean(skipna=False)
        q['entry_clock'] = 'next_open'
        q = finish(q)
        out.append(q.reset_index())
        base = basket('ATH','ordinary',h)
        summary.append(row(q,base,dict(rule='long_record_next_open',h=h,clock='SP',group='episode')))
    write(pd.concat(out,ignore_index=True),'records_repriced')
    write(pd.DataFrame(summary),'records_summary')


if __name__=='__main__':
    run()
