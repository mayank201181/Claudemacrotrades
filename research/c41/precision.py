"""Calendar-quarter resampling for effect size, separate from the shift test."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ERAS, HS, SEED, csv
from inference import measures
from tapes import grid_indices


def block_bands(sample, bars, daily):
    """Fixed blocks keep dates, not overlapping pairs, as the observation unit."""
    result = []
    rng = np.random.default_rng(SEED + 1)
    for basis, horizon, s, z in [("close", h, sample["new"], measures(daily[h])) for h in HS] + [
            ("touch", h, sample["precise"], measures(bars["touch", h], "touch")) for h in (5, 10)]:
        d = z.iloc[grid_indices(s.frame)].copy()
        d.index = pd.DatetimeIndex(s.frame.date)
        d = d[d.event.notna()]
        assert d.index.is_unique
        for era in ERAS:
            part = d if era == "all" else d.loc[:"2018"] if era == "early" else d.loc["2019":]
            q = part.assign(n=1.).groupby(part.index.to_period("Q")).sum()
            if not len(q):
                continue
            w = rng.multinomial(len(q), np.full(len(q), 1. / len(q)), 2000)
            counts = np.vstack([np.ones(len(q)), w])
            total = {key: counts @ q[key].to_numpy() for key in q}
            rates = {key: total[key] / total["n"] for key in ("event", "base", "gross", "cost")}
            values = {"rate": rates["event"], "excess": rates["event"] - rates["base"],
                      "kept": 1 - total["gross"] / total["distance"],
                      "net_z": rates["gross"] - rates["cost"], "cost_z": rates["cost"]}
            if basis == "touch":
                values["over_walk"] = rates["event"] - total["walk"] / total["n"]
            for key, a in values.items():
                lo, hi = np.quantile(a[1:], [.025, .975])
                result.append(dict(basis=basis, h=horizon, era=era, metric=key, dates=len(part), quarters=len(q),
                                   estimate=a[0], low=lo, high=hi, draws=2000))
    csv(pd.DataFrame(result), "precision.csv")
