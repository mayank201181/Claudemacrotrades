"""Calendar-clustered replay and common-shift inference. See frozen.md."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata, binomtest

from .design import all_tests, TENORS
from .instruments import SPLIT, CLASSES, spec
from .sources import START, END, stamp

SEED, DRAWS = 20261227, 2000
CAL = pd.bdate_range(START, END)
SHIFT = np.random.default_rng(SEED).choice(np.arange(1, len(CAL)), size=DRAWS, replace=False)
ERA = CAL >= SPLIT
NAN = float("nan")


def precise(value):
    """Restore the ten-decimal increment precision of instruments.combine.

    Subtracting cumulative sums can turn exact ties into tiny signed numbers.
    Apply this only to scoring, never to event selection.
    """
    return np.round(value, 10)


def bh(p):
    p = np.asarray(p, dtype=float)
    i = np.argsort(p, kind="stable")
    adj = p[i] * len(p) / np.arange(1, len(p)+1)
    q = np.empty_like(p)
    q[i] = np.minimum.accumulate(adj[::-1])[::-1].clip(0, 1)
    return q


def percentile_scores(y, era):
    """Centred Wilcoxon scores. The sign and all null dates are fixed ex ante."""
    r = np.full(len(y), np.nan)
    for period in (False, True):
        take = (era == period) & np.isfinite(y)
        n = int(take.sum())
        if n:
            r[take] = (rankdata(precise(y[take])) - .5 * (n + 1)) / n * np.sqrt(12)
    return r


def shift_test(dates, universe, cases, sign, contributors=None):
    """Rotate all markets by exactly the same weekday offsets, preserving clusters.

    No growing, nearest-neighbour or interpolated calendar. Missing matches give
    no score. A rotation without overlap counts against rejection.
    """
    when = CAL.get_indexer(dates)
    if (when < 0).any() or len(when) != len(np.unique(when)):
        raise ValueError("Not one observation per business date")
    score = np.full(len(CAL), np.nan)
    score[when] = percentile_scores(sign * universe, ERA[when])
    idx = CAL.get_indexer(cases)
    if len(idx) != len(np.unique(idx)) or np.any(idx < 0):
        raise ValueError("Case dates are not unique")
    if not len(idx):
        return np.nan, np.full(DRAWS, np.nan), 1., DRAWS, 0, np.empty(0)
    empirical = score[idx].copy()
    selectors = (SHIFT[:, None] + idx[None, :]) % len(CAL)
    if contributors is None:
        shifted = score[selectors]
    else:
        # Keep the set of firing instruments fixed. At both observed and
        # shifted dates, average their centred rank scores before inference.
        total = np.zeros((DRAWS + 1, len(idx)))
        count = np.zeros_like(total, dtype=np.int16)
        for item, normal, hit in contributors:
            supported = CAL.get_indexer(normal.index)
            vals = np.full(len(CAL), np.nan)
            vals[supported] = percentile_scores(item["sign"] * normal.y.to_numpy(), ERA[supported])
            loc = cases.get_indexer(hit.index)
            sample = vals[np.vstack([idx[None, loc], selectors[:, loc]])]
            count[:, loc] += np.isfinite(sample)
            total[:, loc] += np.nan_to_num(sample)
        total[count == 0] = np.nan
        total /= np.maximum(count, 1)
        empirical, shifted = total[0], total[1:]
    if not np.isfinite(empirical).all():
        raise ValueError("Unobserved event in inferred sample")
    actual = empirical.sum() / np.sqrt(len(idx))
    n = np.isfinite(shifted).sum(axis=1)
    null = np.nansum(shifted, axis=1) / np.sqrt(np.maximum(n, 1))
    null[n == 0] = np.nan
    extreme = (~np.isfinite(null)) | (np.abs(null) >= abs(actual) - 1e-12)
    count = int(extreme.sum())
    p = (1 + count) / (DRAWS + 1)
    return actual, null, p, count, int((n > 0).sum()), empirical


def matched(y, state, active, cases):
    """Stratum median among other days, with no filling across eras."""
    out = np.full(len(cases), np.nan)
    n = np.zeros(len(cases), dtype=int)
    for bucket in np.unique(state[cases]):
        donors = (state == bucket) & np.isfinite(y) & ~active
        ix = state[cases] == bucket
        n[ix] = int(donors.sum())
        if n[ix][0] >= 5:
            out[ix] = np.median(y[donors])
    return out, n


def classify(r):
    passed = r["q"] <= .10 and r["edge"] > 0
    both = min(r["pre_n"], r["post_n"]) >= 10 and min(r["pre_edge"], r["post_edge"]) > 0
    beats = r["matched_n"] >= max(10, .8 * r["n"]) and r["matched_edge"] > 0
    points = int(passed) + int(both) + int(beats)
    reversed_ = (r["post_n"] >= 10 and r["post_gross_edge"] < 0 and
                 (r["pre_gross_edge"] > 0 or r["gross_edge"] < 0))
    if r["n"] < 10:
        grade = "C"
    elif reversed_:
        grade = "D"
    else:
        grade = "A" if points == 3 else "B" if points == 2 else "C"
    return dict(grade=grade, pass_cut=bool(passed), holds=bool(both), beats_match=bool(beats))


def med(values):
    return float(np.median(values)) if len(values) else NAN


def avg(values):
    return float(np.mean(values)) if len(values) else NAN


def summary(y, fees, baseline, costs, side, controls):
    """Quote medians are always unflipped. Edges pay the full event cost."""
    normal = med(baseline)
    net = precise(side * y - fees)
    normwin = precise(side * baseline - costs) > 0
    paired = np.isfinite(controls)
    return dict(n=len(y), median=med(y), normal=normal, normal_n=len(baseline),
                cost=med(fees), net=med(net), gross_edge=precise(side*(med(y) - normal)),
                edge=precise(med(net) - side*normal), positive_n=int((net > 0).sum()),
                hit=avg(net > 0), base_rate=avg(normwin), matched_n=int(paired.sum()),
                matched=med(controls[paired]), matched_edge=precise(med(net[paired] - side*controls[paired])))


def stress(gain, years, normal, byear):
    if not len(years):
        return dict(best_years="", drop_best_n=0, drop_best_edge=NAN,
                    drop_crises_n=0, drop_crises_edge=NAN)
    annual = [(precise(gain[years == yr].sum()), yr) for yr in np.unique(years)]
    best = [v[1] for v in sorted(annual, key=lambda a: (-a[0], a[1]))[:2]]
    out = {"best_years": "|".join(map(str, best))}
    for label, remove in [("drop_best", best), ("drop_crises", [2008, 2020])]:
        stay = ~np.isin(years, remove)
        out[label + "_n"] = int(stay.sum())
        out[label + "_edge"] = precise(med(gain[stay]) - med(normal[~np.isin(byear, remove)]))
    return out


def judgement(r):
    """Present the locked comparisons in words. No effect on scores or grades."""
    if r["grade"] in ("A", "B"):
        return ""
    target = r["target"]
    names = {"future_rho": "stock-bond correlation", "stock_risk": "daily S&P 500 move size",
             "rate_risk": "daily US 10y move size", "cover_z": "relative auction cover",
             "tail_z": "relative auction tail", "HY": "high-yield spreads", "USD9": "the dollar basket",
             "gap": "the gap", "curve": "the curve measure", "spread": "the spread",
             "CuAu": "copper relative to gold", "DE2s10s": "the German 2s10s slope"}
    label = names.get(target, target.replace("spot", " physical price"))
    aim = (f"a {'rise' if r['sign'] > 0 else 'fall'} in {label}" if r["scope"] == "single"
           else "a move in the stated direction across issuers")
    if not r["n"]:
        if not r["eligible"]:
            return (f"The hypothesis was {aim}. Zero dates have both valid history and a complete "
                    "outcome. There is no evidence either way.")
        return (f"The hypothesis was {aim}. Of {r['anchors']} qualifying dates, none has a complete "
                f"outcome. The {r['normal_n']} ordinary observations alone cannot settle it.")
    unit = r["unit"]
    def value(key):
        if not np.isfinite(r[key]):
            return "unavailable"
        tag = {"%":"%", "rho":""}.get(unit, " " + unit)
        return ("0" if abs(r[key]) < 1e-10 else f"{r[key]:+.3g}") + tag
    subject = (f"The hypothesis was {aim}. The median was {value('median')} against "
               f"{value('normal')} normally.")
    if r["metric"] == "move":
        subject += f" {r['positive_n']} of {r['n']} cleared cost."
    if r["grade"] == "D":
        broken = (f"Since 2019 the gross advantage was {value('post_gross_edge')} on "
                  f"{r['post_n']} dates, against the hypothesis.")
    elif r["n"] < 10:
        broken = f"Only {r['n']} dates finished, with shift p {r['p']:.4f}."
    elif not r["holds"]:
        broken = (f"Early and late advantages were {value('pre_edge')} and {value('post_edge')} "
                  f"on {r['pre_n']} and {r['post_n']} dates.")
    elif not r["beats_match"]:
        broken = f"The matched advantage was {value('matched_edge')} on {r['matched_n']} dates."
    else:
        broken = f"The adjusted probability was {r['q']:.3f}."
    support = next((f"{name} was {value(key)}." for name, key in
                    [("The matched advantage", "matched_edge"),
                     ("The advantage without 2008 and 2020", "drop_crises_edge"),
                     ("The early advantage", "pre_edge"), ("The later advantage", "post_edge")]
                    if r[key] > 0), "Neither era, the matches nor the crisis exclusion supported it.")
    return f"{subject} {broken} {support}"


def date_strings(days):
    return pd.DatetimeIndex(days).strftime("%Y-%m-%d").to_numpy()


def evaluate(info, base, hit, out, contributors=None):
    """Score a single predeclared comparison. Both input indices are calendar dates."""
    sign = info["sign"]
    d, ref = pd.DatetimeIndex(hit.index), pd.DatetimeIndex(base.index)
    y, fees, match = (hit[k].to_numpy(float) for k in ("y", "cost", "control"))
    u, costs = base.y.to_numpy(float), base.cost.to_numpy(float)
    r = dict(info)
    r.update(summary(y, fees, u, costs, sign, match))
    for tag, choose in [("pre", False), ("post", True)]:
        take, group = (d >= SPLIT) == choose, (ref >= SPLIT) == choose
        part = summary(y[take], fees[take], u[group], costs[group], sign, match[take])
        r.update({tag + "_" + k: v for k, v in part.items()})
    r.update(stress(precise(sign*y - fees), d.year.to_numpy(), sign*u, ref.year.to_numpy()))
    t, dist, p, count, support, scores = shift_test(ref, u, d, sign, contributors)
    r.update(first=stamp(d[0]) if len(d) else "", last=stamp(d[-1]) if len(d) else "",
             z_median=med(hit.z.to_numpy()), statistic=t, p=p, exceed=count, usable_draws=support,
             draws=DRAWS, case_sha256=sha256("|".join(date_strings(d)).encode()).hexdigest())
    out.rows.append(r)
    out.extreme += ~np.isfinite(dist) | (np.abs(dist) >= abs(t) - 1e-12)
    out.maximum = np.fmax(out.maximum, np.abs(dist))
    if len(y):
        hit = hit.copy()
        hit["test"] = info["test"]
        hit["net"] = precise(sign * y - fees)
        hit["rank"] = scores
        hit["excess"] = precise(hit.net - np.where(d < SPLIT, sign * r["pre_normal"], sign * r["post_normal"]))
        out.tape.append(hit)
    return r


class Results:
    def __init__(self):
        self.rows, self.tape, self.live = [], [], []
        self.extreme = np.zeros(DRAWS, dtype=int)
        self.maximum = np.zeros(DRAWS)
        self.pools = defaultdict(list)

    def final(self):
        for q, r in zip(bh([r["p"] for r in self.rows]), self.rows):
            r["q"] = q
            r.update(classify(r))
            r["why"] = judgement(r)
        df = pd.DataFrame(self.rows)
        if df.test.duplicated().any():
            raise ValueError("Duplicate test")
        return df


def grouping(test, role, h):
    # Date-balanced pooled rows only for economically commensurate outcomes.
    if test.family == "curve" and test.market.split("_")[-1] in TENORS:
        return "curve", "all_" + test.market.split("_")[-1], test.rule, role, h
    if test.family in ("auction", "supply"):
        return test.family, "all_nominal", test.rule, role, h
    return None


def pool_tests(results):
    for (family, market, rule, role, h), rows in sorted(results.pools.items()):
        info = dict(rows[0][0])
        if len(rows) < 2:
            raise ValueError("Single-instrument pool")
        if len({r[0]["unit"] for r in rows}) != 1:
            raise ValueError("Pool mixes units")
        name = f"{family}.{market}.{rule}"
        info.update(signal=name, test=f"{name}.{role}.{h}", market=market, scope="pooled",
                    sign=1, expected="in the stated direction", target=role + "_signed",
                    classes="|".join(sorted(set.union(*(set(a["classes"].split("|")) for a, _, _ in rows)))))
        # Every component is oriented to its hypothesis before averaging.
        normals, hits = [], []
        for item, b, x in rows:
            s = item["sign"]
            normals.append(b.assign(y=b.y * s))
            hits.append(x.assign(y=x.y * s, control=x.control * s))
        b = pd.concat(normals).groupby(level=0)[["y", "cost"]].mean().round(10)
        x = pd.concat(hits)
        by = x.groupby(level=0)
        v = by[["y", "cost", "control", "z"]].mean()
        v[["y", "cost", "control"]] = v[["y", "cost", "control"]].round(10)
        v["legs"] = by.size()
        v["obs"] = by.obs.max()
        v["entry"] = by.entry.min()
        v["exit"] = by.exit.max()
        v["donors"] = by.donors.min()
        v.loc[by.control.count() < v.legs, "control"] = NAN
        info.update(anchors=len(v), eligible=len(b))
        evaluate(info, b, v, results, rows)
    results.pools.clear()


def run_one(test, out):
    good, flag, chosen = test.select()
    strata = test.strata + (test.date >= SPLIT).astype(int)*10
    if not test.date.is_monotonic_increasing:
        raise ValueError("Unordered known dates")
    latest = test.latest()
    if latest is not None and test.watch:
        i, valid, fired, first = latest
        out.live.append(dict(signal=test.key, family=test.family, market=test.market,
                             condition=test.condition, obs=stamp(test.obs[i]), date=stamp(test.date[i]),
                             z=test.z[i] if valid else NAN, valid=valid, active=fired, new_case=first,
                             assets=list(test.instruments), target=test.targets[0].name))
    for j, arm in enumerate(test.targets):
        roles = {"curve": ("curve", "yield", "equity", "dollar"), "auction": ("yield",),
                 "supply": ("demand",)}
        role = roles[test.family][j] if test.family in roles else arm.name
        groups = sorted({spec(k).group for k in (*test.instruments, *arm.grid.keys)})
        if "TTF_USD" in test.instruments:
            groups = sorted(set(groups) | {"FX"})
        for h in test.horizons:
            y, cost, start, end = arm.outcomes(test.date, h)
            eligible = good & np.isfinite(y) & np.isfinite(cost)
            y = precise(np.where(eligible, y, np.nan))
            cost = precise(cost)
            ix = chosen[eligible[chosen]]
            control, donors = matched(y, strata, flag, ix)
            b = pd.DataFrame({"y": y[eligible], "cost": cost[eligible]}, index=test.date[eligible])
            v = pd.DataFrame(dict(obs=test.obs[ix], entry=start[ix], exit=end[ix], z=test.z[ix],
                                  y=y[ix], cost=cost[ix], control=control, donors=donors,
                                  legs=1), index=test.date[ix])
            info = dict(test=f"{test.key}.{arm.name}.{h}", signal=test.key, family=test.family,
                        scope="single", market=test.market, rule=test.rule, condition=test.condition,
                        role=role, target=arm.name, horizon=h, sign=arm.sign, unit=arm.unit,
                        expected="higher" if arm.sign > 0 else "lower", classes="|".join(groups),
                        anchors=len(chosen), eligible=len(b), metric=arm.mode)
            evaluate(info, b, v, out)
            key = grouping(test, role, h)
            if key:
                out.pools[key].append((info, b, v))


def research(book, auctions):
    result = Results()
    for i, signal in enumerate(all_tests(book, auctions)):
        run_one(signal, result)
        if i % 50 == 0:
            print(f"{i} signals, {len(result.rows)} comparisons", flush=True)
    pool_tests(result)
    df = result.final()
    cases = pd.concat(result.tape).rename_axis("date").reset_index()
    if cases.duplicated(["test", "date"]).any():
        raise ValueError("Double count")
    return df, cases, pd.DataFrame(result.live), pd.DataFrame(dict(
        draw=range(1, DRAWS + 1), shift_weekdays=SHIFT,
        as_or_more_extreme=result.extreme, max_abs_stat=result.maximum))
