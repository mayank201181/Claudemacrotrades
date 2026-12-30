"""Replay from the checked-in point-in-time extracts, without network access."""
import pandas as pd
import numpy as np
from design import RULES, T, CUTOFF, run, score
import lean_engine as eng
from calendar_data import save


def read(name):
    f=pd.read_csv(T/(name+'.csv'),float_precision='round_trip')
    for c in ('time_utc','target_utc','cutoff_utc','time_utc_target'):
        if c in f and not f[c].isna().any():
            f[c]=eng.clock(f[c])
    return f


def replay():
    t,f=read('targets'),read('features')
    assert not t.duplicated(['release','period']).any()
    assert (t.time_utc.gt(CUTOFF) == t.actual.isna()).all()
    assert f.time_utc.le(CUTOFF).all()
    p,l=run(t,f)
    assert l.time_utc.lt(l.time_utc_target).all()
    assert not l[l.vintage.eq('revised') & ~l.model.str.endswith('_revised')].shape[0]
    print(len(p),'rows',len(l),'input uses',flush=True)
    out=score(p,f)
    for key,x in out.items():
        save(x,key)
    cols=['release','benchmark','model','run','period','time_utc','actual','base','surprise',
          'sd','raw','rule_sd','ready','lean','p','prior_calls','components','unanimous','correction']
    save(p.loc[p.year.ge(2010),cols],'walk')
    # Clock for the last usable observation. A named field without a prior
    # scale must not move the start of the drift window.
    l=l.sort_values(['release','model','series','time_utc_target']).copy()
    raw=l.actual.where(~l.model.isin(['carry','carry_revised','cpi','joint']),l.actual-l.consensus)
    value=l.model.isin(['pressure','pressure_revised','carry','carry_revised','cpi','joint','gas','gas_unadjusted','food','food_revised'])
    scale=raw.groupby([l.release,l.model,l.series]).transform(lambda u:eng.prior(u,'std'))
    l=l[~value | (scale.gt(1e-10)&raw.notna())]
    g=l.groupby(['release','model','period','time_utc_target'],as_index=False).time_utc.max()
    g=g.merge(l[['release','model','period','time_utc','series','clock','vintage']],how='left')
    save(g,'last_inputs')
    print(out['grades'].query('benchmark == "consensus"').to_string(index=False))
    return p,l


if __name__=='__main__':
    replay()
