"""One prespecified test family. Calendar dates are the sampling unit."""

from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd

from capture import WORK
from features import PERIODS, SPLIT, Spec, era_ok, period
from indices import ASIA, CONFIG, CURRENCIES
from markets import CLASSES, costs, emit

os.environ.setdefault("NUMBA_CACHE_DIR", str(WORK / "jit"))
from numba import njit

B = 2000
SEED = 430127
ALPHA = 0.10
K = 5
PRE, POST, FULL = PERIODS


def bh(p):
    """Benjamini-Hochberg over the entire planned list, unavailable tests included."""
    x = np.nan_to_num(np.array(p, dtype=float), nan=1.0)
    order = np.argsort(x, kind="stable")
    out = np.empty_like(x)
    out[order] = np.minimum.accumulate((x[order] * len(x) / np.arange(1, len(x) + 1))[::-1])[::-1]
    return np.clip(out, 0.0, 1.0)


def date_mean(dates, vals):
    """Average available members of each calendar date before summarising dates."""
    dates, vals = np.asarray(dates), np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    unique, inv, n = np.unique(dates[ok], return_inverse=True, return_counts=True)
    return unique, np.bincount(inv, vals[ok], minlength=len(unique)) / n


def avg(a):
    return float(np.mean(a)) if len(a) else np.nan


def med(a):
    return float(np.median(a)) if len(a) else np.nan


def conditional_cost(fee, when):
    return np.where(when.year < 2003, fee * 2, fee)


def under(key):
    return "KOSPI" if key == "KOSPI" else CONFIG[key][0]


def cost_info(fees, key):
    r = fees.loc[under(key)]
    label = f"{under(key)} {r.cost:.3g}% ({r.source})"
    return label


def fees_for(fees, s):
    label = cost_info(fees, s.key)
    if s.group == "T4":
        label += " / " + cost_info(fees, "VIX")
    if s.group == "T6":
        c = CURRENCIES[s.key]
        label += f" / {c} {fees.loc[c, 'cost']:.3g}% ({fees.loc[c, 'source']})"
    return label


def feature_matrix(f, s):
    # Distances are fixed in economic units, never estimated using future data.
    a = pd.DataFrame(index=f.index)
    a["realised"] = f.rv_rank
    a["move"] = f.five_z.clip(-4, 4) / 4
    a["size"] = f.z.abs().clip(upper=4) / 4
    if s.group in ("T3", "T4", "T5", "T7") or s.name in {
        "election",
        "policy",
        "us_vote",
        "budget",
        "lunar",
    }:
        a["level"] = f.p1
    if s.group == "T6":
        follower = f.fxv if s.name == "iv_leads" else f.iv
        a["follower"] = (np.log(follower.clip(lower=0.05)) / 2).clip(-2, 3)
    # Encode missingness separately. Breadth uses only prior calendar information.
    b = a.isna().astype(float)
    return np.ascontiguousarray(np.column_stack((a.fillna(0.5), b, f[CLASSES].fillna(-0.25))))


@njit(cache=True)
def neighbors(x, event, pool, end, date, result, implied, paired):
    """Nearest prior controls, full match then one breadth class removed at a time."""
    nc = 5
    m = x.shape[1] - nc
    answer = np.full((len(event), nc + 1), np.nan)
    for e in range(len(event)):
        i = event[e]
        lim = date[i] - 1826
        lo = np.searchsorted(pool, np.searchsorted(date, lim))
        hi = np.searchsorted(pool, i)
        best = np.full((nc + 1, K), np.inf)
        choice = np.full((nc + 1, K), -1)
        for pp in range(lo, hi):
            j = pool[pp]
            if end[j] >= date[i]:
                continue
            dist = 0.0
            for a in range(m):
                dist += (x[i, a] - x[j, a]) ** 2
            if dist > np.max(best[:, -1]):
                continue
            for a in range(m, m + nc):
                dist += (x[i, a] - x[j, a]) ** 2
            for k in range(nc + 1):
                v = dist
                if k:
                    v -= (x[i, m + k - 1] - x[j, m + k - 1]) ** 2
                if v >= best[k, K - 1]:
                    continue
                pos = K - 1
                while pos > 0 and best[k, pos - 1] > v:
                    best[k, pos] = best[k, pos - 1]
                    choice[k, pos] = choice[k, pos - 1]
                    pos -= 1
                best[k, pos] = v
                choice[k, pos] = j
        for k in range(nc + 1):
            if choice[k, K - 1] < 0:
                continue
            scalar = 0.0
            for j in choice[k]:
                scalar += (1.0 if implied[i] > result[j] else 0.0) if paired else result[j]
            answer[e, k] = scalar / K
    return answer


