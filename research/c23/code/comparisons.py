"""Supplemental display of the frozen samples. No extra hypothesis tests.

The headline file shows controls by class. This file supplies distributions
for every market, including the day-weighted counterfactual, plus the currency
clock check with the same month-vote conventions as the control tables.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from build import Study
from headline import pool, shape, month_weights
from panel import H, SIDES, K, YEARS, write


def by_market(x):
    rows = []
    for mid, market in enumerate(x.labels):
        meta = x.meta.iloc[mid]
        q = np.arange(int(meta.offset), int(meta.offset + meta.n), dtype=np.int32)
        groups = {}
        for name, arm in [("B_days", "daily"), ("B", "once")]:
            for k in K:
                for s in SIDES:
                    all_q = x.cases[name, str(k), "reached", arm, s]
                    groups[name, k, s] = all_q[np.searchsorted(all_q, q[0]):np.searchsorted(all_q, q[-1]+1)]
        for era in YEARS[:2]:
            for h in H:
                controls = {mode: pool(x, q, h, era, 1, mode) for mode in ("base", "match")}
                for s in SIDES:
                    # Within one market the ordinary-day distribution is
                    # independent of k. Repeat explicitly for straightforward joins.
                    ordinary = shape(x, q[x.valid(q, h, era)], s, h, controls=True)
                    for k in K:
                        spec = dict(market=market, period=era, side=SIDES[s], k=k, h=h)
                        cases, days = (groups[t, k, s] for t in ("B", "B_days"))
                        obs = cases[x.valid(cases, h, era)]
                        dates = days[x.valid(days, h, era)]
                        rows.append(dict(**spec, sample="all_in_zone_days", **shape(x, dates, s, h)))
                        rows.append(dict(**spec, sample="base", covered=len(obs), **ordinary))
                        idx, w, ok = controls["match"](obs)
                        rows.append(dict(**spec, sample="match", covered=ok.sum(),
                                         **shape(x, idx, s, h, w, True)))
                        if not ok.all():
                            rows.append(dict(**spec, sample="matched_stays", **shape(x, obs[ok], s, h)))
        if mid % 25 == 0:
            print("Market comparators", mid, market, flush=True)
    write(pd.DataFrame(rows), "market_controls.csv.gz")


def fx_clocks(x):
    """Currency clustering in the two pre-specified samples, no date hunting."""
    ledger = []
    rows = []
    ids = np.arange(len(x["market"]), dtype=np.int32)
    for group in ("FX_pairs", "USD_pairs", "FX_crosses"):
        subset = ids[x.in_scope(ids, group)]
        for clock in ("all", "NY17"):
            tape = subset if clock == "all" else subset[x["ny17"][subset]]
            for period in YEARS:
                history = tape[x.period(tape, period)]
                src = sorted(set(x["segment"][history]))
                if not len(history):
                    continue
                for h in (2, 5, 10, 20):
                    daily = tape[x.valid(tape, h, period)]
                    # Own-market controls on the stated clock only.
                    control = {}
                    for mode in ("base", "match"):
                        q = daily
                        if mode == "match":
                            q = q[x["outside"][q] & (x["bin"][q] >= 0)]
                        key = x["market"][q].astype(int)
                        if mode == "match":
                            key = key*9 + x["bin"][q]
                        n = np.bincount(key, minlength=9*len(x.meta))
                        for s in SIDES:
                            y = np.bincount(key, weights=(x["r"+str(h)][q]*s > 0).astype(float),
                                            minlength=len(n))
                            control[mode, s] = y / np.where(n, n, np.nan)
                    for s in SIDES:
                        for k in K:
                            a = x.cases["B", str(k), "reached", "once", s]
                            keep = x.in_scope(a, group) & x.valid(a, h, period)
                            if clock == "NY17":
                                keep &= x["ny17"][a]
                            q = a[keep]
                            months = x["month"][q]
                            dollar = x.in_scope(q, "USD_pairs")
                            votes = dict(stays=np.ones(len(q)), one_per_month=month_weights(months))
                            if group == "FX_pairs":
                                votes["one_per_USD_month"] = month_weights(months, dollar)
                            y = (x["r"+str(h)][q]*s > 0).astype(float)
                            mkt = x["market"][q].astype(int)
                            pair = x["bin"][q]
                            normal = control["base", s][mkt]
                            matched = np.where(pair >= 0, control["match", s][mkt*9+pair], np.nan)
                            ok = np.isfinite(matched)
                            base = dict(population=group, clock=clock, period=period, side=SIDES[s], k=k, h=h,
                                        source="/".join(src), start_year=x["year"][history].min())
                            for weighting, w in votes.items():
                                row = dict(**base, weighting=weighting, **shape(x, q, s, h, w))
                                if len(q):
                                    row.update(base=np.average(normal, weights=w),
                                               matched_n=ok.sum(), matched_weight=w[ok].sum())
                                if ok.any():
                                    row.update(match=np.average(matched[ok], weights=w[ok]),
                                               matched_excess=np.average(y[ok]-matched[ok], weights=w[ok]))
                                rows.append(row)
                            if group == "FX_pairs" and period == "all" and k == 45 and h == 10:
                                for j, (i, day) in enumerate(zip(q, x.date(q))):
                                    ledger.append(dict(**base, market=x.labels[mkt[j]], segment=x["segment"][i],
                                                       market_start=x.meta.start.iat[mkt[j]],
                                                       date=day, month=day[:7], usd_pair=int(dollar[j]),
                                                       proxy_to_entry=int(x[SIDES[s]+"_proxy"][i]),
                                                       weight_month=votes["one_per_month"][j],
                                                       weight_USD_month=votes["one_per_USD_month"][j],
                                                       turn_move_pct=s*x["native10"][i], turn_move_s=s*x["r10"][i],
                                                       bounce=y[j], normal=normal[j], matched=matched[j]))
    write(pd.DataFrame(rows), "fx_clock.csv.gz")
    write(pd.DataFrame(ledger), "fx_dates.csv.gz")


if __name__ == "__main__":
    study = Study()
    fx_clocks(study)
    by_market(study)
