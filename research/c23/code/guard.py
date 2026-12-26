"""Predeclared 18 contrasts, month clusters, common circular placebos and stress tests."""
from __future__ import annotations
from itertools import product

import numpy as np
import pandas as pd

from build import Study
from cases import key_pair
from panel import SIDES, YEARS, MARGIN, FUTURES, write
from durations import eff
from tables import average

DRAWS = 2000
SEED = 20261226
CUT = .10


def bh(p):
    p = np.asarray(p, dtype=float)
    order = np.argsort(p)
    q = np.minimum.accumulate((p[order]*len(p)/np.arange(1, len(p)+1))[::-1])[::-1]
    return np.minimum(q[np.argsort(order)], 1)


def arms(x, key, era="all", scope=None, drop_years=None, ny_only=False):
    test, side, h = key
    a, b = [x.cases[k] for k in key_pair(test, side)]

    def eligible(q):
        good = x.valid(q, h, era)
        if scope is not None:
            good &= scope[x["market"][q]]
        if drop_years is not None:
            good &= ~np.isin(x["year"][q], list(drop_years))
        if ny_only:
            good &= x["ny17"][q]
        return good

    ia, ib = eligible(a), eligible(b)
    if test == "C":
        assert np.array_equal(x[SIDES[side]+"_start"][a], x[SIDES[side]+"_start"][b])
        ia = ib = ia & ib
    return a[ia], b[ib]


def contrast(x, key, pair, era="all", eligible_days=None):
    test, side, h = key
    a, b = pair
    row = dict(n_a=len(a), n_b=len(b))
    if not len(a) or not len(b):
        return dict(**row, effect=np.nan)
    effects, matched, weights, clusters, years = [], [], [], [], []
    for tag, q, weight in (("a", a, 1), ("b", b, -1)):
        r = side*x["r"+str(h)][q]
        turn = (r > 0).astype(float)
        normal = x.control(q, h, era, "base", side)
        match = x.control(q, h, era, "match", side)
        if eligible_days is not None:
            normal, match = restricted_controls(x, q, side, h, eligible_days)
        z = turn-normal
        score = turn-match
        months, ne = eff(x["month"][q])
        row.update({f"months_{tag}": months, f"eff_{tag}": ne, f"raw_{tag}": turn.mean(),
                    f"base_{tag}": normal.mean(), f"match_{tag}": average(match),
                    f"matched_n_{tag}": np.isfinite(match).sum(), f"excess_{tag}": z.mean(),
                    f"matched_excess_{tag}": average(score), f"mean_s_{tag}": r.mean(),
                    f"median_s_{tag}": np.median(r), f"first_year_{tag}": x["year"][q].min(),
                    f"proxy_n_{tag}": x[SIDES[side]+"_proxy"][q].sum()})
        effects.append(z.mean())
        matched.append(score)
        weights.append(weight*(z-z.mean())/len(q))
        clusters.append(x["month"][q])
    # Pair matching is also common-sample in C.
    if test == "C":
        both = np.isfinite(matched[0]) & np.isfinite(matched[1])
        for label, score in zip(("a", "b"), matched):
            row["matched_excess_"+label] = average(score[both])
            paired_q = a if label == "a" else b
            actual = x["r"+str(h)][paired_q[both]]*side > 0
            row["match_"+label] = average(actual-score[both])
            row["matched_n_"+label] = both.sum()
        row["same_close"] = (a == b).sum()
        row["a_first"] = (a < b).sum()
        row["b_first"] = (a > b).sum()
    row["raw_gap"] = row["raw_a"]-row["raw_b"]
    row["effect"] = effects[0]-effects[1]
    row["matched_gap"] = row["matched_excess_a"]-row["matched_excess_b"]
    row["sigma_gap"] = row["mean_s_a"]-row["mean_s_b"]
    cl = np.concatenate(clusters)
    score = np.bincount(cl, weights=np.concatenate(weights))
    count = len(np.unique(cl))
    se = np.sqrt(score@score*count/(count-1)) if count > 1 else np.nan
    row.update(clusters=count, cluster_se=se, low95=row["effect"]-1.96*se, high95=row["effect"]+1.96*se)
    return row


def best_years(x, key, pair):
    """Two years contributing most toward the positive, hypothesized gap."""
    _, side, h = key
    contribution = {}
    for q, sign in zip(pair, (1, -1)):
        z = (side*x["r"+str(h)][q] > 0)-x.control(q, h, "all", "base", side)
        years = x["year"][q]
        for y in np.unique(years):
            contribution[y] = contribution.get(y, 0.0)+sign*z[years == y].sum()/len(z)
    return sorted(contribution, key=lambda y: (-contribution[y], y))[:2]


def rotations(x, key, pair, shifts):
    """All cyclic displacements by cross-correlation. No synthetic return at wrap.

    The signal times themselves move, on the valid start grid for each horizon.
    Sampling a common displacement preserves contemporaneous moves and clusters
    to the extent that trading calendars and history lengths coincide.
    """
    _, side, h = key
    a, b = pair
    score = np.zeros(len(shifts))
    weights = np.zeros(len(x["market"]))
    np.add.at(weights, a, 1/len(a))
    np.add.at(weights, b, -1/len(b))
    for row in x.meta.itertuples():
        sl = slice(int(row.offset), int(row.offset + row.n))
        r = x["r"+str(h)][sl]
        good = np.isfinite(r)
        w = weights[sl][good]
        if not w.any():
            continue
        y = (r[good]*side > 0).astype(float)
        y -= y.mean()
        corr = np.fft.irfft(np.conj(np.fft.rfft(w))*np.fft.rfft(y), n=len(y))
        assert np.isclose(corr[1], w @ np.roll(y, -1), atol=1.e-11)
        score += corr[shifts % len(y)]
    return score