class Clock:
    """Shared circular rotations on a union calendar, including special weekend sessions."""

    def __init__(self, frames, *, draws=B):
        self.dates = pd.DatetimeIndex(np.unique(np.concatenate([x.index.values for x in frames.values()])))
        self.cut = self.dates.searchsorted(SPLIT)
        self.size = len(self.dates)
        self.draws = draws
        self.offsets = []
        rng = np.random.default_rng(SEED)
        self.rotations = []
        for name, grouping in (("era", (self.dates >= SPLIT).astype(int)), ("year", self.dates.year)):
            grid = np.empty((draws, self.size), dtype=np.int32)
            for label in np.unique(grouping):
                ix = np.flatnonzero(grouping == label)
                dist = rng.integers(0, len(ix), size=draws, dtype=np.int32)
                if np.any(np.diff(ix) != 1):
                    raise ValueError("Non-contiguous rotation")
                grid[:, ix[0] : ix[-1] + 1] = ix[0] + (
                    np.arange(len(ix), dtype=np.int32) + dist[:, None]
                ) % len(ix)
                self.offsets.append(pd.Series(dist, name=f"{name}_{label}"))
            self.rotations.append(grid)

    def save(self):
        emit("placebo_offsets", pd.concat(self.offsets, axis=1).rename_axis("draw").reset_index())


@dataclass
class Member:
    spec: Spec
    frame: pd.DataFrame
    fee: float
    label: str
    # Row locators in the local frame and the global calendar, respectively.
    loc: np.ndarray
    date: np.ndarray
    normal_date: np.ndarray
    normal_y: np.ndarray
    y: np.ndarray
    matched: np.ndarray
    tape: np.ndarray
    threshold: np.ndarray


def member(s, frame, fees, clock):
    loc = np.flatnonzero(s.mask().to_numpy())
    reference = np.flatnonzero(s.mask(False).to_numpy())
    pool = reference if s.pair else np.setdiff1d(reference, loc, assume_unique=True)
    x = feature_matrix(frame, s)
    y = s.outcome.to_numpy(float)
    iv = frame.iv.to_numpy(float)
    d = frame.index
    match = neighbors(
        x,
        loc,
        pool,
        s.end.to_numpy("datetime64[D]").astype("i8"),
        d.to_numpy("datetime64[D]").astype("i8"),
        y,
        iv,
        s.pair,
    )
    tape = np.full(clock.size, np.nan)
    # Only measured outcomes. Conditioning is fixed on the signal date. Never
    # require the *randomised* outcome to carry the same trigger.
    valid = era_ok(d, s.end).to_numpy() & frame.iv.notna().to_numpy()
    positions = clock.dates.get_indexer(d)
    if min(positions) < 0:
        raise ValueError("Unknown calendar date")
    tape[positions[valid]] = y[valid]
    actual = (iv > y).astype(float) if s.pair else y
    return Member(
        s,
        frame,
        float(fees.loc[under(s.key), "cost"]),
        fees_for(fees, s),
        loc,
        positions[loc],
        positions[reference],
        actual[reference],
        actual[loc],
        match,
        tape,
        iv[loc],
    )


def centre(m, clock, keep):
    """Reference mean in the same market/era. Paired incidence tests have a 50% hurdle."""
    if m.spec.pair:
        return np.full(2, 0.5)
    good = keep[m.normal_date]
    later = m.normal_date >= clock.cut
    return np.array([avg(m.normal_y[good & ~later]), avg(m.normal_y[good & later])])


def stack(members, attr):
    return np.concatenate([getattr(m, attr) for m in members])


@njit(cache=True)
def rotate(grid, cut, dates, ptr, owner, threshold, tape, means, paired):
    """Re-average the available names ON each signal date for every permutation."""
    count = np.zeros((2, len(grid)), dtype=np.int32)
    total = np.zeros((2, len(grid)))
    for b in range(len(grid)):
        for i in range(len(dates)):
            t = dates[i]
            shift = grid[b, t]
            side = 1 if t >= cut else 0
            x = 0.0
            n = 0
            for j in range(ptr[i], ptr[i + 1]):
                market = owner[j]
                value = tape[market, shift]
                if not np.isfinite(value):
                    continue
                if paired:
                    value = 1.0 if threshold[j] > value else 0.0
                x += value - means[market, side]
                n += 1
            if n:
                count[side, b] += 1
                total[side, b] += x / n
    return total, count


