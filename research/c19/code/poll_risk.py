"""Day-26 poll uncertainty. Diagnostic only, conditional on each past fit.

Vary the poll for one release at a time. Never infer a missing historical poll.
Hold other dates, the annual coefficients, previous ISM and both gates fixed.
"""
import numpy as np
import pandas as pd

from engine import FEATURES, KEY, predict, slices
from inputs import TABLES, write

SLOPES = {"level":-1, "change":-1, "components":-1, "implied":1}
STEPS = (0.2, 0.5)


def read(k):
    return pd.read_csv(TABLES / (k + ".csv"))


def ledger():
    p = read("predictions").query("vintage=='first' and model=='ridge' and stage=='snapshot'")
    x = read("features").query("vintage=='first' and stage=='snapshot'").set_index(KEY)
    fit = read("annual_fits").query("vintage=='first'")
    out = []
    for yr, rows in p.groupby("year"):
        q = rows.set_index(KEY)
        a = x.loc[q.index, list(FEATURES)]
        coef = fit[fit.year==yr]
        f = predict(a,coef)
        np.testing.assert_allclose(f,q.forecast,atol=1e-8)
        # Unit sensitivity including missing features. Varying a poll cannot
        # make a missing predictor available or change the sector intercept.
        move = pd.Series(SLOPES).reindex(a.columns,fill_value=0)
        slope = predict(a+move,coef)-f
        np.testing.assert_allclose(predict(a-move,coef),f-slope,atol=1e-8)
        for gate,prefix in [("surprise",""),("forecast","own_")]:
            h = q[["release_utc","year","consensus","surprise","forecast"]].copy()
            h["gate"],h["slope"] = gate,slope
            h["threshold"] = q[prefix+"threshold"]
            h["side"] = q[prefix+"side"].astype(int)
            h["available"] = h.threshold.notna() & h.forecast.notna()
            # Absolute poll movement to the closest threshold, in ISM points.
            h["to_gate"] = (h.forecast.abs()-h.threshold).abs()/slope.abs().replace(0,np.nan)
            for step in STEPS:
                bound = abs(slope)*step
                def call(raw):
                    return np.where(raw.abs()>h.threshold,np.sign(raw),0).astype(int)
                low,high = call(f-bound),call(f+bound)
                assert ((low<=h.side)&(h.side<=high)).all()
                out.append(h.assign(max_poll_difference=step, side_can_change=low!=high,
                                    low_side=low,high_side=high,
                                    outcome_can_change=h.surprise.abs().le(step).where(h.surprise.notna())))
    return pd.concat(out).reset_index().sort_values(KEY+["gate","max_poll_difference"])


def summary(dates):
    out = []
    hist = dates[dates.surprise.notna()]
    for (t,gate,step),frame in hist.groupby(["target","gate","max_poll_difference"]):
        for period,mask in slices(frame.year).items():
            g = frame[mask]
            on,off = g.side.ne(0), g.side.eq(0)&g.available
            out.append(dict(target=t,gate=gate,max_poll_difference=step,period=period,
                            vintage="first",stage="snapshot",releases=len(g),
                            available=int(g.available.sum()),calls=int(on.sum()),neutral=int(off.sum()),
                            changed=int(g.side_can_change.sum()),
                            calls_at_risk=int((g.side_can_change & on).sum()),
                            neutral_at_risk=int((g.side_can_change & off).sum()),
                            outcomes_at_risk=int(g.outcome_can_change.sum()),
                            neutral_outcomes_at_risk=int(g.loc[off,"outcome_can_change"].sum())))
    return pd.DataFrame(out)


if __name__=="__main__":
    dates = ledger()
    write(dates,"poll_sensitivity_dates")
    write(summary(dates),"poll_sensitivity")