def restricted_controls(x, q, side, h, universe):
    r = x["r"+str(h)]
    ids = x["market"].astype(int)
    ok = np.isfinite(r) & universe
    wins = (side*r > 0).astype(float)
    values = []
    for matched in (False, True):
        code = ids
        if matched:
            code = ids*9+x["bin"]
            ok = ok & x["outside"] & (x["bin"] >= 0)
        width = 9*len(x.meta)
        total = np.bincount(code[ok], minlength=width)
        win = np.bincount(code[ok], weights=wins[ok], minlength=width)
        mean = win/np.where(total == 0, np.nan, total)
        values.append(np.where(matched & (x["bin"][q] < 0), np.nan, mean[code[q]]))
    return values


def used_sample(x, pair):
    """Identify the actual first year and all sources of the retained arms."""
    use = np.concatenate(pair)
    if not len(use):
        return {"source": "no cases", "start_year": np.nan}
    return {"source": "/".join(sorted(set(x["segment"][use]))),
            "start_year": x["year"][use].min()}


def stress(x, key, pair, pooled):
    test, side, h = key
    tag = dict(test=test, side=SIDES[side], h=h)
    best = best_years(x, key, pair)
    scopes = [("omit_best_two", None, best, False),
              ("omit_crosses", ~x.population["FX_crosses"], None, False),
              ("omit_futures", ~np.isin(x.labels, list(FUTURES)), None, False),
              ("FX_NY17", x.population["FX_pairs"], None, True)]
    for name, mask in x.population.items():
        if name == "All":
            continue
        scopes.append(("class_"+name, mask, None, False))
        if name in x.classes:
            scopes.append(("omit_"+name, ~mask, None, False))
    for label, scope, drop, ny_only in scopes:
        selection = arms(x, key, scope=scope, drop_years=drop, ny_only=ny_only)
        controls = ~np.isin(x["year"], best) if drop else (x["ny17"] if ny_only else None)
        out = contrast(x, key, selection, eligible_days=controls)
        if label.startswith("class_") and np.isfinite(out["effect"]):
            ne = min(out["eff_a"], out["eff_b"])
            w = ne/(ne+24)
            out.update(pool_weight=w, partial_effect=w*out["effect"]+(1-w)*pooled)
        yield dict(**tag, **used_sample(x, selection), check=label, excluded_years=" ".join(map(str, drop or [])), **out)
    # Diagnostic for dependence on the retrospective proxy multiplier.
    a, b = pair
    use_a, use_b = [~x[SIDES[side]+"_proxy"][q] for q in (a, b)]
    if test == "C":
        use_a = use_b = use_a & use_b
    clean = (a[use_a], b[use_b])
    yield dict(**tag, **used_sample(x, clean), check="real_ATR_to_entry", excluded_years="", **contrast(x, key, clean))


def grade(row):
    """A reversed hypothesis is D even if the opposite sign is significant."""
    positive = row["effect"] > 0
    cut = positive and row["q"] <= CUT
    both = row["early"] > 0 and row["late"] > 0
    match = row["matched_gap"] > 0 and row["matched_excess_a"] > 0
    gates = sum([cut, both, match])
    label = "D" if row["effect"] < 0 else ("A" if gates == 3 else "B" if gates == 2 else "C")
    return dict(passes_cut=cut, holds_both=both, beats_matched=match, grade=label)


def guard(x):
    keys = list(product(("B", "C", "E"), SIDES, (2, 5, 10)))
    assert len(keys) == 18
    shifts = np.random.default_rng(SEED).integers(1, int(x.meta.n.max()), DRAWS)
    null = {"shift": shifts}
    results, checks, periods = [], [], []
    for key in keys:
        test, side, h = key
        tag = dict(test=test, side=SIDES[side], h=h)
        pair = arms(x, key)
        row = {**tag, **contrast(x, key, pair)}
        for era, name in zip(YEARS[1:], ["since_2000", "early", "late"]):
            sub = contrast(x, key, arms(x, key, era), era)
            periods.append(dict(**tag, period=era, **sub))
            row[name] = sub["effect"]
        checks.extend(stress(x, key, pair, row["effect"]))
        # A second margin is a descriptive replication, outside the 18 tests.
        if MARGIN == .5:
            values = rotations(x, key, pair, np.r_[0, shifts])
            assert np.isclose(values[0], row["effect"], atol=1.e-10), (key, values[0], row["effect"])
            values = values[1:]
            null[f"{test}_{SIDES[side]}_{h}"] = values
            row["p"] = (1+(np.abs(values) >= abs(row["effect"])-1.e-12).sum())/(DRAWS+1)
            row["placebo_sd"] = values.std(ddof=1)
        results.append(row)
    if MARGIN == .5:
        q = bh([r["p"] for r in results])
        standardized = np.abs(np.column_stack(list(null.values())[1:]) /
                              np.array([r["placebo_sd"] for r in results]))
        null["max_abs_standardized"] = standardized.max(axis=1)
        for row, adj in zip(results, q):
            row["q"] = adj
            z = abs(row["effect"])/row["placebo_sd"]
            row["joint_p"] = (1+(null["max_abs_standardized"] >= z-1.e-12).sum())/(DRAWS+1)
            row.update(grade(row))
        write(pd.DataFrame(null), "placebo.csv.gz")
    write(pd.DataFrame(results), "primary.csv")
    write(pd.DataFrame(periods), "periods.csv")
    write(pd.DataFrame(checks), "stress.csv")


if __name__ == "__main__":
    guard(Study())
