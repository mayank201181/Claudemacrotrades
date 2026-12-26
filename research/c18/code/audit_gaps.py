"""Independent rolling least squares for the current gaps and the D/CHF closing paths."""
import numpy as np
import pandas as pd

from acquire import TABLES, G10, INV, NY_FX
from design import ASSETS, PARTNERS, Tape
from feeds import build


def unscaled(tape):
    """Use the same prices and rates, then derive the return and covariance series separately."""
    a = np.log(tape.px[G10])*100
    a[list(INV)] *= -1
    ret = a.diff()
    weights = (1/ret.rolling(20).std()).dropna()
    weights = weights.div(weights.sum(axis=1),axis=0).reindex(a.index)
    risk = np.full(len(a),np.nan)
    for i in np.flatnonzero(weights.iloc[:,0].notna()):
        v = weights.values[i]
        risk[i] = np.sqrt(v@np.cov(ret.values[i-19:i+1].T)@v)
    daily = (ret*weights.shift()).sum(axis=1,min_count=9)
    partners = tape.market[PARTNERS].copy()
    for name in PARTNERS:
        if name not in ("front","US10"):
            partners[name] = 100*np.log(partners[name])
    x = partners.diff()
    x.loc[x.index[x.index.year==2005][0],"front"] = np.nan
    return a,weights,pd.Series(risk,index=a.index),daily,x


def audit(tape,pack,p,ref,events):
    a,weights,risk,daily,partners = pack
    if p=="D":
        x,y,vol = partners,daily,risk
        def cum(i,j):
            return (a.values[j]-a.values[i])@weights.values[i]
        def prior(i):
            return (a.values[i]-a.values[i-21])@weights.values[i]
    else:
        close = np.log(tape.px[p].dropna())*(-100 if p in INV else 100)
        y = close.diff()
        vol = y.rolling(20).std()
        # Difference the completed NY basket over each target fixing interval.
        d = daily.shift(int(p not in NY_FX))
        span = d.fillna(0).cumsum().reindex(y.index).diff()
        valid = d.isna().cumsum().reindex(y.index).diff().eq(0)
        x = span.where(valid).to_frame("D")
        def cum(i,j):
            return close.values[j]-close.values[i]
        def prior(i):
            return close.values[i]-close.values[i-21]
    vx = x.rolling(20).std()
    scaled = np.column_stack([np.ones(len(x)),x/vx,y/vol])
    valid = np.isfinite(scaled).all(axis=1)
    e = np.full(len(x),np.nan)
    beta = np.full_like(x.values,np.nan)
    start = 300 if p in ["D","USDCHF"] else len(x)-505
    for i in range(max(300,start),len(x)):
        if not vol.values[i]>0 or not np.isfinite(vx.values[i]).all():
            continue
        ix = np.flatnonzero(valid[i-300:i-20])+i-300
        if len(ix)<250:
            continue
        xy = scaled[ix[-250:]]
        b = np.linalg.lstsq(xy[:,:-1],xy[:,-1],rcond=None)[0][1:]
        beta[i] = b
        target = prior(i)/vol.values[i]
        hedge = (x.values[i-20:i+1].sum(axis=0)/vx.values[i])@b
        e[i] = (target-hedge)/np.sqrt(21)
    hist = pd.Series(e,index=x.index).shift(1).rolling(504,min_periods=420)
    z = (e-hist.mean())/hist.std()
    np.testing.assert_allclose(z.iat[-1],ref.at[p,"z"],atol=2e-6)
    np.testing.assert_allclose(beta[-1],ref.loc[p,["beta_"+k for k in x]].values.astype(float),atol=2e-6)
    if p not in ["D","USDCHF"]:
        return
    tested = events[(events.asset==p)&events.entry.dt.year.between(2005,2025)].set_index("entry")
    expected = z[z.index.year.astype(int)>=2005]
    expected = expected[(expected.index.year<=2025)&(expected.abs()>=1.5)]
    assert np.array_equal(expected.index,tested.index)
    np.testing.assert_allclose(expected.values,tested.z,atol=2e-6)
    mu = hist.mean()
    for day,r in tested[tested.end21.notna()].iterrows():
        i = x.index.get_loc(day)
        j = i+1+np.arange(21)
        sign = np.sign(z.at[day])
        target = -sign*cum(i,j)/vol.values[i]/np.sqrt(21)
        hedge = sign*(np.cumsum(x.values[j],axis=0)/vx.values[i])@beta[i]/np.sqrt(21)
        net = target+hedge
        gap = abs(e[i]-mu.iat[i])
        np.testing.assert_allclose([target[-1],hedge[-1],net[4]*np.sqrt(21/5)],
                                   [r.target_21,r.hedge_21,r.catch_5],atol=2e-6)
        for name,threshold in [("half",gap/2),("full",gap)]:
            hits = np.flatnonzero(net>=threshold)
            if not len(hits):
                assert pd.isna(r[name+"_days"])
            else:
                k = hits[0]
                assert r[name+"_days"]==k+1
                np.testing.assert_allclose([target[k],hedge[k]],[r[name+"_target"],r[name+"_hedge"]],atol=2e-6)
    print(p,len(expected),"trigger dates and",tested.end21.count(),"complete paths agree")


if __name__=="__main__":
    t = Tape(*build())
    packed = unscaled(t)
    today = pd.read_csv(TABLES/"current_gaps.csv").set_index("asset")
    history = pd.read_csv(TABLES/"gap_events.csv.gz",parse_dates=["entry","end21"])
    for name in ASSETS:
        audit(t,packed,name,today,history)
    print("All 19 current z scores and slopes agree with direct least squares")
