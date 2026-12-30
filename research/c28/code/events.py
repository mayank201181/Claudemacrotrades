"""Approaches to public levels and first passages out of managed calm."""
from __future__ import annotations
import numpy as np
import pandas as pd

from figures import FIGURES, MANAGED
from book import avg
from inference import divide, rotate_levels, weighted_rotations
from inputs import FUTURES, SPLIT, forward


def first_rows(flag, key=None, cooldown=5):
    """First eligible approach, followed by a precommitted embargo."""
    starts = flag & ~np.r_[False, flag[:-1]]
    if key is not None:
        starts |= flag & np.r_[False, key[1:] != key[:-1]]
    chosen, latch = [], -1
    for i in np.flatnonzero(starts):
        if i > latch:
            chosen.append(i)
            latch = i + cooldown
    return np.asarray(chosen, int)


def neighbours(x, eligible, anchors, delay, allow=None):
    """Match only closed historical windows. Features, not outcomes, determine order.

    The first donor is used once per test. A second, disjoint donor provides
    a matched confirmation. We never require that a future level actually breaks.
    """
    strata = np.column_stack((np.log(x.rv21 / x.rv_mid), x.trend_z / 2, x["range"] * 2))
    ok = np.isfinite(strata).all(axis=1)
    era = x.yr.to_numpy() < SPLIT
    series = x.seq.to_numpy()
    unused = eligible.copy() & ok
    result = []
    for i in anchors:
        if not ok[i]:
            continue
        low = max(i - 504, 0)
        if i - delay < low:
            continue
        j = np.flatnonzero(unused[low:i-delay+1]) + low
        j = j[(era[j] == era[i]) & (series[j] == series[i])]
        if allow is not None:
            j = j[allow(i, j)]
        if not len(j):
            continue
        score = np.sum((strata[j] - strata[i]) ** 2, axis=1)
        j = j[np.argsort(score, kind="stable")]
        k = j[np.abs(j-j[0]) > delay]
        unused[j[0]] = False
        result.append((i, j[0], k[0] if len(k) else -1))
    return np.array(result, dtype=int).reshape(-1, 3).T


def coords(s, x, sign):
    """Levels in the chosen quote, transformed *before* division by daily vol."""
    g = FIGURES[s]
    p = x.front.to_numpy() if s in FUTURES else x.close.to_numpy()
    tick = np.floor(sign*p/g + 1.e-10) + 1
    target = sign * g * tick
    if s in FUTURES:
        distance = sign * (target-p)
    else:
        distance = sign * np.log(target/p)
    bound = x.max252 if sign > 0 else x.min252
    extreme = sign*(bound.to_numpy()-x.p.to_numpy())
    return distance / x.day.to_numpy(), extreme / x.day.to_numpy(), tick, bound.to_numpy()


def align(v, i, n, missing=np.nan):
    result = np.full(n, missing, float)
    result[i] = v
    return result


def taken(paths, i, dist):
    """First strict crossing in days 1–5, fixed clocks one and five sessions later."""
    sample = paths[i]
    over = sample[:, :5] > dist[:, None] + 1.e-10
    success = over.any(axis=1)
    day = over.argmax(axis=1)
    row = np.arange(len(i))
    one, five = sample[row, 5 + day]-dist, sample[row, 10 + day]-dist
    return dict(break5=success, hold1=success & (one > 1.e-10),
                hold5=success & (five > 1.e-10), run5=success & (five >= .5),
                back5=success & (five <= 1.e-10),
                day=np.where(success, day+1, np.nan),
                plus1=np.where(success, one, np.nan), plus5=np.where(success, five, np.nan))


def matched_extra(a, b, value):
    nb, nc = a["break5"].sum(), b["break5"].sum()
    return dict(breaks=int(nb), control_breaks=int(nc),
                given_break=avg(a[value][a["break5"]]),
                control_given_break=avg(b[value][b["break5"]]),
                mean_plus5=avg(a["plus5"]), control_mean_plus5=avg(b["plus5"]))


