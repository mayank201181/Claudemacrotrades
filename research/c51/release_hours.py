"""Secondary clock diagnostic. Hourly direct quotes cannot isolate two Swedish releases a minute apart."""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from .design import DAYS, NY, cost, event_index, frame, label, split_of, uncertain_clock
from .inference import PERIODS, cluster, filter_period, mean, median


def cuts(r):
    """Return price-stamp boundaries. Hour bars are labelled at their start by the vendor."""
    i = event_index(r)
    if not i or not r["hour"] or i >= len(DAYS) or uncertain_clock(r):
        return
    news = pd.Timestamp(f"{r['news']} {r['hour']}", tz=r["zone"]).tz_convert("UTC")
    floor = news.floor("h")
    start, last = (d.tz_localize(NY).replace(hour=17).tz_convert("UTC") for d in DAYS[[i - 1, i]])
    if floor < start or floor + pd.Timedelta(hours=1) > last:
        return
    return (start, floor, floor + pd.Timedelta(hours=1), last)


def slices(engine, r, quotes, sgn):
    i = event_index(r)
    bounds = cuts(r)
    if not bounds:
        return {}
    c = r["currency"]
    norm = engine.book(c).scale[i]
    if not np.isfinite(norm):
        return {}
    out = {}
    for name, j, k in [("before", 0, 1), ("release_hour", 1, 2), ("after_hour", 2, 3), ("day", 0, 3)]:
        a, b = bounds[j], bounds[k]
        p0, p1 = quotes.get(a, np.nan), quotes.get(b, np.nan)
        if not np.isfinite(p0 + p1):
            continue
        gross = -sgn * 10000 * np.log(p1 / p0)
        budget = cost(c, "main")
        out[name] = dict(
            first=label(i),
            stage=name,
            sign=sgn,
            start_utc=a.isoformat(),
            end_utc=b.isoformat(),
            gross_bp=gross,
            cost_bp=budget,
            net_bp=gross - budget,
            z=gross / norm,
            net_z=(gross - budget) / norm,
            normal_bp=norm,
        )
    return out


def measure(engine, quotes, events, controls):
    rows = []
    by_id = engine.terms_by_id
    matches = defaultdict(list)
    for r in controls:
        if r["test"] == "NO.news":
            matches[r["id"]].append(r["comparator"])
    changes = {r["id"]: r["sign"] for r in events if r["test"] == "NO.news"}
    changes.update(
        {r["id"]: int(r["sign"]) for r in engine.terms if r["currency"] == "SEK" and int(r["sign"])}
    )
    for tag, sgn in changes.items():
        r = by_id[tag]
        c = r["currency"]
        if c == "NOK" and r["firm_news"] != "yes":
            continue
        i = event_index(r)
        prices = quotes.get(c, {})
        daily = slices(engine, r, prices, sgn)
        comparisons = {
            h: slices(engine, by_id[h], prices, sgn) for h in matches[tag] if by_id[h]["firm_news"] == "yes"
        }
        for stage, item in daily.items():
            keep = [u for u, x in comparisons.items() if stage in x]
            net = mean(comparisons[u][stage]["net_bp"] for u in keep) if len(keep) >= 3 else np.nan
            rows.append(
                dict(
                    id=tag,
                    pair="EUR" + c,
                    period=split_of(i, i),
                    hour=r["hour"],
                    zone=r["zone"],
                    time_basis=r["time_basis"],
                    **item,
                    n_controls=len(keep),
                    controls="|".join(keep),
                    control_net_bp=net,
                    excess_bp=item["net_bp"] - net,
                )
            )
    stats = []
    for period in PERIODS:
        for stage in ("before", "release_hour", "after_hour", "day"):
            s = filter_period([r for r in rows if r["pair"] == "EURNOK" and r["stage"] == stage], period)
            g = cluster(s, lambda x: x["gross_bp"])
            paired = [x for x in s if x["n_controls"] >= 3]
            # Avoid introducing additional thin timing claims. Keep every observation below.
            if len(g) < 10:
                continue
            stats.append(
                dict(
                    period=period,
                    stage=stage,
                    n=len(g),
                    right=sum(x > 0 for x in g.values()),
                    gross_bp=mean(g.values()),
                    median_bp=median(list(g.values())),
                    mean_z=mean(cluster(s, lambda x: x["z"]).values()),
                    cost_bp=cost("NOK", "main"),
                    net_bp=mean(cluster(s, lambda x: x["net_bp"]).values()),
                    matched_n=len({x["first"] for x in paired}),
                    paired_net_bp=mean(cluster(paired, lambda x: x["net_bp"]).values()),
                    control_net_bp=mean(cluster(paired, lambda x: x["control_net_bp"]).values()),
                    excess_bp=mean(cluster(paired, lambda x: x["excess_bp"]).values()),
                )
            )
    if rows:
        frame("release_hours", rows)
    if stats:
        frame("norway_hours", stats)