def chance(obs, n, sign, total, count):
    # Treat rotations retaining less than half the date clusters as adverse.
    # Never give a sparse contract the benefit of an empty placebo.
    if not n or not np.isfinite(obs):
        return dict(p=1.0, valid=0, null_mean=np.nan, p_valid_only=np.nan)
    ok = (2 * count >= n) & (count > 0)
    v = total[ok] / count[ok]
    extreme = int(np.sum(sign * (v - obs) >= -1e-11))
    return dict(
        p=(1 + extreme + int((~ok).sum())) / (1 + len(count)),
        valid=len(v),
        null_mean=avg(v),
        p_valid_only=(1 + extreme) / (len(v) + 1),
    )


def nulls(members, clock):
    times = stack(members, "date")
    order = np.argsort(times, kind="stable")
    dates, counts = np.unique(times, return_counts=True)
    ptr = np.r_[0, np.cumsum(counts)]
    who = np.repeat(np.arange(len(members)), [len(m.date) for m in members])[order]
    threshold = stack(members, "threshold")[order]
    tape = np.stack([m.tape for m in members])
    whole = np.ones(clock.size, dtype=bool)
    mu = np.stack([centre(m, clock, whole) for m in members])
    return [
        rotate(g, clock.cut, dates, ptr, who, threshold, tape, mu, members[0].spec.pair)
        for g in clock.rotations
    ]


def effective(members, clock, keep):
    d, v = [], []
    for m in members:
        select = keep[m.date]
        ix = m.date[select]
        mu = centre(m, clock, keep)
        v.append(m.y[select] - mu[(ix >= clock.cut).astype(int)])
        d.append(ix)
    return date_mean(np.concatenate(d), np.concatenate(v))


def distinct(m, cut):
    """Greedy non-overlap, independent of outcome values. Reset at the split."""
    take = []
    last = -1
    for i, row in enumerate(m.loc):
        if i and m.date[i - 1] < cut <= m.date[i]:
            last = -1
        if row >= last:
            take.append(i)
            last = m.frame.index.searchsorted(m.spec.end.iloc[row], side="right")
    return np.array(take, dtype=int)


def estimate(members, clock, label, null):
    keep = np.asarray(period(clock.dates, label))
    d, excess = effective(members, clock, keep)
    date = stack(members, "date")
    score = stack(members, "y")
    sel = keep[date]
    nd = stack(members, "normal_date")
    nv = stack(members, "normal_y")
    _, y = date_mean(date[sel], score[sel])
    _, baseline = date_mean(nd[keep[nd]], nv[keep[nd]])
    h = stack(members, "matched")[sel]
    _, difference = date_mean(date[sel], score[sel] - h[:, 0])
    _, controls = date_mean(date[sel], h[:, 0])
    sign = members[0].spec.sign
    row = dict(
        period=label,
        n=len(d),
        observations=int(sel.sum()),
        normal_n=len(baseline),
        mean=avg(y),
        median=med(y),
        normal_mean=avg(baseline),
        normal_median=med(baseline),
        positive=avg(y > 0),
        normal_positive=avg(baseline > 0),
        effect=avg(excess),
        matched_n=len(difference),
        matched_mean=avg(controls),
        matched_effect=avg(difference),
        matched_median=med(controls),
    )
    for r, (total, count) in enumerate(null):
        ind = PERIODS.index(label)
        a, b = (total.sum(axis=0), count.sum(axis=0)) if ind == 2 else (total[ind], count[ind])
        test = chance(row["effect"], len(d), sign, a, b)
        row.update(test if r == 0 else {"p_calendar_year": test["p"], "valid_calendar_year": test["valid"]})
    # Directional cash illustration only. No option payoff can be inferred from index points.
    if members[0].spec.unit == "log_pct":
        fee = np.concatenate([conditional_cost(m.fee, clock.dates[m.date]) for m in members])
        _, net = date_mean(date[sel], sign * score[sel] - fee[sel])
        row["signed_cash_less_rt_mean_pct"] = avg(net)
        row["signed_cash_less_rt_median_pct"] = med(net)
    if not members[0].spec.pair and members[0].spec.field == "premium":
        row["share_gap_gt_1pt"] = avg(y > 1.0)
        row["share_gap_lt_minus_1pt"] = avg(y < -1.0)
    return row