def levels(book, x, fw, records, summary):
    """Each decoy has precisely the same side and distance in normal days."""
    s = book.s
    n = len(x)
    book.window(fw, x.day.to_numpy() * np.sqrt(10.))
    valid = fw.valid.to_numpy() & x.day.notna().to_numpy()
    start = x.p.to_numpy()
    step = x.day.to_numpy()
    g = FIGURES[s]
    p = x.front.to_numpy() if s in FUTURES else x.close.to_numpy()
    slots = x.slot.to_numpy()
    for side, sign in (("up", 1), ("down", -1)):
        high = x.hi if sign > 0 else x.lo
        test_paths = np.column_stack([a.shift(-t).to_numpy() for a, first in
                                      ((high, 1), (x.p, 2), (x.p, 6))
                                      for t in range(first, first+5)])
        paths = sign * (test_paths - start[:, None]) / step[:, None]
        paths[~valid] = np.nan
        grid, extreme, tick, bound = coords(s, x, sign)
        for label, dist, key in (("figure", grid, tick), ("extreme", extreme, bound)):
            near = (dist > 1.e-10) & (dist <= .5)
            seen = first_rows(near, key)
            all_i = seen[valid[seen]]
            def allow(t, j):
                change = step[j]*dist[t]*sign
                fake = p[j]+change if s in FUTURES else p[j]*np.exp(change)
                nearest = np.round(fake/g)*g
                if s in FUTURES:
                    off_grid = np.abs(nearest-fake)
                else:
                    off_grid = np.abs(np.log(nearest/fake))
                from_record = np.abs(extreme[j] - dist[t])
                return (off_grid > .05*step[j]) & (from_record > .05)

            i, j, k = neighbours(x, valid, all_i, 10, allow)
            have = k >= 0
            outcomes = taken(paths, all_i, dist[all_i])
            a = taken(paths, i, dist[i])
            b = taken(paths, j, dist[i])
            alt = taken(paths, k[have], dist[i[have]])
            draw = rotate_levels(slots, paths, i, j, dist[i])
            for label_period, test in (("all", np.ones(n, bool)), ("through_2018", book.yr < SPLIT),
                                       ("2019_26", book.yr >= SPLIT)):
                for group, ids, result in (("all_approaches", all_i, outcomes),
                                            ("matched", i, a), ("placebo", i, b)):
                    m = test[ids]
                    broke = result["break5"] & m
                    summary.append(dict(market=s, level=label, side=side, period=label_period,
                                        group=group, n=int(m.sum()), breaks=int(broke.sum()),
                                        break_rate=avg(result["break5"][m]),
                                        hold_1=avg(result["hold1"][broke]),
                                        hold_5=avg(result["hold5"][broke]),
                                        run_5=avg(result["run5"][broke]),
                                        back_5=avg(result["back5"][broke]),
                                        beyond_5_normal_days=avg(result["plus5"][broke]),
                                        mean_rt_bp=avg(book.rt[ids[m]])))
            m_lookup = {t: r for r, t in enumerate(i)}
            for r, t in enumerate(all_i):
                q = m_lookup.get(t)
                row = dict(market=s, level=label, side=side, date=book.date[t], z=book.z[t],
                           full_prior_year=int(x.complete252.iloc[t]), distance_day=dist[t], break_session=outcomes["day"][r],
                           close_1_day=outcomes["plus1"][r], close_5_day=outcomes["plus5"][r],
                           rt_bp=book.rt[t])
                if q is not None:
                    row.update(control=book.date[j[q]], control_break_session=b["day"][q],
                               control_1_day=b["plus1"][q], control_5_day=b["plus5"][q],
                               other_control=book.date[k[q]] if have[q] else "")
                records.append(row)
            for column, name in enumerate(("break5", "hold1", "hold5", "run5", "back5"), 1):
                d = draw[:, :, column] if column < 5 else draw[:, :, 1]-draw[:, :, 3]
                rates = divide(d, draw[:, :, 0])
                book.record(family="levels", h=5, k=.5, side=side, feature=label, state=name,
                            i=i, outcome=align(a[name], i, n), model=align(b[name], i, n),
                            vol="normal_day", sample="approach",
                            shift=rates[:, 0]-rates[:, 1],
                            shift_observed=avg(a[name].astype(float)-b[name]),
                            match=avg(a[name][have].astype(float)-alt[name]), matched_n=have.sum(),
                            extras=matched_extra(a, b, name) | {"all_approaches": len(all_i)},
                            extra_thin=dict(distance_day=dist,
                                            break_session=align(a["day"], i, n),
                                            close_5_day=align(a["plus5"], i, n)))


def first_exit(x, h):
    """First breach of the prior 21-session H/L. No within-bar ordering guess."""
    n = len(x)
    peak = x.hi.rolling(21).max().where(x.obs >= 20).to_numpy()
    trough = x.lo.rolling(21).min().where(x.obs >= 20).to_numpy()
    valid = np.isfinite(peak) & np.isfinite(trough)
    hit = np.zeros(n, bool)
    sgn = np.zeros(n, int)
    data = {k: np.full(n, np.nan) for k in ("tau", "move_em", "move_day",
                                            "overshoot_day", "close_z", "close_em")}
    for t in range(1, h+1):
        up = x.hi.shift(-t).to_numpy() > peak
        dn = x.lo.shift(-t).to_numpy() < trough
        take = valid & ~hit & (up | dn)
        hit |= take
        sgn[take] = (up.astype(int)-dn.astype(int))[take]
        signs = sgn[take]
        sides = np.where(signs == 1, x.hi.shift(-t).to_numpy()[take],
                         x.lo.shift(-t).to_numpy()[take])
        normal = x.day.to_numpy()[take]
        em = x.rv21.to_numpy()[take]*np.sqrt(t)
        old = np.where(signs == 1, peak[take], trough[take])
        start = x.p.to_numpy()[take]
        data["tau"][take] = t
        data["move_em"][take] = signs * (sides-start)/em
        data["move_day"][take] = signs * (sides-start)/normal
        data["overshoot_day"][take] = signs * (sides-old)/normal
        data["close_z"][take] = x.z.shift(-t).to_numpy()[take]
        data["close_em"][take] = (x.p.shift(-t).to_numpy()[take]-start)/em
    for label in ("move_em", "move_day", "overshoot_day"):
        data[label][sgn == 0] = np.nan
    return valid, hit, sgn, data


