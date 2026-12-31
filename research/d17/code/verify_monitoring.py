"""Check the supplementary barrier model without the quadrature implementation."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr
from scipy.integrate import quad
import exchange_calendars as xc

C = Path(__file__).resolve().parents[1] / 'cases'


def exit_mass(distance, width, drift, vol, t):
    """Probability of hitting the specified side first by t, via image series."""
    # Fold the absorbing-boundary hitting density over the time interval.
    # drift is positive towards the specified boundary.
    def density(s):
        x = distance + 2*width*np.arange(-12,13)
        return (np.exp(drift*distance/vol**2-.5*s*(drift/vol)**2) *
                np.dot(x,np.exp(-.5*x*x/(vol*vol*s)))/(vol*np.sqrt(2*np.pi*s**3)))
    return quad(density,0,t,epsabs=1e-12,epsrel=1e-12)[0]


def simulate(up,down,mu,vol):
    dates = xc.get_calendar('XNYS',start='2026-12-20',end='2027-04-01').sessions_in_range(
        '2026-12-30','2027-03-31')
    dt = np.diff(dates.to_numpy()).astype('timedelta64[D]').astype(float)/365
    assert len(dt)==61 and np.isclose(dt.sum(),91/365)
    rng = np.random.default_rng(170103)
    output = np.zeros(3)
    for i in range(32):
        y = np.cumsum(mu*dt+vol*np.sqrt(dt)*rng.standard_normal((16384,61)),axis=1)
        mask = (y>up)|(y<down)
        stopped = mask.any(axis=1)
        level = y[stopped,mask[stopped].argmax(axis=1)]
        output += [sum(level>up),sum(level<down),sum(~stopped)]
    return output/output.sum()


def main():
    df = pd.read_csv(C/'q1_model.csv')
    cols = ['upper_first','lower_first','no_hit_at_end','already_resolved_at_start']
    assert np.allclose(df[cols].sum(axis=1),1,atol=1e-10) and df[cols].min().min()>=0
    for (ticker,clock),rows in df.groupby(['input','monitoring']):
        r = rows[rows.leg=='whole'].iloc[0]
        a,b = np.log(r.lower_px/r.spot),np.log(r.upper_px/r.spot)
        vol = r.sigma
        mu = r.carry_log_annual-.5*vol**2
        assert np.isclose(r.spot*np.exp(r.carry_log_annual*91/365),r.forward_proxy)
        assert np.allclose(rows[rows.leg!='whole'][cols[:2]].sum(),
                           r[cols[:2]].to_numpy(float),atol=2e-11)
        if clock=='continuous':
            for part,t in [('to_turn',1/365),('whole',91/365)]:
                prob = [exit_mass(b,b-a,mu,vol,t),exit_mass(-a,b-a,-mu,vol,t)]
                ref = rows.loc[rows.leg==part,cols[:2]].to_numpy().ravel()
                np.testing.assert_allclose(prob,ref,atol=5e-10,rtol=1e-8)
            print(ticker,'continuous, independent image integral passed')
        else:
            step = rows.loc[rows.leg=='to_turn',cols[:2]].to_numpy().ravel()
            np.testing.assert_allclose(step,ndtr(np.array([mu/365-b,a-mu/365])*np.sqrt(365)/vol),atol=1e-13)
            mc = simulate(b,a,mu,vol)
            err = abs(mc-r[cols[:3]].to_numpy(float))
            assert err.max()<.003
            print(ticker,'scheduled closes, 524288 paths, largest discrepancy in pp',round(100*err.max(),4))
    raw = pd.read_csv(C/'q1_monitoring_paths.csv',parse_dates=['turn','close_date','range_date'])
    d = raw[raw.valid_range_path]
    assert len(d)==15281 and d.range_side.notna().all()
    for x,n,flip in [(d,15281,182),(d[d.trend=='BB'],3228,87)]:
        assert len(x)==n and (x.range_side=='ambiguous').sum()==0
        assert ((x.close_side!='neither') & (x.close_side!=x.range_side)).sum()==flip
        assert ((x.range_date<=x.close_date) | x.close_date.isna()).all()
        for key in ['range','close']:
            cut = x[x.turn.notna()]
            early = cut[key+'_to_dec']!='neither'
            assert (early==(cut[key+'_from_dec']=='already resolved')).all()
            assert (cut[key+'_date'].le(cut.turn)==early).all()
    print('Historical common support and all December monitoring legs verified')


if __name__=='__main__':
    main()
