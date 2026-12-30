"""Supporting tables. Dates share one vote, including for percentiles and tail means."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from config import (DELAYED, DIR_H, IV_BUFFER, OUT, PERIODS, TICKER, VOL_H)
from outcomes import (GAP, IMPLIED, K, NAMES, P, PRIOR, VOL, discrete_walk)
from panel import STATES


def save(frame, name):
    fmt = dict(index=False, float_format="%.9g")
    if name.endswith(".gz"):
        fmt["compression"] = {"method": "gzip", "mtime": 0, "compresslevel": 4}
    frame.to_csv(OUT / name, **fmt)


def weight(days):
    _, i, n = np.unique(days, return_inverse=True, return_counts=True)
    return 1. / (n[i] * len(n))


def quantile(x, w, p=.5):
    """Weighted empirical inverse. Midpoint when the target exactly splits the mass."""
    if len(x) == 0:
        return np.nan
    order = np.argsort(x)
    weights = w[order]
    mass = np.cumsum(weights)
    threshold = p * mass[-1]
    k = min(np.searchsorted(mass, threshold - 1e-12), len(mass)-1)
    if k < len(x)-1 and abs(mass[k] - threshold) < 1e-11:
        return .5 * (x[order[k]] + x[order[k+1]])
    return x[order[k]]


def worst_tenth(x, w):
    order = np.argsort(-x)
    ww = w[order] / w.sum()
    fraction = np.minimum(ww, np.maximum(.1 - (ww.cumsum() - ww), 0.))
    return 10 * np.dot(x[order], fraction)


def select(e, cells, nb):
    era = e.era.to_numpy()
    for i, c in enumerate(cells[:nb]):
        for k, period in enumerate(PERIODS):
            ids = c.ids if k == 0 else c.ids[era[c.ids] == k-1]
            if ids.size:
                yield i, c, k, period, ids


def signed(x):
    return np.sign(x)


def direction_tables(e, y, cells, nb):
    days, dates = e.day.to_numpy(), e.date.dt.strftime("%Y-%m-%d").to_numpy()
    rows = []
    for _, c, _, period, ids in select(e, cells, nb):
        for j, h in enumerate(DIR_H):
            i = ids[np.isfinite(y.raw[ids, j])]
            if not len(i):
                continue
            w = weight(days[i])
            raw, cost = y.raw[i, j], y.cost[i]
            r = dict(cell=c.key, entry=y.entry, period=period, h=h, n=len(i), dates=len(np.unique(days[i])),
                     first=dates[i[0]], last=dates[i[-1]], same=w @ (raw > 0), fade=w @ (raw < 0),
                     flat=w @ (raw == 0), median=quantile(raw, w), mean=w @ raw, cost=w @ cost,
                     net_follow=w @ (raw - cost), net_fade=w @ (-raw - cost),
                     net_follow_2x=w @ (raw - 2*cost), net_fade_2x=w @ (-raw - 2*cost),
                     follow_win=w @ (raw > cost), fade_win=w @ (raw < -cost))
            b = i[np.isfinite(y.control[i, j])]
            if len(b):
                u = weight(days[b])
                r.update(pairs=len(b), matched_dates=len(np.unique(days[b])),
                         paired_same=u @ y.raw[b, 4+j], ordinary_same=u @ y.control[b, 4+j],
                         paired_fade=u @ y.raw[b, 8+j], ordinary_fade=u @ y.control[b, 8+j],
                         paired_mean=u @ y.raw[b, j], ordinary_mean=u @ y.control[b, j],
                         paired_median=quantile(y.raw[b, j], u), ordinary_median=quantile(y.control[b, j], u),
                         paired_cost=u @ y.cost[b], ordinary_cost=u @ y.other_cost[b, j])
            rows.append(r)
    return pd.DataFrame(rows)


def path_tables(e, y, cells, nb):
    days = e.day.to_numpy()
    paths, tails = [], []
    for _, c, _, period, ids in select(e, cells, nb):
        i = ids[np.isfinite(y.raw[ids, P["one"]])]
        if not len(i):
            continue
        w = weight(days[i])
        record = dict(cell=c.key, entry=y.entry, period=period, n=len(i), dates=len(np.unique(days[i])))
        raw = y.raw[i]
        r = dict(record, further_from_entry=w @ raw[:, 32])
        for j, name in enumerate(("full", "half", "one")):
            outcome = raw[:, P[name]]
            gap = y.ref["gap_" + name][i]
            later = gap == 0
            hit = outcome > 0
            r[name] = w @ outcome
            r["rw_" + name] = w @ y.ref["rw_" + name][i]
            r["rvwalk_" + name] = w @ y.ref["rvwalk_" + name][i]
            r["gap_" + name] = w @ gap
            r["alive_" + name] = (weight(days[i[later]]) @ outcome[later] if later.any() else np.nan)
            r["median_day_" + name] = quantile(raw[hit, 23+j], weight(days[i[hit]])) if hit.any() else np.nan
            mixture = w @ y.ref["rw_days_" + name][i]
            r["rw_median_day_" + name] = np.searchsorted(mixture, .5 * mixture[-1])
            m = i[np.isfinite(y.control[i, 12+j])]
            if len(m):
                wm = weight(days[m])
                r["paired_" + name] = wm @ y.raw[m, 12+j]
                b = i[hit & np.isfinite(y.control[i, 23+j])]
                if len(b):
                    r["paired_day_" + name] = quantile(y.raw[b, 23+j], weight(days[b]))
                    r["ordinary_day_" + name] = quantile(y.control[b, 23+j], weight(days[b]))
                r["ordinary_" + name] = wm @ y.control[m, 12+j]
            if j < 2:
                race = raw[:, 15+j]
                r["one_before_" + name] = w @ (race > 0)
                r[name + "_before_one"] = w @ (race < 0)
                r["ambiguous_" + name] = w @ raw[:, 33+j]
                r["neither_" + name] = w @ raw[:, 35+j]
                r["rw_one_before_" + name] = w @ y.ref["rw_one_before_" + name][i]
                r["rw_" + name + "_before_one"] = w @ y.ref["rw_" + name + "_before"][i]
        paths.append(r)
        t = dict(record, cost=w @ y.cost[i])
        for n, label in [(30, "follow"), (31, "fade")]:
            excursion = raw[:, n]
            loss = excursion + y.cost[i]
            t[label + "_median_gross"] = quantile(excursion, w)
            t[label + "_median"] = quantile(loss, w)
            t[label + "_p90"] = quantile(loss, w, .90)
            t[label + "_worst_tenth"] = worst_tenth(loss, w)
            t[label + "_worst"] = loss.max()
        tails.append(t)
    return pd.DataFrame(paths), pd.DataFrame(tails)


def vol_tables(e, events, y, cells, nb):
    rows = []
    days = e.day.to_numpy()
    amount = e.iv_cost.to_numpy()
    on_time = e["iv_" + y.entry + "_ok"].to_numpy(bool)
    rate = e.asset.eq("Rates").to_numpy()
    for _, c, _, period, ids in select(e, cells, nb):
        for j, h in enumerate(VOL_H):
            i = ids[np.isfinite(y.raw[ids, 17+j])]
            if not len(i):
                continue
            w = weight(days[i])
            r = dict(cell=c.key, entry=y.entry, period=period, h=h, n=len(i),
                     dates=len(np.unique(days[i])), ratio=1 + w @ y.raw[i, 17+j],
                     median_ratio=1 + quantile(y.raw[i, 17+j], w),
                     quieter=w @ (y.raw[i, 17+j] < 0))
            if rate[i].all() or not rate[i].any():
                r.update(unit="annual yield bp" if rate[i].all() else "annual %",
                         mean_prior=w @ y.data[events[i], PRIOR], mean_after=w @ y.data[events[i], VOL+j])
            b = i[np.isfinite(y.control[i, 17+j])]
            if len(b):
                u = weight(days[b])
                r.update(matched_n=len(b), matched_ratio=1+u @ y.raw[b, 17+j],
                         ordinary_ratio=1+u @ y.control[b, 17+j])
            k = ids[np.isfinite(y.raw[ids, 20+j])]
            if len(k):
                u = weight(days[k])
                g = y.raw[k, 20+j]
                fee = y.iv_cost[k]
                r.update(iv_n=len(k), iv_dates=len(np.unique(days[k])),
                         iv_observable=int(on_time[k].sum()), iv_unavailable_at_entry=int((~on_time[k]).sum()),
                         iv_ratio=1+u @ g, iv_median_ratio=1+quantile(g, u),
                         realized_above_iv=u @ (g > 0), buy_after_buffer=u @ (g > fee),
                         sell_after_buffer=u @ (g < -fee), cost_over_iv=u @ fee,
                         net_buy_over_iv=u @ (g-fee), net_sell_over_iv=u @ (-g-fee),
                         variance_gap=u @ ((g+1)**2 - 1),
                         long_loss_tail=worst_tenth(fee-g, u), short_loss_tail=worst_tenth(fee+g, u))
                if rate[k].all() or not rate[k].any():
                    iv = y.data[events[k], IMPLIED]
                    rv = y.data[events[k], VOL+j]
                    r.update(iv_unit="annual yield bp" if rate[k].all() else "annual %",
                             iv_gap=u @ (rv - iv), iv_roundtrip=u @ amount[k],
                             net_buy=u @ (rv - iv - amount[k]), net_sell=u @ (iv - rv - amount[k]))
                a = k[np.isfinite(y.control[k, 20+j])]
                if len(a):
                    w2 = weight(days[a])
                    r.update(iv_matched_n=len(a), iv_paired_ratio=1+w2 @ y.raw[a, 20+j],
                             iv_ordinary_ratio=1+w2 @ y.control[a, 20+j],
                             iv_paired_cost=w2 @ y.iv_cost[a], iv_ordinary_cost=w2 @ y.other_cost[a, 20+j])
            rows.append(r)
    return pd.DataFrame(rows)


def thin(x, events, e, cells, nb, y, info):
    from placebos import sparse_reference
    rows, specs, actual = [], [], []
    meta = e[["market", "date", "z"]].copy()
    meta.date = meta.date.dt.strftime("%Y-%m-%d")
    records = meta.to_dict("records")
    for g, c, k, period, ids in select(e, cells, nb):
        if not c.market:
            continue
        for test in NAMES[:K]:
            j = P[test]
            i = ids[np.isfinite(y.raw[ids, j])]
            if not 3 <= len(i) <= 9:
                continue
            v = y.raw[i, j]
            case = len(specs)
            specs.append([j, len(i)] + list(events[i]) + [-1] * (9 - len(i)))
            actual.append(np.median(v) if j >= 23 else np.mean(v))
            n = np.count_nonzero(v)
            fair = binomtest(int((v > 0).sum()), n).pvalue if n and (j < 4 or j >= 26) else np.nan
            for event in i:
                r = dict(records[event], study=case, cell=c.key, entry=y.entry, period=period,
                         measure=test, n=len(i), outcome=y.raw[event, j],
                         ordinary=y.control[event, j], fair_sign_p=fair,
                         shifted_p=info["p"][k, g, j], shifted_draws=info["draws"][k, g, j],
                         matched_dates=info["n_match"][k, g, j],
                         cost=y.cost[event] if j < 4 or j >= 26 else (y.iv_cost[event] if 20 <= j < 23 else np.nan),
                         following_5=y.raw[event, 2], full=y.raw[event, 12], half=y.raw[event, 13],
                         one=y.raw[event, 14], warning="Thin, descriptive only")
                rows.append(r)
    if not rows:
        return pd.DataFrame()
    p, n = sparse_reference(x, y, specs, actual)
    t = pd.DataFrame(rows)
    idx = t.pop("study").to_numpy()
    t["raw_shift_p"] = p[idx]
    t["raw_shift_draws"] = n[idx]
    return t


def casebook(x, events, matches, y):
    fields = ["market", "tier", "asset", "date", "source", "close_utc", "available_utc",
              "z", "sign", "band", "floor_used", "cost", "peers", "peer_big", "peer_same",
              "event_name", "action_name", "iv_index", "iv_utc", "iv_close_ok", "iv_open_ok",
              "iv_cost", "age_hours", "carry", "location", "finish_close", "roll", *STATES]
    fields += [k + "_utc" for k in ("vix_high", "move_high", "evz_high", "fxrv_high")]
    f = x.iloc[events][fields].reset_index(drop=True)
    f["entry"] = y.entry
    if y.entry == "close":
        f["finish"] = f.finish_close
        f.loc[f.available_utc > f.close_utc, "location"] = np.nan
    dates = np.r_[x.date.dt.strftime("%Y-%m-%d").to_numpy(), np.array([""], object)]
    for j in range(matches.shape[1]):
        f["match" + str(j+1)] = dates[matches[:, j]]
    for h in (1, 2, 5, 10, 21):
        j = events + h
        t = np.minimum(j, len(x)-1)
        valid = ((j < len(x)) & (x.segment.values[t] == x.segment.values[events])
                 & (x.era.values[t] == x.era.values[events]))
        f["date_" + str(h)] = dates[np.where(valid, t, -1)]
    f["open_gap"] = y.data[events, GAP] * f.sign
    for name, values in y.ref.items():
        if values.ndim == 1:
            f[name] = np.where(np.isfinite(y.raw[:, 12]), values, np.nan)
    f["iv_cost_ratio"] = y.iv_cost
    return pd.concat([f, pd.DataFrame(y.raw, columns=NAMES),
                      pd.DataFrame(y.control, columns=["ordinary_" + key for key in NAMES[:K]])], axis=1)


def close_monitoring(x, events, e, cells, nb):
    """Fixing-only paths: discrete end-of-session threshold observations, no opening claim."""
    sign, amp = e.sign.to_numpy(), e.z.abs().to_numpy()
    v = np.stack([((x.close.shift(-h)-x.close) / x.normal).where(
        (x.segment == x.segment.shift(-h)) & (x.era == x.era.shift(-h))
    ).to_numpy()[events] * sign for h in range(1, 11)], axis=1)
    valid = np.isfinite(v).all(axis=1)
    rows = []
    days = e.day.to_numpy()
    for _, c, _, period, ids in select(e, cells, nb):
        if c.market not in DELAYED and c.tier not in {"fixing", "proxy"}:
            continue
        i = ids[valid[ids]]
        if not len(i):
            continue
        w = weight(days[i])
        r = dict(cell=c.key, period=period, n=len(i), dates=len(np.unique(days[i])),
                 cost=w @ e.cost.to_numpy()[i])
        for name, distance, path in [("full", amp[i], -v[i]), ("half", amp[i]/2, -v[i]),
                                     ("one", np.ones(len(i)), v[i])]:
            hit = path >= distance[:, None]
            anyhit = hit.any(axis=1)
            r[name] = w @ anyhit
            r["walk_" + name] = w @ discrete_walk(distance)
            r["median_" + name] = quantile(hit.argmax(axis=1)[anyhit] + 1, w[anyhit])
            r["follow_mae_p90"] = quantile(np.maximum(0., -v[i].min(axis=1)) + e.cost.values[i], w, .9)
            r["fade_mae_p90"] = quantile(np.maximum(0., v[i].max(axis=1)) + e.cost.values[i], w, .9)
        rows.append(r)
    return pd.DataFrame(rows)