def calm(book, x, fw, records, summary):
    if book.s not in MANAGED:
        return
    book.window(fw, x.rv21.to_numpy()*np.sqrt(21))
    n = len(x)
    prior, exit_flag, sgn, data = first_exit(x, 21)
    valid = prior & fw.valid.to_numpy() & x.rv21.notna().to_numpy()
    forward5 = forward(x, 5)
    events, windows = {}, {}
    for k in (1., 2.):
        touched = forward5[["up", "down"]].max(axis=1).ge(k*x.rv21*np.sqrt(5))
        bands = sum(touched.shift(-t, fill_value=False).astype(int).to_numpy()
                    for t in (0, 5, 10, 15))
        windows[k] = np.column_stack([touched.shift(-t, fill_value=False).to_numpy()
                                      for t in (0, 5, 10, 15)])
        events[(k, "first_then_again")] = touched.to_numpy() & (bands >= 2)
        events[(k, "one_or_more")] = bands >= 1
        events[(k, "two_or_more")] = bands >= 2
        events[(k, "first_five")] = touched.to_numpy()
    events[(0., "escape")] = exit_flag
    events[(2., "big_close")] = x.z.abs().rolling(21).max().shift(-21).ge(2).to_numpy()
    all_i = np.flatnonzero(x.calm_start.to_numpy() & valid)
    i, j, alt = neighbours(x, valid & x.calm.between(1, 5).to_numpy(), all_i, 21)
    have = alt >= 0
    w = np.column_stack([np.bincount(q, minlength=n) for q in (i, j)])
    out = np.column_stack([valid] + [v & valid for v in events.values()])
    z = weighted_rotations(x.slot.to_numpy(), w, out)
    for c, ((k, name), v) in enumerate(events.items(), 1):
        d = divide(z[0, c], z[0, 0]) - divide(z[1, c], z[1, 0])
        book.record(family="calm", h=21, k=k, side="both", feature="calm21", state=name,
                    i=i, outcome=v, model=align(v[j], i, n), sample="onset",
                    shift=d, shift_observed=avg(v[i].astype(float)-v[j]),
                    match=avg(v[i[have]].astype(float)-v[alt[have]]),
                    matched_n=have.sum(), extras={"all_approaches": len(all_i)},
                    extra_thin=data)
    pairs = dict(zip(i, j))
    for t in all_i:
        when = data["tau"][t]
        row = dict(market=book.s, date=book.date[t], z=book.z[t], rt_bp=book.rt[t],
                   matched=book.date[pairs[t]] if t in pairs else "",
                   first_exit=book.date[t+int(when)] if exit_flag[t] else "",
                   direction=("both" if sgn[t] == 0 else "up" if sgn[t] == 1 else "down")
                   if exit_flag[t] else "unbroken")
        row.update({name: values[t] for name, values in data.items()})
        row.update({f"{name}_{int(k)}": int(v[t]) for (k, name), v in events.items()})
        records.append(row)
    for group, ids, dates in (("all_onsets", all_i, all_i), ("matched", i, i), ("short", j, i)):
        for label, test in (("all", np.ones(n, bool)), ("through_2018", book.yr < SPLIT),
                            ("2019_26", book.yr >= SPLIT)):
            idx = ids[test[dates]]
            row = dict(market=book.s, group=group, period=label, n=len(idx),
                       exits=int(exit_flag[idx].sum()), two_sided=int((exit_flag[idx] & (sgn[idx] == 0)).sum()),
                       mean_rt_bp=avg(book.rt[idx]))
            for name, values in data.items():
                v = values[idx]
                v = v[np.isfinite(v)]
                if name in ("close_z", "close_em"):
                    v = np.abs(v)
                row["median_"+name] = np.median(v) if len(v) else np.nan
                row["p90_"+name] = np.quantile(v, .9) if len(v) else np.nan
            row.update({f"{name}_{int(k)}": avg(v[idx]) for (k, name), v in events.items()})
            for k, values in windows.items():
                trials = values[idx]
                first, later = trials[:, 0], trials[:, 1:].any(axis=1)
                prob = avg(trials.ravel())
                row[f"n_after_first_{int(k)}"] = int(first.sum())
                row[f"later_if_first_{int(k)}"] = avg(later[first])
                row[f"later_if_no_first_{int(k)}"] = avg(later[~first])
                row[f"iid_repeat_{int(k)}"] = 1-(1-prob)**4-4*prob*(1-prob)**3
            summary.append(row)
