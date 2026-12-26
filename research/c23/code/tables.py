"""Descriptive scans and all thin combinations. Inference lives in guard.py."""
from __future__ import annotations

import csv
import gzip
from functools import lru_cache
import io
from math import comb

import numpy as np
import pandas as pd

from build import Study
from durations import eff
from panel import OUT, SIDES, YEARS, H, K, WORK, MARGIN, load, range_arrays, runs, write


def average(a):
    a = a[np.isfinite(a)]
    return a.mean() if len(a) else np.nan


def summary(x, idx, side, h, era="all"):
    """Quote and turn signs kept separate. Difference vs matches only on coverage."""
    a = idx[x.valid(idx, h, era)]
    r = x["r"+str(h)][a]
    n = len(a)
    row = dict(n=n, proxy_n=x[SIDES[side]+"_proxy"][a].sum(), first_case_year=x["year"][a].min() if n else None)
    if not n:
        return row
    months, n_eff = eff(x["month"][a])
    native = x["native"+str(h)][a]
    actual_units = x.units[x["market"][a]]
    one = (actual_units == actual_units[0]).all()
    turned = side*r > 0
    row.update(months=months, effective_n=n_eff, up=(r > 0).sum(), down=(r < 0).sum(),
               flat=(r == 0).sum(), up_share=(r > 0).mean(), bounce=turned.mean(),
               continuation=(side*r < 0).mean(), median_s=np.median(r), mean_s=r.mean(),
               mean_turn_s=side*r.mean(), median_turn_s=side*np.median(r),
               median_best_s=np.median(x["best"+str(h)][a]),
               median_worst_s=np.median(x["worst"+str(h)][a]),
               best_path_s=x["best"+str(h)][a].max(), worst_path_s=x["worst"+str(h)][a].min(),
               unit=actual_units[0] if one else "mixed",
               median_move=np.median(native) if one else np.nan,
               mean_move=np.mean(native) if one else np.nan)
    for kind in ("base", "match"):
        c = x.control(a, h, era, kind, side)
        u = x.control(a, h, era, kind, 1)
        mu = x.control(a, h, era, kind, side, "mean")
        row.update({kind+"_covered": np.isfinite(c).sum(), kind+"_up": average(u),
                    kind+"_bounce": average(c), kind+"_excess": average(turned-c),
                    kind+"_mean_s": average(mu), kind+"_excess_s": average(side*(r-mu))})
    return row


def end_stats(x, idx, side):
    months, effective = eff(x["month"][idx])
    row = dict(n=len(idx), months=months, effective_n=effective)
    for k in ("end5", "end10", "end20", "end60", "confirmed5", "confirmed10",
              "new5", "new10", "further", "beyond"):
        a = x[SIDES[side]+"_"+k][idx]
        good = np.isfinite(a)
        row[k+"_n"] = good.sum()
        row[k] = average(a)
        if k == "beyond":
            conditional = a[x[SIDES[side]+"_further"][idx] == 1]
            row["mean_beyond_if_break_s"] = average(conditional)
            subset = conditional[np.isfinite(conditional)]
            row["median_beyond_if_break_s"] = np.median(subset) if subset.size else np.nan
    return row


def sensitivity_proxy(x):
    """Reconstruct only the ATR flags used up to each sensitivity signal.

    Entry dates stay fixed. Non-ATR rules never use the calibrated proxy.
    """
    specs = {k[:2] for k in x.grid if k[2] == "grace"}
    used = {(length, cut, s): np.zeros(len(x["market"]), bool)
            for length, cut in specs for s in SIDES}
    for name, meta in x.meta.iterrows():
        start = int(meta.offset)
        f = load(name, meta)
        cal = pd.read_csv(WORK / "atr" / (name+".csv"), float_precision="round_trip")
        assert list(cal.date) == f.date.dt.strftime("%Y-%m-%d").tolist()
        f["atr"] = cal.atr
        proxy = np.r_[0, cal.is_proxy.cumsum().to_numpy()]
        arrays = {n: range_arrays(f, n) for n in set(t[0] for t in specs)}
        for (length, cut, side), arr in used.items():
            pos, atr = arrays[length]
            r = runs(pos, side, cut, "grace", f.block.to_numpy(), atr)
            arr[start:start+len(f)] = (r.start >= 0) & (proxy[1:] > proxy[np.maximum(0, r.start)])
    return used