def rematch_omission(m, years):
    s, f = m.spec, m.frame
    d = f.index
    use = ~d.year.isin(years)
    loc = np.flatnonzero(s.mask().to_numpy() & use)
    ref = np.flatnonzero(s.mask(False).to_numpy() & use)
    pool = ref if s.pair else np.setdiff1d(ref, loc, assume_unique=True)
    target = s.outcome.to_numpy(float)
    iv = f.iv.to_numpy(float)
    controls = neighbors(
        feature_matrix(f, s),
        loc,
        pool,
        s.end.to_numpy("datetime64[D]").astype("i8"),
        d.to_numpy("datetime64[D]").astype("i8"),
        target,
        iv,
        s.pair,
    )
    actual = (iv > target).astype(float) if s.pair else target
    return d[loc].to_numpy(), actual[loc] - controls[:, 0]


def robust(members, clock):
    sign = members[0].spec.sign
    keep = np.ones(clock.size, dtype=bool)
    d, v = effective(members, clock, keep)
    t = pd.Series(v * sign, index=clock.dates.year[d])
    # Highest contribution to the oriented sum. Calendar year breaks exact ties.
    best = t.groupby(level=0).sum().sort_values(ascending=False, kind="stable").index[:2]
    result = {"best_years": "|".join(map(str, best))}
    for label, years in (("without_best", best), ("without_08_20", [2008, 2020])):
        _, a = effective(members, clock, ~clock.dates.year.isin(years))
        result[label] = avg(a)
        result[label + "_n"] = len(a)
        timelines, diffs = zip(*(rematch_omission(m, years) for m in members))
        _, alt = date_mean(np.concatenate(timelines), np.concatenate(diffs))
        result[label + "_match"] = avg(alt)
        result[label + "_match_n"] = len(alt)
    for k, cls in enumerate(CLASSES):
        _, a = date_mean(stack(members, "date"), stack(members, "y") - stack(members, "matched")[:, k + 1])
        result["match_no_" + cls] = avg(a)
        result["match_no_" + cls + "_n"] = len(a)
    disjoint, times = [], []
    delayed, lag_dates = [], []
    for m in members:
        mu = centre(m, clock, keep)
        diff = m.y - mu[(m.date >= clock.cut).astype(int)]
        sel = distinct(m, clock.cut)
        disjoint.append(diff[sel])
        times.append(m.date[sel])
        mapping = {"premium": "delayed_premium", "ret21": "delayed", "div21": "iv_delayed"}
        if m.spec.field in mapping:
            alt = m.frame[mapping[m.spec.field]].where(era_ok(m.frame.index, m.frame.end22))
            norm = alt.loc[m.spec.mask(False)]
            means = np.array([norm[norm.index < SPLIT].mean(), norm[norm.index >= SPLIT].mean()])
            delayed.append(alt.iloc[m.loc].to_numpy() - means[(m.date >= clock.cut).astype(int)])
            lag_dates.append(m.date)
    _, a = date_mean(np.concatenate(times), np.concatenate(disjoint))
    result.update(nonoverlap=avg(a), nonoverlap_n=len(a))
    if delayed:
        _, a = date_mean(np.concatenate(lag_dates), np.concatenate(delayed))
        result.update(delayed=avg(a), delayed_n=len(a))
    return result


def family(specs):
    """Single markets plus prespecified Asia baskets. No doubled Korean underlying."""
    groups = defaultdict(list)
    for s in specs:
        yield s.uid, [s]
        if s.key in ASIA and not (s.group == "T3" and s.key == "VKOSPI"):
            groups[(s.group, s.name)].append(s)
        if s.group == "T3" and s.key == "KOSPI":
            groups[(s.group, s.name)].append(s)
    for (group, name), names in sorted(groups.items()):
        if len(names) >= 2:
            yield ".".join((group, name, "ASIA")), names


def fmt(x):
    return "unavailable" if pd.isna(x) else f"{x:+.3f}"


