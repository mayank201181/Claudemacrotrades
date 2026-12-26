"""Ancillary first-print diagnostics. Nothing in this file enters ridge."""
import numpy as np
import pandas as pd

from chance import bh, shuffle, tail, N
from engine import calls, past, score, slices
from inputs import ASOF, CONTEXT, NOW, archives, write


def contextual(base):
    ff, tv = archives()
    extra = tv[(tv.utc > ff.utc.max()) & (tv.utc <= ASOF) & tv.actual.notna()]
    raw = pd.concat([ff,extra]).sort_values("utc")
    output, reports, latest, bins = [], [], [], []
    for t, b in base.groupby(level="target"):
        b = b.reset_index()
        for k in CONTEXT:
            h = raw[raw.key == k].sort_values("utc").copy()
            orientation = -1 if k == "claims" else 1
            err = (h.actual-h.consensus).round(7)
            h["z"] = orientation*(err - past(err).mean())/past(err).std()
            h["level_z"] = orientation*(h.actual-past(h.actual).mean())/past(h.actual).std()
            h["last"] = h.actual.shift(4 if k=="claims" else 1)
            # One event since the last target release, strictly before this one.
            joined = pd.merge_asof(b[["release_utc","month"]],
                        h[["utc","actual","consensus","last","z","level_z","source"]],
                        left_on="release_utc", right_on="utc", direction="backward",
                        allow_exact_matches=False)
            ok = joined.utc.ge(b.release_utc.shift())
            if k == "prices" and t == "M":
                ok[:] = False  # same-month prices out simultaneously
            joined["eligible"] = ok
            joined["target"], joined["key"] = t,k
            joined["ism_equivalent"] = b.level_mean + b.level_sd*joined.level_z
            joined["error"] = (joined.actual-joined.consensus).round(7)
            joined["vs_previous"] = (joined.actual-joined["last"]).round(7)
            assert joined.loc[ok,"utc"].lt(joined.loc[ok,"release_utc"]).all()
            latest.append(joined.tail(1))
            f = joined.z.where(ok) * b.sd
            a = calls(b,f,k)
            y = pd.concat([b[["year","release_utc","month","surprise","sd"]],a],axis=1)
            y = y[y.year.between(2010,2026)]
            draws = shuffle(y.year.to_numpy(), y.surprise.to_numpy())
            for period, mask in slices(y.year).items():
                g = y[mask]
                s = g.side.to_numpy()
                v = draws[:,mask.to_numpy()]
                actual = g.surprise.to_numpy()
                adjust = g.adjustment.to_numpy()
                ph = tail((v*s>0).sum(axis=1), (actual*s>0).sum())
                pg = tail((np.abs(v)-np.abs(v-adjust)).sum(axis=1),
                          (np.abs(actual)-np.abs(actual-adjust)).sum())
                reports.append(dict(target=t,key=k,period=period,draws=N,p_hit=ph,p_gain=pg,**score(g)))
            for band, g in y.groupby("band"):
                bins.append(dict(target=t,key=k,band=band,n=len(g),p_up=g.p_up.mean(),
                                 observed_up=g.surprise.gt(0).mean(),p_down=g.p_down.mean(),
                                 observed_down=g.surprise.lt(0).mean()))
            joined["forecast"],joined["side"],joined["p_up"] = f,a.side,a.p_up
            output.append(joined[joined.release_utc.dt.year>=2010])
    rpt = pd.DataFrame(reports)
    p = rpt[["p_hit","p_gain"]].to_numpy()
    rpt[["q_hit","q_gain"]] = bh(p.ravel()).reshape(p.shape)
    write(rpt,"context_scores")
    write(pd.concat(output),"context_timing")
    write(pd.DataFrame(bins),"context_calibration")
    write(pd.concat(latest),"context_today")
    coming = tv[(tv.utc>ASOF)&(tv.utc<=base.release_utc.max()) & tv.key.isin(CONTEXT)]
    write(coming[["utc","key","period","consensus","prior","id"]],"context_due")