def common_horizon(x, key, idx, h, era):
    """C pairs and intersections retain joint horizon coverage on all arms."""
    section, age, signal, arm, s = key
    if not section.startswith("C") or not arm.startswith(("paired_", "common_")):
        return idx
    labels = (["paired_ma5", "paired_bar"] if arm.startswith("paired_") else
              ["common_ma5", "common_bar", "common_both", "common_neither", "common_no_wait"])
    valid = np.ones(len(idx), bool)
    starts = x[SIDES[s]+"_start"]
    for name in labels:
        other = x.cases[section, age, signal, name, s]
        assert np.array_equal(starts[idx], starts[other])
        valid &= x.valid(other, h, era)
    return idx[valid]


def all_tests(x):
    rows, ends = [], []
    for (section, age, signal, arm, s), idx in x.cases.items():
        if section in ("B", "B_days", "B_bucket"):
            for group in (x.population if section == "B" else ["All"]):
                q = idx[x.in_scope(idx, group)]
                for period in YEARS[:2]:
                    a = q[x.period(q, period)]
                    ends.append(dict(sample=section, age=age, side=SIDES[s], population=group,
                                     period=period, proxy_n=x[SIDES[s]+"_proxy"][a].sum(),
                                     **end_stats(x, a, s)))
        for era in YEARS:
            cases = idx[x.period(idx, era)]
            row = dict(section=section, age=age, side=SIDES[s], signal=signal,
                       arm=arm, period=era, cases=len(cases))
            if section.startswith("C"):
                which = SIDES[s]+("_fail_live" if section == "C_live" else "_new10")
                pair = common_horizon(x, (section, age, signal, arm, s), idx, 10, era)
                fail = x[which][pair[x.valid(pair, 10, era)]]
                row.update(failure_n=np.isfinite(fail).sum(), failure10=average(fail))
            for h in H:
                if h == 60 and section.startswith("C"):
                    continue
                pair = common_horizon(x, (section, age, signal, arm, s), idx, h, era)
                rows.append(dict(**row, h=h, **summary(x, pair, s, h, era)))
    table = pd.DataFrame(rows)
    keys = ["section", "age", "side", "signal", "period", "h"]
    for section, positive, negative in [("E", "with", "without"), ("D_price", "with", "without"),
                                        ("E_any", "first_hit", "observable")]:
        sel = table.section == section
        pos = table.loc[sel & (table.arm == positive)].set_index(keys)
        neg = table.loc[sel & (table.arm == negative)].set_index(keys).reindex(pos.index)
        known = neg.cases if section == "E_any" else neg.cases+pos.cases
        loc = sel & (table.arm == positive)
        table.loc[loc, "observed_cases"] = known.to_numpy()
        table.loc[loc, "frequency"] = (pos.cases/known).to_numpy()
        if section != "E_any":
            for field in ["bounce", "base_excess", "match_excess", "mean_turn_s"]:
                table.loc[loc, field+"_vs_without"] = (pos[field]-neg[field]).to_numpy()
    # The raw-arm sample can differ from a joint pair after horizon censoring.
    # Only the contrast file carries inference. Identify its components here.
    table.insert(0, "status", "scan")
    component = (((table.section == "B") & table.age.isin(["1", "45"])) |
                 ((table.section == "C") & (table.age == "21+") &
                  table.arm.isin(["paired_ma5", "paired_bar"])) |
                 ((table.section == "E") & (table.signal == "season_for")))
    primary = component & (table.period == "all") & table.h.isin([2, 5, 10])
    table.loc[primary, "status"] = "primary_arm" if MARGIN == .5 else "check_arm"
    table.loc[table.section == "D", "proxy_n"] = 0
    write(table, "tests.csv")
    write(pd.DataFrame(ends), "age_exits.csv")
    counts = []
    proxy = sensitivity_proxy(x)
    for (L, zone, rule, test, arm, side), idx in x.grid.items():
        for era in YEARS:
            for h in (2, 5, 10, 20, 60):
                if h == 60 and test != "B":
                    continue
                data = summary(x, idx, side, h, era)
                # Only 252/10 has the same matched control population.
                data = {k: v for k, v in data.items() if not k.startswith("match")}
                data["proxy_n"] = (proxy[L, zone, side][idx[x.valid(idx, h, era)]].sum()
                                   if rule == "grace" else 0)
                counts.append(dict(L=L, zone_pct=zone, rule=rule, section=test,
                                   arm=arm, side=SIDES[side], period=era, h=h, **data))
    write(pd.DataFrame(counts), "sensitivity.csv.gz")


