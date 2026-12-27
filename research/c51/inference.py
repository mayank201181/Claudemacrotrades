"""Calendar clusters, matched histories, common date shifts and the frozen family."""

from __future__ import annotations

import math
from collections import defaultdict

import numpy as np
from scipy.stats import binomtest

from .design import (
    DRAWS,
    PRIMARY,
    SEED,
    SPLIT,
    WINDOWS,
    N,
    Q,
    frame,
    idx,
)
from .features import state as alignment


# One realization of the calendar lottery is reused across all currencies, legs and tests.
# Avoid a zero shift in either era. Use the same integer offset, not independent ranks.
def common_shifts():
    rng = np.random.default_rng(SEED)
    stop = math.lcm(SPLIT, N - SPLIT)
    vals = []
    while len(vals) < DRAWS:
        shift = int(rng.integers(1, stop))
        if shift % SPLIT and shift % (N - SPLIT):
            vals.append(shift)
    return np.array(vals, dtype=np.int64)


SHIFTS = common_shifts()
PERIODS = ("all", "early", "late")


def mean(x):
    a = [t for t in x if t is not None and np.isfinite(t)]
    return float(np.mean(a)) if a else np.nan


def median(x):
    return float(np.median(x)) if len(x) else np.nan


def score(r):
    return r["net_z"] / math.sqrt(r["n_days"])


def cluster(rows, field):
    by = defaultdict(list)
    for r in rows:
        by[r["first"]].append(field(r))
    return {k: mean(v) for k, v in sorted(by.items())}


def summary(rows):
    g = cluster(rows, lambda r: r["gross_bp"])
    z = cluster(rows, lambda r: r["z"])
    n = cluster(rows, lambda r: r["net_bp"])
    nz = cluster(rows, lambda r: r["net_z"])
    if not g:
        return dict(n=0, tickets=0, right=0, beats_cost=0, mean_score=np.nan, mean_net_bp=np.nan)
    worst = min(rows, key=lambda r: r["worst_bp"])
    bad = min(rows, key=lambda r: r["gross_bp"])
    return dict(
        n=len(g),
        tickets=len(rows),
        right=sum(v > 0 for v in g.values()),
        currencies=len({r["currency"] for r in rows}),
        beats_cost=sum(v > 0 for v in n.values()),
        median_bp=median(list(g.values())),
        mean_bp=mean(g.values()),
        median_z=median(list(z.values())),
        mean_z=mean(z.values()),
        mean_cost_bp=mean(cluster(rows, lambda r: r["cost_bp"]).values()),
        median_net_bp=median(list(n.values())),
        mean_net_bp=mean(n.values()),
        median_net_z=median(list(nz.values())),
        mean_net_z=mean(nz.values()),
        mean_score=mean(cluster(rows, score).values()),
        worst_bp=worst["worst_bp"],
        worst_net_bp=worst["worst_net_bp"],
        worst_z=worst["worst_z"],
        worst_id=worst["id"],
        worst_day=worst["worst_date"],
        worst_close_bp=bad["gross_bp"],
        worst_close_id=bad["id"],
    )


def bh(p):
    p = np.asarray(p, dtype=float)
    rank = np.argsort(p, kind="stable")
    adjusted = p[rank] * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1].clip(max=1)
    return adjusted[np.argsort(rank)]


def shuffled(book, row):
    """Per-event placebo vector. A displaced entry is shared within its date cluster."""
    a = idx(row["first"])
    lo, hi = (0, SPLIT) if row["period"] == "early" else (SPLIT, N)
    start = lo + (a - lo + SHIFTS) % (hi - lo)
    length = row["n_days"]
    stop = start + length - 1
    valid = book.valid(start, length) & (stop < hi)
    j = start[valid]
    out = np.full(DRAWS, np.nan)
    out[valid] = (row["sign"] * (book.value[stop[valid]] - book.value[j - 1]) - book.cost) / (
        book.scale[j] * np.sqrt(length)
    )
    return out


