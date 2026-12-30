"""Describe the already-tested spread outcome on identical dates and clocks.

No event selection, significance tests, individual observations or grades here.
"""
import numpy as np
import pandas as pd

from .design import energy, links, curves
from .instruments import SPLIT, spec


def contributions(book, tests, cases):
    """Account for realised gaps additively. Average legs add to the average gap.
    Cross-unit legs have the risk weights locked at the start of the signal.
    """
    meta = tests.loc[(tests.scope == "single") & tests.target.isin(["spread", "gap", "curve"])]
    registry = {key: frame for key, frame in cases.loc[cases.test.isin(meta.test)].groupby("test")}
    answer = []
    for generator in (energy, links, curves):
        for t in generator(book):
            arm = t.targets[0]
            g, sign, w = arm.grid, arm.sign, np.asarray(arm.weights)
            weights = np.broadcast_to(w, (len(t.date), len(g.keys)))
            for h in t.horizons:
                key = f"{t.key}.{arm.name}.{h}"
                if key not in registry:
                    continue
                x = registry[key]
                ix = np.flatnonzero(~t.date.duplicated(keep="last"))
                select = ix[t.date[ix].get_indexer(x.date)]
                if not (t.date[select] == x.date).all():
                    raise ValueError("Missing spread date")
                total = g.delta.fillna(0).cumsum()
                dy = total.loc[x.exit].to_numpy() - total.loc[x.entry].to_numpy()
                signed = sign * weights[select] * dy
                costs = np.abs(weights[select]) * [spec(k).cost for k in g.keys]
                if not np.allclose(signed.sum(axis=1), sign * x.y, atol=1.e-7):
                    raise ValueError("Legs fail to add up")
                if not np.allclose(costs.sum(axis=1), x.cost, atol=1.e-7):
                    raise ValueError("Leg costs fail to add up")
                for period, use in (("all", np.ones(len(x), bool)), ("pre", x.date < SPLIT),
                                    ("post", x.date >= SPLIT)):
                    n = int(use.sum())
                    if not n:
                        continue
                    for j, leg in enumerate(g.keys):
                        v, c = signed[use, j], costs[use, j]
                        answer.append(dict(test=key, period=period, n=n, leg=leg, unit=arm.unit,
                                           contribution=v.mean(), cost=c.mean(), median=np.median(v),
                                           net_mean=(v-c).mean(), helped=int((v > c).sum()),
                                           raw_unit=spec(leg).unit, raw_median=np.median(dy[use, j])))
    return pd.DataFrame(answer)