@lru_cache(maxsize=200000)
def chance(n, y, p):
    """Exact two-sided binomial tail by probability ordering."""
    if not n or not np.isfinite(p):
        return ""
    pr = [comb(n, i)*p**i*(1-p)**(n-i) for i in range(n+1)]
    return f"{min(1, sum(prob for prob in pr if prob <= pr[y]*(1+1e-10))):.6g}"


def compact(vals):
    return " ".join(f"{z:.5g}" if np.isfinite(z) else "NA" for z in vals)


def thin(x):
    """One row per market/arm. Corresponding fields use the exact same date order."""
    with gzip.GzipFile(OUT / "thin.csv.gz", "wb", mtime=0, compresslevel=6) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["market", "start_year", "source", "proxy_n", "side", "section", "age", "signal", "arm", "period",
                             "n", "months", "unit", "dates"] + [
                                 field+str(h) for h in H
                                 for field in ("move", "s", "bounce_n", "observed", "base", "p")])
            dates = x["day"].astype("datetime64[D]").astype(str)
            starts = np.array([int(t[:4]) for t in x.meta.start])
            sources = x.meta.segments.to_numpy()
            # One case per stay. Exclude the deliberately day-weighted counterfactual.
            for (section, age, signal, arm, side), idx in x.cases.items():
                if section == "B_days" or arm == "observable":
                    continue
                for era in YEARS:
                    q = idx[x.period(idx, era)]
                    ids = x["market"][q]
                    pos, n = np.unique(ids, return_counts=True)
                    ends = np.cumsum(n)
                    for j in np.flatnonzero((n >= 2) & (n <= 9)):
                        m = pos[j]
                        a = q[ends[j]-n[j]:ends[j]]
                        start_year = max(starts[m], {"since_2000": 2000, "2016_2026": 2016}.get(era, 0))
                        row = [x.labels[m], start_year, sources[m],
                               0 if section == "D" else x[SIDES[side]+"_proxy"][a].sum(),
                               SIDES[side], section, age, signal, arm, era,
                               len(a), len(np.unique(x["month"][a])), x.units[m], " ".join(dates[a])]
                        for h in H:
                            ok = x.valid(a, h, era)
                            vals = np.where(ok, x["r"+str(h)][a], np.nan)
                            actual = np.where(ok, x["native"+str(h)][a], np.nan)
                            wins = int((side*vals > 0).sum())
                            total = int(ok.sum())
                            base = float(x.control(a[:1], h, era, "base", side)[0])
                            row.extend((compact(actual), compact(vals), wins, total,
                                        f"{base:.6g}" if np.isfinite(base) else "",
                                        chance(total, wins, base)))
                        writer.writerow(row)


if __name__ == "__main__":
    study = Study()
    all_tests(study)
    thin(study)