def placebo(engine, items):
    """Conservative missing-data tail. Do not redraw market-specific dates."""
    if not items:
        return dict(p=1.0, valid_draws=0, median_placebo_n=0)
    draws = defaultdict(list)
    for r in items:
        draws[r["first"]].append(shuffled(engine.book(r["currency"], r["book"]), r))
    # Same-date tickets survive as one cluster only when all its legs survive.
    values = np.stack([np.mean(a, axis=0) for a in draws.values()])
    n = np.isfinite(values).sum(axis=0)
    enough = n >= math.ceil(0.5 * len(draws))
    z = np.nansum(values, axis=0) / np.maximum(n, 1)
    obs = mean(cluster(items, score).values())
    p = (1 + np.count_nonzero((~enough) | (z >= obs))) / (DRAWS + 1)
    return dict(p=p, valid_draws=int(enough.sum()), median_placebo_n=median(n))


def add_matches(engine, events):
    all_controls = []
    for r in events:
        controls = engine.match(r)
        all_controls.extend(controls)
        r.update(
            matches=len(controls),
            control_net_bp=mean(k["net_bp"] for k in controls),
            control_score=mean(score(k) for k in controls),
        )
        r["excess_bp"] = r["net_bp"] - r["control_net_bp"]
        r["excess_score"] = score(r) - r["control_score"]
    if all_controls:
        frame("controls", all_controls)
    frame("events", events)
    return all_controls


def matched(items):
    paired = [r for r in items if r["matches"]]
    n = len(set(r["first"] for r in paired))
    diff = mean(cluster(paired, lambda r: r["excess_score"]).values())
    bp = mean(cluster(paired, lambda r: r["excess_bp"]).values())
    wins = cluster(paired, lambda r: r["excess_bp"])
    return dict(
        matched_n=n,
        matched_net_bp=mean(cluster(paired, lambda r: r["control_net_bp"]).values()),
        better_than_match=sum(v > 0 for v in wins.values()),
        median_excess_bp=median(list(wins.values())),
        paired_event_net_bp=mean(cluster(paired, lambda r: r["net_bp"]).values()),
        excess_bp=bp,
        excess_score=diff,
    )


def filter_period(rows, period):
    return [r for r in rows if period == "all" or r["period"] == period]


def select(rows, test):
    """Pool only once per test. Reuse the exact same portfolio and controls ex Norway."""
    base = test.removeprefix("exNO_")
    return [r for r in rows if r["test"] == base and (test == base or r["currency"] != "NOK")]


def country_average(rows):
    """Sensitivity only. Within country a date still counts once."""
    by = defaultdict(list)
    for r in rows:
        by[r["currency"]].append(r)
    s = [summary(cell) for cell in by.values()]
    return {
        "equal_ccy_" + k: mean(i[k] for i in s) for k in ("mean_bp", "mean_net_bp", "mean_z", "mean_score")
    }


def words(item):
    """Make failures interpretable even when the sample disappears."""
    n = item["n"]
    if not n:
        return [
            "No observable stage.",
            "Zero complete dated paths.",
            "A missing window gives no directional evidence.",
        ]
    good = (
        f"{item['right']} of {n} dates moved with the flow before costs. "
        f"The median was {item['median_bp']:+.1f} bp."
    )
    bad = []
    if not item["passes"]:
        bad.append(f"adjusted chance p {item['q']:.3f} exceeds 0.10")
    if not item["holds"]:
        bad.append(
            f"early and late net scores {item['early_score']}, {item['late_score']} "
            f"on {item['early_n']}, {item['late_n']} dates"
        )
    if not item["beats"]:
        bad.append(
            f"matched sample {item['matched_n']} of {n}, "
            + (
                f"excess {item['excess_bp']:+.1f} bp and {item['excess_score']:+.3f} scaled"
                if item["matched_n"]
                else "no usable controls"
            )
        )
    reason = ". ".join(s[0].upper() + s[1:] for s in bad) + "." if bad else "All three checks passed."
    if item["matched_n"] and item["excess_bp"] > 0:
        rest = f"Matched excess was {item['excess_bp']:+.1f} bp, based on {item['matched_n']} dates."
    elif item["beats_cost"]:
        rest = f"{item['beats_cost']} of {n} dates still paid the assumed round trip."
    else:
        rest = "No date covered the assumed round trip."
    return [good, reason, rest]