def assign_grade(row):
    """A, B, C and D are deterministic. Always give both support and counterevidence."""
    sign = row["sign"]
    n, a, b = row["n"], row["pre_n"], row["post_n"]
    first, last, diff = row["pre_effect"], row["post_effect"], row["effect"]
    m, match = row["matched_n"], row["matched_effect"]
    timing = bool(n >= 10 and row["q"] <= ALPHA and sign * diff > 0)
    holds = bool(min(a, b) >= 10 and sign * first > 0 and sign * last > 0)
    beats = bool(m >= 10 and sign * match > 0)
    reverse = b >= 10 and sign * last < 0
    checks = int(timing) + int(holds) + int(beats)
    grade = "D" if reverse else "A" if checks == 3 else "B" if checks == 2 else "C"
    expectation = {
        "fv": "Positive gaps were expected on more than half the dates",
        "premium": ("More" if sign > 0 else "Less") + " premium was expected",
        "big_fall21": "A later two-normal fall was expected more often",
        "ret21": "A weaker index was expected",
        "div21": ("Higher" if sign > 0 else "Lower") + " implied was expected",
        "narrow21": "The local premium was expected to shrink"
        if sign > 0
        else "The discount was expected to shrink",
        "div5": "Local implied was expected to follow FX higher",
        "fx_move5": "FX realised was expected to follow equity implied higher",
    }[row["field"]]
    support = [
        ("through 2018", first),
        ("since 2019", last),
        ("against prior matches", match),
        ("without the best years", row["without_best"]),
        ("on disjoint windows", row["nonoverlap"]),
    ]
    goods = [f"{label} {fmt(x)}" for label, x in support if pd.notna(x) and sign * x > 0]
    why = []
    if n == 0:
        why = ["Zero eligible dates."]
    elif n < 10:
        why = [f"Only {n} dates. This is a description."]
    elif reverse:
        why = [f"The later effect ran the other way at {fmt(last)} on {b} dates."]
    else:
        if not timing:
            why.append(
                f"The adjusted p-value was {row['q']:.3f}."
                if row["q"] > ALPHA
                else f"The full effect was {fmt(diff)} in the wrong direction."
            )
        if not holds:
            why.append(f"The two eras gave {fmt(first)} and {fmt(last)} on {a} and {b} dates.")
        if not beats:
            why.append(f"The matched difference was {fmt(match)} on {m} dates.")
    if n and "mean" in row:
        comparison = 0.5 if row["field"] == "fv" else row["normal_mean"]
        basis = "against a half" if row["field"] == "fv" else "against the eligible mean"
        merit = (
            f"{expectation}. Observed {fmt(row['mean'])} {basis} "
            f"({fmt(comparison)}). The era-adjusted difference was {fmt(diff)}."
        )
    else:
        merit = f"{expectation}. The full difference was {fmt(diff)}."
    remnant = (
        ("The predicted direction held " + ", ".join(goods) + ".")
        if goods
        else "None of the two eras, matching, year removal or disjoint windows supported the direction."
        if n
        else "The dated sample cannot answer this."
    )
    return dict(
        grade=grade,
        passes_cut=int(timing),
        both_eras=int(holds),
        beats_match=int(beats),
        looked_good=merit,
        broke=" ".join(why),
        still_for=remnant,
    )


def thin_cases(uid, m, row, q):
    if not 3 <= row["n"] <= 9:
        return []
    f = m.frame
    take = np.flatnonzero(period(f.index[m.loc], row["period"]))
    data = []
    for i in take:
        j = m.loc[i]
        x = f.iloc[j]
        same_era = pd.notna(x.end21) and (f.index[j] >= SPLIT or x.end21 < SPLIT)
        data.append(
            dict(
                test=uid,
                index=m.spec.key,
                period=row["period"],
                n=row["n"],
                date=f.index[j],
                z=x.z,
                end=m.spec.end.iloc[j],
                field=m.spec.field,
                outcome=m.y[i],
                matched=m.matched[i, 0],
                premium21=x.premium if same_era else None,
                ret21_pct=x.ret21 if same_era else None,
                div21=x.div21 if same_era else None,
                p=row["p"],
                q_family=q,
                p_year=row["p_calendar_year"],
                rt=m.label,
                inference="description only",
            )
        )
    return data


