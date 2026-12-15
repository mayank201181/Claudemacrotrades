"""Synthetic common-session oracle for tests/analogs_worker.cjs."""
import json

import numpy as np
import pandas as pd

from analogs import paths


def stamps(index):
    return index.to_numpy(dtype="datetime64[ms]").astype("int64").tolist()


def generated(count):
    rng = np.random.default_rng(20261215)
    ix = pd.bdate_range(end=pd.Timestamp(str(20261215)), periods=1240)
    a, b, c = rng.normal(size=(3, len(ix)))
    # A regime change in covariance, a flat period and a negative futures close.
    b += np.where(np.arange(len(ix)) < len(ix)//2, -a, a)
    panel = pd.DataFrame({"INDEX": np.exp(.008*a.cumsum()), "YIELD": 4*b.cumsum(),
                          "FUT": np.exp(.013*(c-.4*b).cumsum())}, index=ix)
    panel.iloc[120:194, 0] = panel.iloc[119, 0]
    panel.iloc[640, 2] *= -1
    # Different calendars, including a 14-day gap and a longer break.
    panel.iloc[::83, 0] = np.nan
    panel.iloc[310:326, 1] = np.nan
    panel.iloc[550:559, 1] = np.nan
    panel.iloc[::47, 2] = np.nan
    panel.iloc[-2:, 1] = np.nan
    if count == 2:
        panel.loc[panel.iloc[:, :2].dropna().index[-11], "INDEX"] *= 1.5
        return panel[["INDEX", "YIELD"]]
    panel.loc[panel.dropna().index[-86], "YIELD"] -= 100
    return panel[["YIELD", "FUT", "INDEX"]]


def reference(count):
    panel = generated(count)
    units = {k: "bp" if k == "YIELD" else "%" for k in panel}
    legs = []
    for k in panel:
        x = panel[k].dropna()
        legs.append(dict(symbol=k, unit=units[k], dates=stamps(x.index), values=x.tolist()))
    common = panel.dropna()
    tape = paths.Tape.make(common, units)
    dates = stamps(common.index)
    turn, kind = tape.turn()
    assert (turn, kind) == ((10, "high") if count == 2 else (85, "low"))
    raw = tape.distances([*paths.WINDOWS, turn])

    # Derive vols and pairwise correlations independently from the leg returns
    # on the intersection. The raw yield leg is still in basis points here.
    changes = common.diff()
    for k in common:
        if units[k] == "%":
            changes[k] *= 100 / common[k].shift().abs()
    returns = changes.to_numpy()
    pairs = np.triu_indices(count, 1)
    sigma = np.full_like(returns, np.nan)
    rho = np.full((len(common), len(pairs[0])), np.nan)
    for i in range(60, len(common)):
        sample = returns[i-59:i+1]
        sigma[i] = np.std(sample, axis=0, ddof=1)
        if sigma[i].min() > 1e-12:
            rho[i] = np.corrcoef(sample.T)[pairs]
    penalty = .5 * np.sqrt(np.mean((rho-rho[-1])**2, axis=1))

    jobs = []
    for win in (*paths.WINDOWS, "turn"):
        w = turn if win == "turn" else win
        room = tape.headroom(w)
        methods = dict(zip(paths.METHODS, raw[w].T))
        methods["comove"] = methods["vol"] + penalty
        for method, metric in methods.items():
            for minimum in (60, 120, 250):
                scores = np.where((room >= minimum) & np.isfinite(metric), metric, np.inf)
                eligible = [[dates[i], scores[i]] for i in np.flatnonzero(np.isfinite(scores))]
                selected = [tape.t, *paths.best(scores).tolist()]
                lines = [dict(i=i, tail=0 if i == tape.t else min(250, int(room[i])),
                              sigma=sigma[i].tolist(), correlations=rho[i].tolist()) for i in selected]
                jobs.append(dict(win=win, width=w, kind=kind if win == "turn" else None,
                                 method=method, minimum=minimum, eligible=eligible, lines=lines))
    return dict(legs=legs, common=dates, jobs=jobs)


if __name__ == "__main__":
    print(json.dumps([reference(2), reference(3)], allow_nan=False, separators=(",", ":")))