def grade(rows):
    a, e, l = rows

    def report(d):
        return f"{d['mean_score']:+.2f}" if d["n"] else "absent"

    a.update(early_n=e["n"], late_n=l["n"], early_score=report(e), late_score=report(l))
    passes = bool(a["q"] <= Q)
    holds = bool(min(e["n"], l["n"]) >= 3 and min(e["mean_score"], l["mean_score"]) > 0)
    beats = bool(
        a["matched_n"] >= max(3, math.ceil(a["n"] / 2)) and a["excess_score"] > 0 and a["excess_bp"] > 0
    )
    k = passes + holds + beats
    reversed_effect = a["mean_score"] < 0 or (e["mean_score"] > 0 and l["mean_score"] < 0)
    letter = "A" if k == 3 else "B" if k == 2 else "D" if reversed_effect else "C"
    a.update(passes=passes, holds=holds, beats=beats, grade=letter, thin=a["n"] < 10)
    a["appeal"], a["breaks"], a["residual"] = words(a)


def primary(engine, events):
    result = []
    for test in PRIMARY:
        subset = select(events, test)
        for period in PERIODS:
            items = filter_period(subset, period)
            result.append(
                dict(
                    test=test,
                    period=period,
                    **summary(items),
                    **matched(items),
                    **country_average(items),
                    draws=DRAWS,
                    **placebo(engine, items),
                )
            )
    for period in PERIODS:
        chosen = [r for r in result if r["period"] == period]
        for row, q in zip(chosen, bh([i["p"] for i in chosen])):
            row["q"] = q
    for test in PRIMARY:
        grade([r for r in result if r["test"] == test])
    return frame("tests", result)


def stress(r, spreads):
    """A wider round trip if the direct quote was more expensive at the roll."""
    paid = r["cost_bp"]
    if r["currency"] in spreads and r["book"] == "main":
        s = spreads[r["currency"]]
        x, y = s.get(r["base"], np.nan), s.get(r["last"], np.nan)
        if np.isfinite(x + y):
            paid = max(paid, (x + y) / 2)
    return dict(
        r,
        cost_bp=paid,
        net_bp=r["gross_bp"] - paid,
        net_z=r["z"] - paid / r["normal_bp"],
        worst_net_bp=r["worst_bp"] - paid,
    )


def robustness(engine, events, extra, shifted, full_terms, spreads, observed):
    terms = {r["id"]: r for r in engine.terms}
    out = []
    for test in PRIMARY:
        for period in PERIODS:
            sub = filter_period(select(events, test), period)
            years = defaultdict(float)
            for date, value in cluster(sub, score).items():
                years[date[:4]] += value
            best = sorted(years, key=lambda k: (-years[k], k))[:2]
            variants = {
                "drop_best_two": [r for r in sub if r["first"][:4] not in best],
                "drop_2008_2020": [r for r in sub if r["first"][:4] not in ("2008", "2020")],
                "drop_FX": [],
                "drop_equity": sub,
                "drop_rates": sub,
                "drop_commodity": filter_period(select(extra, test), period),
                "primary_sources": [
                    r
                    for r in sub
                    if r["original"] == "yes"
                    and (not test.startswith("NO.") or r.get("prior_original") == "yes")
                ],
                "unknown_clock_plus_one": filter_period(select(shifted, test), period),
                "full_terms_date": filter_period(select(full_terms, test), period),
                "reported_ends_hindsight": filter_period(select(observed, test), period),
                "consecutive_21": [r for r in sub if r["consecutive_21"]],
                "no_norway": [r for r in sub if r["currency"] != "NOK"],
                "no_revisions": [
                    r
                    for r in sub
                    if not terms[r["id"]].get("replaced_on")
                    and terms[r["id"]].get("release_class") != "revision"
                ],
                "wider_of_quote_or_budget": [stress(r, spreads) for r in sub],
                "known_hour_only": [
                    r
                    for r in sub
                    if terms[r["id"]]["hour"]
                    and "proxy" not in terms[r["id"]]["time_basis"]
                    and "scheduled" not in terms[r["id"]]["time_basis"]
                ],
                "double_cost": [
                    dict(
                        r,
                        cost_bp=r["cost_bp"] * 2,
                        net_bp=r["net_bp"] - r["cost_bp"],
                        net_z=r["net_z"] - r["cost_bp"] / r["normal_bp"],
                        worst_net_bp=r["worst_net_bp"] - r["cost_bp"],
                    )
                    for r in sub
                ],
            }
            for change, group in variants.items():
                out.append(
                    dict(
                        test=test,
                        period=period,
                        variant=change,
                        years_removed="|".join(best) if change == "drop_best_two" else "",
                        **summary(group),
                    )
                )
    frame("sensitivity", out)