def run_tests(frames, specs):
    clock = Clock(frames)
    clock.save()
    fees = costs()
    prepared = {}
    for i, s in enumerate(specs):
        if i % 50 == 0:
            print("Preparing controls", i, "/", len(specs), flush=True)
        prepared[s.uid] = member(s, frames[s.key], fees, clock)
    records, details, legs = [], [], {}
    for i, (uid, ss) in enumerate(family(specs)):
        if i % 50 == 0:
            print("Permutations", i, uid, flush=True)
        members = [prepared[s.uid] for s in ss]
        s = ss[0]
        if len({(t.sign, t.field) for t in ss}) > 1:
            raise ValueError("Different outcomes in a pool")
        desc = dict(
            test=uid,
            family=s.group,
            index=uid.split(".")[-1],
            state=s.name,
            field=s.field,
            sign=s.sign,
            unit=s.unit,
            rt=" | ".join(m.label for m in members),
        )
        null = nulls(members, clock)
        a, b, c = by_period = [estimate(members, clock, label, null) for label in PERIODS]
        legs[uid] = members, by_period
        details.extend({**desc, **row} for row in by_period)
        summary = {k: val for k, val in c.items() if k != "period"}
        for name, block in zip(("pre_", "post_"), [a, b]):
            for key in ("n", "mean", "median", "normal_median", "effect", "p", "matched_effect"):
                summary[name + key] = block[key]
        records.append(dict(**desc, **summary, **robust(members, clock)))
    thin = []
    for row, q in zip(records, bh([r["p"] for r in records])):
        row["q"] = q
        row.update(assign_grade(row))
        members, by_period = legs[row["test"]]
        if len(members) == 1:
            for part in by_period:
                thin.extend(thin_cases(row["test"], members[0], part, q))
    t = pd.DataFrame(records)
    first = "test family index state field sign unit grade n effect q p pre_n pre_effect post_n post_effect".split()
    t = t[first + [k for k in t if k not in first]]
    class_drops(t)
    emit("tests", t)
    emit("periods", details)
    thin.extend(descriptive_thin(specs, frames, clock, fees))
    emit("thin", thin)
    return t.set_index("test"), prepared


def class_drops(t):
    """Recalculate controls and the discovery family after each literal class removal.

    If omitting a class makes a question undefined, also show the narrower
    diagnostic which just removes that class from the conditioning variables.
    """
    rows = []
    for cls in CLASSES:
        allowed = ~((t.family == "T6") & (cls == "FX"))
        if cls in ("equity", "volatility"):
            allowed &= False
        q = dict(zip(t.loc[allowed, "test"], bh(t.loc[allowed, "p"])))
        for raw in t.to_dict("records"):
            k = raw["test"]
            check = dict(
                raw,
                matched_n=raw["match_no_" + cls + "_n"],
                matched_effect=raw["match_no_" + cls],
                q=q.get(k, raw["q"]),
            )
            grade = assign_grade(check)["grade"]
            rows.append(
                dict(
                    test=k,
                    rt=raw["rt"],
                    omit=cls,
                    family_n=len(q),
                    defined=int(k in q),
                    effect=raw["effect"] if k in q else None,
                    q=q.get(k),
                    full_omission_grade=grade if k in q else "undefined",
                    match_only_effect=check["matched_effect"],
                    match_only_n=check["matched_n"],
                    match_only_grade=assign_grade(dict(check, q=raw["q"]))["grade"],
                )
            )
    emit("class_drops", rows)


def descriptive_thin(specs, frames, clock, fees):
    """Date disclosure for sparse subgroups already displayed in the auxiliary
    1/5/21-session and named-month exhibits. No additional primary test or selection.
    Reuse the identical clock, side, controls and conditional directional tail.
    """
    from dataclasses import replace

    def horizons(s):
        f = frames[s.key]
        if s.group == "T3" and s.field in ("ret21", "div21"):
            for h in (1, 5):
                name = s.field[:-2] + str(h)
                yield replace(s, name=s.name[:-2] + str(h), field=name, outcome=f[name], end=f[f"end{h}"])
        elif s.group == "T6":
            field = "div21" if s.field == "div5" else "fx_move21"
            end = "end21" if s.field == "div5" else "fx_end21"
            yield replace(
                s, name=s.name + "_21", field=field, outcome=f[field], end=f[end], reference=s.mask(False)
            )
        elif s.group == "T1" and s.name == "2026":
            for month in range(1, 13):
                yield replace(s, name=f"2026-{month:02}", signal=s.signal & (f.index.month == month))

    for spec in specs:
        for alt in horizons(spec):
            ix = alt.end.index[alt.mask()]
            labels = [label for label in PERIODS if 3 <= period(ix, label).sum() <= 9]
            if labels:
                item = member(alt, frames[alt.key], fees, clock)
                distribution = nulls([item], clock)
                for label in labels:
                    part = estimate([item], clock, label, distribution)
                    for entry in thin_cases("aux." + alt.uid, item, part, np.nan):
                        entry["inference"] = "ancillary description only, outside grade family"
                        yield entry
