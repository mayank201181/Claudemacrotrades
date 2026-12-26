"""Date-level effects, period-by-period grades and adversarial deletions."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import CLASSES, FDR, PERIODS, TICKER
from outcomes import K, PRIMARY, P, UNITS
from placebos import bh, date_reduce, deletion_medians, flatten, paired


def mean(sums, counts):
    return np.divide(sums, counts, out=np.full(sums.shape, np.nan), where=counts > 0)


def quantities(y):
    value = y.raw[:, :K]
    ref = np.zeros_like(value)
    ref[:, 4:12] = .50
    for key in ("full", "half", "one", "race_full", "race_half"):
        ref[:, P[key]] = y.ref["rw_" + key]
    for j, task in enumerate(("full", "half", "one")):
        cdf = y.ref["rw_days_" + task]
        ref[:, 23+j] = np.argmax(cdf >= .5 * cdf[:, [-1]], axis=1)
    fee = np.zeros_like(value)
    fee[:, :4] = y.cost[:, None]
    fee[:, 26:30] = y.cost[:, None]
    fee[:, 20:23] = y.iv_cost[:, None]
    return value, ref, fee


def matrix(e, cells, nb, pairs, y, sim):
    value, ref, fee = quantities(y)
    ptr, ids = flatten(cells[:nb])
    day, era = e.day.to_numpy(np.int32), e.era.to_numpy(np.int32)
    valid = np.isfinite(value)
    have = valid & np.isfinite(y.control)
    fee_gap = np.zeros_like(fee)
    for j in (*range(4), *range(20, 23), *range(26, 30)):
        fee_gap[:, j] = fee[:, j] - y.other_cost[:, j]
    info = dict(sim)
    for name, a in (("raw", value), ("reference", np.where(valid, ref, np.nan)),
                    ("cost", np.where(valid, fee, np.nan)),
                    ("fee_gap", np.where(have, fee_gap, np.nan)),
                    ("matched_raw", np.where(have, value, np.nan)),
                    ("ordinary", np.where(have, y.control, np.nan))):
        sums, n = date_reduce(a, day, era, ptr, ids)
        info[name] = paired(mean(sums, n), pairs)
        if name in {"cost", "fee_gap"}:
            # A difference between two conditional means is descriptive, not a spread trade.
            info[name][:, nb:] = 0.
        if name == "raw":
            info["dates"] = np.concatenate([n, np.minimum(n[:, pairs[:, 0]], n[:, pairs[:, 1]])],
                                            axis=1)
            counts = date_reduce(a, np.arange(len(e)), era, ptr, ids)[1]
            info["n"] = np.concatenate([counts, np.minimum(counts[:, pairs[:, 0]],
                                                          counts[:, pairs[:, 1]])], axis=1)
    # For medians the test uses the median of paired differences. Taking
    # separate marginal medians need not give the same number.
    np.testing.assert_allclose((info["matched_raw"] - info["ordinary"])[..., :23], info["effect"][..., :23],
                               atol=2e-11, equal_nan=True)
    return info


def long_table(groups, estimates, entry):
    b = pd.DataFrame([{"cell": c.key, "entry": entry, "tier": c.tier, "market": TICKER.get(c.market, ""),
                       "side": c.side, "size": c.band, "feature": c.feature,
                       "kind": "difference" if c.right >= 0 else "level"} for c in groups])
    f = b.loc[b.index.repeat(K)].reset_index(drop=True)
    f["test"] = np.tile(PRIMARY, len(groups))
    f["units"] = f.test.map(UNITS)
    fields = {}
    for i, suffix in enumerate(("", "_early", "_late")):
        for key, a in estimates.items():
            fields[key + suffix] = a[i].reshape(-1)
    f = pd.concat([f, pd.DataFrame(fields)], axis=1)
    return f.loc[f.dates.gt(0)].copy()


def signed_text(x, metric):
    if not np.isfinite(x):
        return "unknown"
    if metric.startswith("t_"):
        return f"{x:+.2f} sessions"
    if metric.startswith(("mean", "median")):
        return f"{x:+.3f}N"
    if metric.startswith("rv_"):
        return f"{100*x:+.2f}%"
    return f"{100*x:+.2f}pp"


def explain(t):
    """Explicit failure and counterevidence for each C/D, including absent periods."""
    if t.grade in {"A", "B"}:
        return ""
    fmt = lambda val: signed_text(val, t.test)
    if not np.isfinite(t.early):
        evidence = (f"Matched difference {fmt(t.effect)}." if np.isfinite(t.effect)
                    else "No matching ordinary outcome.")
        return (f"Only later evidence ({fmt(t.late)}). No early direction to validate. "
                f"{evidence}")
    start = f"Early {fmt(t.early)}."
    if t.grade == "D":
        why = f"Later reversed to {fmt(t.late)}."
    elif t.dates_early < 20 or t.dates_late < 20:
        why = f"Only {min(t.dates_early, t.dates_late)} dates in the thinner period."
    elif not t.holds:
        why = f"Later {fmt(t.late)}. Early and late hurdles {fmt(t.cost_early)}, {fmt(t.cost_late)}."
    elif not np.isfinite(t.q_early):
        why = f"Only {t.n_match_early} early matched dates."
    elif not t.passes and t.q_early <= FDR:
        why = (f"Early q {t.q_early:.3f} clears the cut. The matched difference "
               f"of {fmt(t.effect_early)} does not support the early direction.")
    elif not t.passes:
        why = f"Early q {t.q_early:.3f} misses the cut."
    else:
        why = f"Later matched gap {fmt(t.effect_late)}, extra cost {fmt(t.fee_gap_late)}."
    if t.beats:
        still = f"Better than controls by {fmt(abs(t.effect))} in the early direction overall."
    elif t.holds:
        still = f"Both periods clear the raw hurdle. Later {fmt(t.late)}."
    elif t.passes:
        still = f"Early q {t.q_early:.3f} passed."
    elif np.isfinite(t.effect) and t.orientation * t.effect > 0:
        still = f"Matched difference {fmt(t.effect)} still points that way."
    elif not np.isfinite(t.effect):
        still = "Only the initial pattern remains. No matching ordinary outcome."
    else:
        still = f"Only the initial pattern remains. Pooled gap to ordinary days {fmt(t.effect)}."
    return " ".join([start, why, still])


def grade(tables):
    f = pd.concat(tables, ignore_index=True)
    for suffix in ("", "_early", "_late"):
        p = f["p" + suffix].where(f["n_match" + suffix] >= 20)
        f["q" + suffix] = bh(p.to_numpy())
    f["early"] = f.raw_early - f.reference_early
    f["late"] = f.raw_late - f.reference_late
    f["orientation"] = np.sign(f.early)
    s = f.orientation
    f["passes"] = (f.q_early <= FDR) & (s * f.effect_early > 0)
    f["holds"] = ((s * f.early > f.cost_early) & (s * f.late > f.cost_late)
                  & (f.dates_early >= 20) & (f.dates_late >= 20))
    f["beats"] = ((s * f.effect_early > f.fee_gap_early.clip(lower=0))
                  & (s * f.effect_late > f.fee_gap_late.clip(lower=0))
                  & (s * f.effect > f.fee_gap.clip(lower=0))
                  & (f.n_match_early >= 20) & (f.n_match_late >= 20))
    reversed_ = (f.early * f.late < 0) & (f.dates_early >= 10) & (f.dates_late >= 10)
    n = f[["passes", "holds", "beats"]].sum(axis=1)
    f["grade"] = np.select([reversed_, n == 3, n == 2], ["D", "A", "B"], "C")
    f["why"] = [explain(row) for row in f.itertuples(index=False)]
    return f


def stresses(e, cells, nb, pairs, y, info):
    """Leave one class out. Also remove 2008/20 and the two most helpful calendar years."""
    raw, ref, charge = quantities(y)
    sign = np.sign(info["raw"][1] - info["reference"][1])
    direction = np.where(np.isfinite(sign) & (sign != 0), sign, 1.)
    days, era = e.day.to_numpy(np.int32), e.era.to_numpy(np.int32)
    ptr, ids = flatten(cells[:nb])
    def summed(values, keep):
        z = np.where(keep[:, None], values, np.nan)
        sums, n = date_reduce(z, days, era, ptr, ids, False)
        return sums[0], n[0].astype(np.int64)
    # For each row remove years selected by signed date-weighted contribution
    # vs its direct benchmark. No re-ranking of directions during deletions.
    def table(keep):
        parts = []
        for value in (raw - ref, np.where(np.isfinite(raw), charge, np.nan), raw - y.control):
            parts.extend(summed(value, keep))
        return np.stack(parts)

    def expand(t):
        return np.concatenate((t, t[:, pairs[:, 0], :]), axis=1), t[:, pairs[:, 1], :]

    def figures(left, right):
        values = []
        for k in [0, 2, 4]:
            m = mean(left[k], left[k+1])
            m[nb:] = m[nb:] - mean(right[k], right[k+1])
            if k == 2:
                m[nb:] = 0.
            values.append(m)
        d = left[1].copy()
        d[nb:] = np.minimum(d[nb:], right[1])
        return values, d

    names = np.repeat([g.key for g in cells], K)
    metrics = np.tile(PRIMARY, len(cells))
    # Medians are recomputed from the remaining cases, never averaged across years.
    ptr_left, ids_left = flatten(cells)
    ptr_right, ids_right = flatten([cells[j] for j in pairs[:, 1]])
    yearvec = e.year.to_numpy(np.int32)
    valid = np.isfinite(raw)
    def to_frame(label, lr, years="", keep=None, exclude=None):
        (gap, cost, adv), count = figures(*lr)
        if exclude is None:
            exclude = np.full((2, len(cells), K), -1, dtype=np.int32)
        def med(data):
            if keep is not None:
                data = np.where(keep[:, None], data, np.nan)
            left = deletion_medians(data, days, era, ptr_left, ids_left, yearvec, exclude)
            right = deletion_medians(data, days, era, ptr_right, ids_right, yearvec, exclude[:, nb:])
            left[nb:] -= right
            return left[:, 23:]
        gap[:, 23:] = med(raw) - med(np.where(valid, ref, np.nan))
        cost[:, 23:] = med(np.where(valid, charge, np.nan))
        cost[nb:, 23:] = 0.
        adv[:, 23:] = med(raw - y.control)
        frame = pd.DataFrame(dict(cell=names, entry=y.entry, test=metrics, exclude=label, years=years,
                                  dates=count.ravel().astype(int), gap=gap.ravel(), cost=cost.ravel(),
                                  vs_ordinary=adv.ravel(), early_sign=sign.ravel()))
        return frame.loc[(info["dates"][0] > 0).ravel()].copy()

    for name in CLASSES:
        keep = e.asset.ne(name).values
        yield to_frame(name, expand(table(keep)), keep=keep)
    keep = ~e.year.isin([2008, 2020]).values
    yield to_frame("2008+2020", expand(table(keep)), keep=keep)
    years = np.sort(e.year.unique())
    annual = [expand(table(e.year.eq(year).values)) for year in years]
    a, b = (np.stack(components) for components in zip(*annual))
    al, bl = a.sum(axis=0), b.sum(axis=0)
    numer = a[:, 0] / np.maximum(1., al[1])
    numer[:, nb:] -= b[:, 0] / np.maximum(1., bl[1])
    exists = a[:, 1] > 0
    exists[:, nb:] |= b[:, 1] > 0
    contribution = np.where(exists, numer * direction, -np.inf)
    top = np.argsort(-contribution, axis=0, kind="stable")[:2]
    labels = np.full(top.shape[1:], "", dtype=object)
    i, j = np.indices(labels.shape)
    for picked in top:
        use = exists[picked, i, j]
        labels[use] = np.char.add(np.char.add(labels[use].astype(str), " "), years[picked[use]].astype(str))
        for k in range(6):
            al[k] -= a[picked, k, i, j]
            bl[k] -= b[picked[nb:], k, i[nb:] - nb, j[nb:]]
    yield to_frame("best-two", (al, bl), np.char.strip(labels.ravel().astype(str)),
                   exclude=years[top].astype(np.int32))