def alternatives(stages):
    """Mechanical changes, secondary accounts, short exposures and simultaneous launches."""
    out = []
    for book in ("main", "basket"):
        for stage in (*WINDOWS, "fixed20"):
            base = [
                r
                for r in stages
                if r["stage"] == stage
                and r["book"] == book
                and not r["reason"]
                and r["period"] in ("early", "late")
                and r["news_ny"]
            ]
            for period in PERIODS:
                sub = filter_period(base, period)
                for case, group in {
                    "all_scheduled_including_overlap": [r for r in sub if r["sample"] == "scheduled"],
                    "ex_NO_including_overlap": [
                        r for r in sub if r["sample"] == "scheduled" and r["currency"] != "NOK"
                    ],
                    "plus_secondary_and_date_proxies": [
                        r
                        for r in sub
                        if not r["news_in_flow"]
                        and r["sample"]
                        in (
                            "scheduled",
                            "secondary source",
                            "unconfirmed ex ante start",
                            "official series only",
                        )
                    ],
                    "derivative_swaps": [r for r in sub if r["instrument"] == "swap"],
                    "mechanical_resets": [r for r in sub if r["sample"] == "mechanical reset"],
                    "limits_and_options": [
                        r for r in sub if r["instrument"] in ("cap", "option", "envelope")
                    ],
                    "cash_only": [
                        r
                        for r in sub
                        if r["sample"] == "scheduled"
                        and not r["news_in_flow"]
                        and r["instrument"] in ("spot", "auction")
                    ],
                }.items():
                    out.append(
                        dict(
                            book=book,
                            stage=stage,
                            period=period,
                            group=case,
                            ids="|".join(r["id"] for r in group),
                            **summary(group),
                        )
                    )
    frame("alternative_windows", out)


