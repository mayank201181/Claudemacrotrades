"""Descriptive finite-population checks for each small-sample narrowing count."""
from math import comb
import pandas as pd
from t06_inputs import OUT, EXTENDED, REGIME, LINKED, write
from t06_study import splits


def ordinary_draw(r, dates, clock, label):
    """Count successes from n starts drawn without replacement, ignoring overlap."""
    n, k = int(r.n), int(r.converged_k)
    N, K = int(r.base_n), int(r.base_converged_k)
    assert n == len(dates) and n <= N
    count = [comb(K, j)*comb(N-K, n-j) for j in range(n+1)]
    total = comb(N, n)
    assert sum(count)==total
    lo = sum(count[:k+1])/total
    hi = sum(count[k:])/total
    return dict(rule=r.rule, clock=clock, h=r.h, split=label,
                dates=' '.join(dates), n=n, k=k, base_n=N, base_k=K,
                p_le=lo, p_ge=hi, p_two=min(1.,2*min(lo,hi)), status='THIN')


def make():
    assert not EXTENDED
    out = []
    for prefix,clock in [('', 'next_open'), ('long_', 'extended_next_close')]:
        e = pd.read_csv(OUT/f't06_{prefix}episodes.csv')
        s = pd.read_csv(OUT/f't06_{prefix}splits.csv')
        for name in REGIME+LINKED+['majority','linked_majority','regime_n','linked_n']:
            e[name] = e[name].astype(float)
        for (rule,h), grp in s.groupby(['rule','h']):
            x = e[e.rule.eq(rule)&e.h.eq(h)]
            by_state = {(name,b): flag for name,b,flag in splits(x)}
            for r in grp[grp.n.between(2,9)].itertuples():
                mask = by_state[r.split,r.bucket] & x.complete
                assert x.loc[mask,'converged'].sum()==r.converged_k
                out.append(ordinary_draw(r,x.loc[mask,'signal'],clock,r.split+' '+r.bucket))
    e = pd.read_csv(OUT/'t06_records_repriced.csv')
    s = pd.read_csv(OUT/'t06_records_summary.csv')
    for r in s.itertuples():
        x = e[e.h.eq(r.h)&e.complete]
        assert x.converged.sum()==r.converged_k
        out.append(ordinary_draw(r,x.signal,'extended_next_open','all'))
    tbl = pd.DataFrame(out)
    tbl['checks'] = len(tbl)
    tbl['p_two_adj'] = (tbl.p_two*len(tbl)).clip(upper=1)
    write(tbl, 'thin')
    print(len(tbl),tbl.p_two_adj.min())
    print(tbl[(tbl.clock=='extended_next_open')|((tbl.rule=='52w') & (tbl.h==5) &
             (tbl.clock=='next_open') & (tbl.k==tbl.n))].to_string(index=False))


if __name__=='__main__':
    make()
