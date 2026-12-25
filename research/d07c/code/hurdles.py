"""Illustrative prices only. Reprice the same spreads with different wing or forward inputs."""
from math import log, sqrt
import sys

import numpy as np
import pandas as pd
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import ndtr

from pins import ROOT, verify


def option(fwd, strike, iv, term, sign):
    v = iv*.01*sqrt(term)
    d = log(fwd/strike)/v + .5*v
    return sign*(fwd*ndtr(sign*d) - strike*ndtr(sign*(d-v)))


def vertical(fwd, wing, vol1, vol2, term, sign):
    return option(fwd, 100., vol1, term, sign) - option(fwd, wing, vol2, term, sign)


def rows():
    gold = pd.read_csv(ROOT/'gold/current.csv').iloc[0]
    k = pd.read_csv(ROOT/'korea/positioning.csv').iloc[0]
    ko = pd.read_csv(ROOT/'korea/option_marks.csv')
    mark = ko[ko.vol_day.eq('2026-12-18')].iloc[0]
    assert k.date == mark.vol_day and k.k200 > 0 and k.march > 0
    # Use the dated ratio as a sensitivity for 60 sessions. No claim that tenors coincide.
    for name, when, fwd, wing, term, iv, fee in [
            ('gold', gold.vol_date, 100., 104., gold.days/365., gold.vol_pct, gold.fee_pct),
            ('KOSPI', mark.vol_day, 100., 110., 60/252., mark.vkospi, mark.allowance),
            ('K200 basis', k.date, 100*k.march/k.k200, 110., 60/252., mark.vkospi, mark.allowance)]:
        width = wing-100
        target = width/3
        req = brentq(lambda w: vertical(fwd, wing, iv, w, term, 1) + fee - target, iv-10, iv+10)
        for tag, wingvol in [('wing -2', iv-2), ('flat', iv), ('wing +2', iv+2), ('limit', req)]:
            risk = vertical(fwd, wing, iv, wingvol, term, 1) + fee
            yield dict(case=name, mark=when, scenario=tag, unit='spot %', forward=fwd, wing=wing,
                       years=term, atm_vol=iv, wing_vol=wingvol, vol_gap=wingvol-iv, charges=fee,
                       debit=risk, max_gain=width-risk, max_R=(width-risk)/risk, reference=target,
                       excess=risk-target, scale=1.)
    uk = pd.read_csv(ROOT/'uk/scenario.csv')
    ref = uk[uk.cut.eq('ny1700') & uk.mult.eq(1.2)].iloc[0]
    s = pd.read_csv(ROOT/'uk/option_summary.csv')
    small = s[s.cut.eq('ny1700') & s.mult.eq(1.2) & s.condition.eq('up1') &
              s['sample'].eq('holdout')].iloc[0]
    term = ref.minutes / (1440*252)
    # Per 100 of Friday spot, converted to pips at the same mark as the published intrinsic.
    scale = ref.reference*100
    iv = ref.model_vol_pct
    expected = small.gross_pips_at_ref_mean
    for name, target in [('all six', expected), ('ex best', small.gross_pips_at_ref_ex_best)]:
        req = brentq(lambda q: vertical(100,99.5,q,q,term,-1)*scale + ref.package_pips - target, .01, 25)
        for tag, vol in [('flat',iv), ('break even',req)]:
            risk = vertical(100,99.5,vol,vol,term,-1)*scale + ref.package_pips
            width = .5*scale
            yield dict(case='EURGBP '+name, mark=ref.reference_date, scenario=tag, unit='pips',
                       forward=100., wing=99.5, years=term, atm_vol=vol, wing_vol=vol, vol_gap=0.,
                       charges=ref.package_pips, debit=risk, max_gain=width-risk,
                       max_R=(width-risk)/risk, reference=target, excess=risk-target, scale=scale)


def validate(x):
    # Independent integral of the two lognormal tail expectations, split at each strike.
    def integrate(fwd, strike, vol, term, sign):
        v = vol/100*sqrt(term)
        bound = (log(strike/fwd)+.5*v*v)/v
        limits = (bound, 12) if sign > 0 else (-12, bound)
        fun = lambda z: sign*(fwd*np.exp(z*v-.5*v*v) - strike)*np.exp(-.5*z*z)/np.sqrt(2*np.pi)
        return quad(fun, *limits, epsabs=1e-12, epsrel=1e-12)[0]
    for r in x.itertuples(index=False):
        sign = 1 if r.wing > 100 else -1
        value = integrate(r.forward, 100., r.atm_vol, r.years, sign)
        value -= integrate(r.forward, r.wing, r.wing_vol, r.years, sign)
        assert abs(r.debit - (r.charges + value*r.scale)) < 1e-9
        assert abs(r.debit + r.max_gain - abs(r.wing-100)*r.scale) < 1e-9
        assert r.max_gain > 0 and r.debit > 0
        if r.scenario in ('limit', 'break even'):
            assert abs(r.excess) < 1e-9
    base = x[x.scenario.eq('flat')].set_index('case')
    k = pd.read_csv(ROOT/'korea/option_marks.csv')
    gold = pd.read_csv(ROOT/'gold/current.csv').iloc[0]
    uk = pd.read_csv(ROOT/'uk/scenario.csv')
    np.testing.assert_allclose(base.loc[['gold','KOSPI','EURGBP all six'],'debit'],
                               [gold.debit_pct, k[k.vol_day.eq('2026-12-18')].risk.iat[0],
                                uk[uk.cut.eq('ny1700') & uk.mult.eq(1.2)].debit_pips.iat[0]], rtol=1e-9)
    np.testing.assert_allclose(x[x.case.eq('gold') & x.scenario.eq('limit')].wing_vol.iat[0],
                               gold.upper_target_vol, rtol=1e-8)
    print(f'All {len(x)} current price diagnostics verified by integration.')


def main():
    verify()
    d = pd.DataFrame(rows())
    validate(d)
    path = ROOT/'hurdles.csv'
    if sys.argv[1:] == ['--build']:
        d.to_csv(path, index=False, float_format='%.15g')
    elif sys.argv[1:]:
        raise SystemExit('Use --build or no arguments')
    pd.testing.assert_frame_equal(pd.read_csv(path), d, check_dtype=False, atol=1e-10, rtol=1e-10)


if __name__ == '__main__':
    main()
