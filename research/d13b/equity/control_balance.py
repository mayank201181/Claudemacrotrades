"""Supplement to the matched-control test. Leave the original grade fixed.

The distinct controls miss the strong-dollar group's prior World return by
7.11 pp. Use all 15 eligible control years, require nonnegative weights, sum
one and exact equality of the three specified covariate means. Minimize
squared weights (maximum effective count). Separately find the minimum and
maximum feasible reversal frequencies under the same constraints. The two
extremes use outcomes and are bounds only. Also check for each strong-dollar
year whether the control observations span its own three covariates.
"""
import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize

from baskets import last
from panel import ROOT, calendars, tape


def inputs():
    raw = pd.read_csv(ROOT/'events.csv')
    panel = raw[raw.test=='D13'].dropna(subset=['spread','gap50']).set_index('year')
    x = panel[['formation_pp','gap50','spread']].sort_index().copy()
    hol = calendars()
    world = tape('^990100-USD-STRD','',hol).close
    vix = tape('^VIX','XNYS',hol).close
    x['world_pct'] = [100*(last(world,y-1)/last(world,y-2)-1) for y in x.index]
    x['vix'] = [last(vix,y-1) for y in x.index]
    pairs = pd.read_csv(ROOT/'matched.csv')
    for prefix in ('','control_'):
        for col in ['world_pct','formation_pp','vix','spread']:
            np.testing.assert_allclose(x.loc[pairs[prefix+'year'],col],pairs[prefix+col],atol=1e-6)
    assert len(x)==25 and x.notna().all().all()
    return x


def run():
    x = inputs()
    design = x[['world_pct','formation_pp','vix']]
    z = (design-design.mean())/design.std()
    high = x.gap50>0
    assert high.sum()==10
    controls = z.loc[~high].to_numpy()
    n = len(controls)
    A = np.vstack([np.ones(n),controls.T])
    target = np.r_[1.,z.loc[high].mean().to_numpy()]

    def feasible(b):
        test = linprog(np.zeros(n),A_eq=A,b_eq=b,bounds=(0,None),method='highs')
        assert test.status in (0,2)
        return test

    x['strong'] = high
    x['reversed'] = x.spread < 0
    x.loc[high,'inside_control_hull'] = [int(feasible(np.r_[1.,v]).success)
                                         for v in z.loc[high].to_numpy()]
    print('High years within control hull',int(x.inside_control_hull.sum()),'of',high.sum())
    base = feasible(target)
    if not base.success:
        print('The joint target mean is infeasible')
    else:
        fit = minimize(lambda w: w@w,base.x,jac=lambda w:2*w,bounds=[(0,None)]*n,
                       constraints={'type':'eq','fun':lambda w:A@w-target,'jac':lambda w:A},
                       method='SLSQP',options={'ftol':1e-13,'maxiter':2000})
        assert fit.success
        # Cross-check the convex optimum with the first-order conditions.
        free = fit.x>1e-8
        multiplier = np.linalg.lstsq(A[:,free].T,2*fit.x[free],rcond=None)[0]
        reduced = 2*fit.x-A.T@multiplier
        assert np.abs(reduced[free]).max()<1e-6 and (reduced[~free] >= -1e-6).all()
        print('Effective count',1/(fit.x@fit.x))
        y = x.loc[~high,'reversed'].to_numpy(dtype=float)
        for label,solution in [('balanced',fit),
                               ('min_rate',linprog(y,A_eq=A,b_eq=target,bounds=(0,None),method='highs')),
                               ('max_rate',linprog(-y,A_eq=A,b_eq=target,bounds=(0,None),method='highs'))]:
            assert solution.success
            w = np.maximum(solution.x,0)
            np.testing.assert_allclose(A@w,target,atol=1e-9)
            x.loc[~high,label] = w
            print(label, 'rate',w@y,'maximum weight',max(w))
    x.to_csv(ROOT/'control_balance.csv',float_format='%.12g')


if __name__=='__main__':
    run()