def detail(engine, stages, events, norway, today_rows, features):
    """All single-market primary, auxiliary and same-horizon cells with 3–9 dates."""
    cells = defaultdict(list)
    for r in stages:
        if r["reason"] or r["period"] not in ("early", "late") or not r["news_ny"]:
            continue
        if r["sample"] == "scheduled":
            if r["news_in_flow"] and r["stage"] != "fixed20":
                continue
            group = "scheduled"
        elif r["sample"] == "live holdout":
            continue
        else:
            group = "other_" + r["instrument"] + "_" + r["sample"].replace(" ", "_")
        cells[(group, r["currency"], r["book"], r["stage"])].append(r)
    for r in norway:
        if r["news_ny"] and not r["reason"] and r["period"] in ("early", "late"):
            prefix = "Norway_" if r["release_class"] == "monthly" else "Norway_" + r["release_class"] + "_"
            cells[(prefix + r["sign_type"], "NOK", "main", r["stage"])].append(r)
    for r in today_rows:
        if r["sample"] == "scheduled" and not r["reason"] and r["period"] in ("early", "late"):
            cells[("elapsed", r["currency"], r["book"], r["stage"])].append(r)
    for r in norway:
        if (
            r["release_class"] != "monthly"
            or not r["news_ny"]
            or r["reason"]
            or r["period"] not in ("early", "late")
            or r["delta_nok_m"] == ""
        ):
            continue
        delta = int(r["delta_nok_m"])
        if r["sign_type"] == "unsigned":
            cat = "higher" if delta > 0 else "lower" if delta < 0 else "flat"
            cells[("Norway_" + cat, "NOK", "main", r["stage"])].append(r)
        if r["sign_type"] == "change" and r["material"] == "yes":
            cells[("Norway_large_change", "NOK", "main", r["stage"])].append(r)
        if r["sign_type"] == "change" and r["original"] == "yes" and r["prior_original"] == "yes":
            cells[("Norway_both_original", "NOK", "main", r["stage"])].append(r)
        if r["sign_type"] == "level" and delta:
            cells[("Norway_new_level", "NOK", "main", r["stage"])].append(r)
    f = features.set_index("id").to_dict(orient="index")
    for r in events:
        for key in ("pace", "surprise", "positioning", "policy", "trend"):
            v = f[r["id"]]
            units = {"policy": "policy90_bp", "trend": "trend63_bp", "positioning": "spec_net_contracts"}
            is_change = r["test"].startswith("NO.")
            cell = (
                alignment(v[units[key]] * r["sign"])
                if key in units
                else v["change_pace" if key == "pace" and is_change else key]
            )
            group = "Norway" if is_change else "scheduled"
            cells[(f"{group}_{key}_{cell}", r["currency"], r["book"], r["stage"])].append(r)
    thin, stats = [], []
    for (group, c, book, s), group_rows in sorted(cells.items()):
        for period in PERIODS:
            sub = filter_period(group_rows, period)
            if not sub:
                continue
            record = dict(group=group, currency=c, book=book, stage=s, split=period, **summary(sub))
            stats.append(record)
            n, right = record["n"], record["right"]
            if 3 <= n <= 9:
                p = placebo(engine, sub)
                coin = binomtest(right, n, 0.5, alternative="greater").pvalue
                for row in sub:
                    thin.append(
                        dict(group=group, split=period, n=n, group_right=right, **p, coin_p=coin, **row)
                    )
    frame("markets", stats)
    frame(
        "thin",
        thin,
        [
            "group",
            "split",
            "currency",
            "book",
            "stage",
            "n",
            "group_right",
            "p",
            "valid_draws",
            "median_placebo_n",
            "coin_p",
            "id",
            "news_ny",
            "first",
            "last",
            "sign",
            "gross_bp",
            "normal_bp",
            "z",
            "cost_bp",
            "net_bp",
            "net_z",
            "worst_bp",
            "worst_date",
        ],
    )


def describe(events, features):
    f = features.set_index("id").to_dict(orient="index")
    rows = []
    for test in PRIMARY:
        group = select(events, test)
        for period in PERIODS:
            sub = filter_period(group, period)
            for feature in ("pace", "surprise", "positioning", "trend", "policy"):
                cells = defaultdict(list)
                for r in sub:
                    item = f[r["id"]]
                    key = item[feature]
                    if feature == "pace" and test.startswith("NO."):
                        key = item["change_pace"]
                    units = {
                        "policy": "policy90_bp",
                        "trend": "trend63_bp",
                        "positioning": "spec_net_contracts",
                    }
                    if feature in units:
                        key = alignment(item[units[feature]] * r["sign"])
                    cells[key].append(r)
                for state, v in sorted(cells.items()):
                    rows.append(
                        dict(
                            test=test,
                            period=period,
                            feature=feature,
                            state=state,
                            ids="|".join(r["id"] for r in v),
                            **summary(v),
                        )
                    )
    frame("drivers", rows)
