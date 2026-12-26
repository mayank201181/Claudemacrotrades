"""Market-level duration details and an independent count of exposure from the ledger."""
from __future__ import annotations

import numpy as np
import pandas as pd

from build import Study
from panel import BUCKETS, OUT, SIDES, write
from tables import end_stats


def end_details(x):
    rows = []
    for (section, age, _, _, s), idx in x.cases.items():
        if section not in ("B", "B_bucket"):
            continue
        for period in ("all", "since_2000"):
            q = idx[x.period(idx, period)]
            sizes = np.bincount(x["market"][q], minlength=len(x.meta))
            for market, block in zip(x.labels, np.split(q, sizes.cumsum()[:-1])):
                rows.append(dict(market=market, sample=section, age=age, side=SIDES[s], period=period,
                                 proxy_n=x[SIDES[s]+"_proxy"][block].sum(), **end_stats(x, block, s)))
    write(pd.DataFrame(rows), "market_exits.csv.gz")


def risk_from_dates():
    table = pd.read_csv(OUT / "stays.csv", float_precision="round_trip", low_memory=False,
                        usecols=["market", "asset_class", "L", "start", "end",
                        "age", "side", "proxy_atr", "lasting60", "from_record_s20", "from_record_s60"])
    table = table[table.L == 252]
    risks, post = [], []
    for (market, side), data in table.groupby(["market", "side"]):
        for period in ("all", "since_2000"):
            f = data[data.start >= ("2000" if period == "since_2000" else "1975")]
            ages = f.age.to_numpy()
            done = f.end.notna().to_numpy()
            proxy = f.proxy_atr.to_numpy().astype(bool)
            tag = dict(market=market, asset_class=data.asset_class.iat[0], side=side, period=period)
            for bucket, left, right in zip(BUCKETS, [1, 6, 11, 21, 41], [5, 10, 20, 40, 10**8]):
                # A censored age contributes exposure only through the prior session.
                lived = np.minimum(ages, right) - left + 1 - ((~done) & (ages <= right))
                exposed = np.maximum(0, lived)
                exits = done & (ages >= left) & (ages <= right)
                risks.append(dict(**tag, bucket=bucket, reached=(ages >= left).sum(),
                                  exposure=exposed.sum(), exits=exits.sum(),
                                  proxy_reached=(proxy & (ages >= left)).sum(),
                                  proxy_exposure=exposed[proxy].sum(), proxy_exits=(proxy & exits).sum()))
            for age, minimum in (("all", 1), ("21+", 21), ("45+", 45)):
                sub = f[done & (ages >= minimum)]
                row = dict(**tag, age=age, ended=len(sub), proxy_n=sub.proxy_atr.sum(),
                           full60=sub.lasting60.count(), lasting60=sub.lasting60.mean())
                for h in (20, 60):
                    col = sub[f"from_record_s{h}"].dropna()
                    row.update({f"n{h}": col.count(), f"median_s{h}": col.median(), f"mean_s{h}": col.mean()})
                post.append(row)
    base = pd.DataFrame(risks)
    keys = ["asset_class", "side", "bucket", "period"]
    measures = ["reached", "exposure", "exits", "proxy_reached", "proxy_exposure", "proxy_exits"]
    levels = pd.concat([base, base.assign(asset_class="All")], ignore_index=True)
    agg = levels.groupby(keys)[measures].sum()
    observed = pd.read_csv(OUT / "hazard.csv").set_index(keys)
    pd.testing.assert_frame_equal(agg[measures[:3]], observed[measures[:3]].sort_index())
    # Keep row order identical to the frozen run. This is safe on repeated runs.
    observed = observed[measures[:3]+["exit_hazard"]].join(agg[measures[3:]])
    base["exit_hazard"] = base.exits / base.exposure
    write(observed.reset_index(), "hazard.csv")
    write(base, "market_hazard.csv.gz")
    write(pd.DataFrame(post), "market_after_end.csv.gz")


if __name__ == "__main__":
    risk_from_dates()
    end_details(Study())
