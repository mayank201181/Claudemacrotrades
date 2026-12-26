"""Primary first-passage, terminal, corridor, drift and start-state comparisons."""
from __future__ import annotations

import numpy as np
import pandas as pd

from book import avg
from figures import FIGURES
from inference import divide, panel, rotate_grid, weighted_rotations
from inputs import (BASE, CL, CLASSES, FX, FOCUS, RATES, LABELS, N, SPLIT, WORK, disjoint, effective_cost,
                    forward, state_axes, study_window)
from law import HORIZONS, SIDES, STRIKES, WIDTHS, corridor, density, estimation_null, grid, sampled_touch, touch


def vol_names(s, x):
    if s in RATES:
        return ["rv60", "blend60"] + (["move_iv"] if x.move_iv.notna().any() else [])
    return ["rv21", "blend"] + [c for c in x if (c == "iv" or c.startswith("iv_"))
                                and x[c].notna().any()]


def common(x, fw, h, vol):
    scale = x[vol].to_numpy() * np.sqrt(h)
    valid = fw.valid.to_numpy() & np.isfinite(scale) & (scale > 0)
    return scale, valid


def regime(x):
    z = x.lowvol.to_numpy() * 2 + x.trend.to_numpy()
    return np.nan_to_num(z, nan=4.).astype(int)


def peer_path(s, x, fw, h, k):
    """One common forecast benchmark across markets, on the RV21 definition."""
    scale, valid = common(x, fw, h, BASE[s])
    u = fw.up.to_numpy() >= k * scale
    d = fw.down.to_numpy() >= k * scale
    fu = fw.terminal.to_numpy() > k * scale
    fd = -fw.terminal.to_numpy() > k * scale
    return np.column_stack((valid, u, d, fu, fd, ~(u|d))).astype(float) * valid[:, None]


def build_peers(data, asset, mode="hl"):
    """Leave-one-market-out donor bank. Same-date peers are retrospective only."""
    for h in HORIZONS:
        bank = np.zeros((len(STRIKES), 4, N, 6), dtype=np.int16)
        if asset == "commodity":
            silver = np.zeros_like(bank)
        for s in CLASSES[asset]:
            if s == "XAGUSD":
                continue
            x = data[s]
            fw = study_window(s, forward(x, h, mode))
            r = regime(x)
            ok = r < 4
            for j, k in enumerate(STRIKES):
                a = peer_path(s, x, fw, h, k)
                bank[j, r[ok], x.slot.to_numpy()[ok]] += a[ok].astype(np.int16)
                if s == "SILVER":
                    silver[j, r[ok], x.slot.to_numpy()[ok]] += a[ok].astype(np.int16)
        if asset == "commodity":
            np.save(WORK / f"silver_{h}.npy", silver)
        np.save(WORK / f"peers_{asset}_{mode}_{h}.npy", bank)


def donors(bank, j, s, x, fw, h, k):
    r = regime(x)
    a = bank[j, np.minimum(r, 3), x.slot.to_numpy()].astype(float)
    if s != "XAGUSD":
        a -= peer_path(s, x, fw, h, k)
    else:
        # Do not compare spot silver with the nearly identical future.
        dup = np.load(WORK / f"silver_{h}.npy", mmap_mode="r")
        a -= dup[j, np.minimum(r, 3), x.slot.to_numpy()]
    a[r == 4, :] = 0.
    return a


def matched(y, i, baseline):
    ref = baseline[i]
    use = np.isfinite(ref)
    return avg(y[i][use].astype(float) - ref[use]), int(use.sum())


def details(y, d, i, years):
    def one(sub, prefix):
        nh, nf = int(y[sub].sum()), int(d[sub].sum())
        return {prefix+"starts": len(sub), prefix+"touches": nh,
                prefix+"finishes": nf, prefix+"touch_to_digital": nh/nf if nf else np.nan,
                prefix+"finish_given_touch": nf/nh if nh else np.nan,
                prefix+"digital_rate": nf/len(sub) if len(sub) else np.nan}
    return one(i, "") | one(i[years[i] < SPLIT], "early_") | one(i[years[i] >= SPLIT], "late_")


def primary(book, x, fw, h, vol, bank, mode="hl"):
    s = book.s
    scale, valid = common(x, fw, h, vol)
    book.window(fw, scale)
    # An unavailable horizon still occupies its preregistered cells at p=1.
    slots = x.slot.to_numpy()
    cost = effective_cost(s, x, scale)
    paths = fw[["up", "down", "terminal"]].to_numpy()
    non = disjoint(x, h)
    carry = x.carry.to_numpy()
    drift = x[["mu_const", "mu_carry", "mu_trend"]].to_numpy().cumsum(axis=1) * np.sqrt(h)
    if s not in FX:
        missing = ~np.isfinite(drift[:, 2])
        reduced = x[["red_const", "red_zero", "red_trend"]].to_numpy().cumsum(axis=1) * np.sqrt(h)
        drift[missing] = reduced[missing]
    fitted = np.isfinite(drift[:, 2])
    sims = rotate_grid(slots, paths, valid, scale, non, fitted, carry)
    for j, k in enumerate(STRIKES):
        up = paths[:, 0] >= k * scale
        down = paths[:, 1] >= k * scale
        spot = paths[:, 2]
        peers = donors(bank, j, s, x, fw, h, k)
        touch_rt = 200 * density(k) * cost
        model = touch(k) if mode == "hl" else grid(k, h)
        inside_model = corridor(k) if mode == "hl" else grid(k, h, True)
        for l, sampling in enumerate(("overlap", "nonoverlap")):
            sample = sampling if mode == "hl" else mode+"_"+sampling
            a = sims[:, l, j]
            i = np.flatnonzero(valid & (non if l else True))
            assert a[0, 0] == len(i)
            attr = dict(h=h, k=k, vol=vol, sample=sample)
            for side_idx, (side, sign) in enumerate(SIDES, 1):
                hit = up if side_idx == 1 else down
                done = sign * spot > k * scale
                if (valid & done & ~hit).any():
                    raise ValueError("Terminal breach without a touch")
                more = details(hit, done, i, book.yr)
                if mode == "hl" and vol == BASE[s]:
                    ref_t = estimation_null(k, int(vol[2:]))
                    more["iid_estimated_model"] = ref_t
                    more["gap_vs_estimation"] = avg(hit[i]) - ref_t
                ref = divide(peers[:, side_idx], peers[:, 0])
                gap, n = matched(hit, i, ref)
                book.record(**attr, family="touch", side=side, i=i, outcome=hit,
                            model=model, shift=divide(a[:, side_idx], a[:, 0]),
                            shift_observed=avg(hit[i]), match=gap, matched_n=n,
                            rt_pts=touch_rt, extras=more)
                more.pop("iid_estimated_model", None)
                more.pop("gap_vs_estimation", None)
                idx = i[hit[i]]
                ref = divide(peers[:, side_idx+2], peers[:, side_idx])
                gap, n = matched(done, idx, ref)
                more = more | dict(digital_rt_points=avg(touch_rt[i])/2,
                                   digital_model=touch(k)/2)
                book.record(**attr, family="finish", side=side, i=idx, outcome=done,
                            model=touch(k)/2/model, shift=divide(a[:, side_idx+2], a[:, side_idx]),
                            shift_observed=avg(done[idx]), match=gap, matched_n=n,
                            rt_pts=touch_rt/2, extras=more)
            if k in WIDTHS and s in FIGURES and mode == "hl":
                contained = ~(up | down)
                gap, n = matched(contained, i, divide(peers[:, 5], peers[:, 0]))
                book.record(**attr, family="dnt", side="both", i=i, outcome=contained,
                            model=inside_model, shift=divide(a[:, 5], a[:, 0]),
                            shift_observed=avg(contained[i]), match=gap, matched_n=n,
                            rt_pts=2*touch_rt)
        if vol == BASE[s]:
            directional(book, x, h, k, valid, fitted, up, down, drift, carry,
                        peers, sims[:, :, j], touch_rt, mode, model)
    if vol == "rv21" and s in FIGURES and mode == "hl":
        states(book, x, fw, h, valid, scale, cost)


def directional(book, x, h, k, valid, fitted, up, down, drift, carry,
                peers, sims, touch_rt, mode, model):
    peer = divide(peers[:, 1]-peers[:, 2], peers[:, 0])
    raw = up.astype(float) - down
    dirs = [("side", valid, 0, 0., 1.)]
    def tilted(mu):
        return touch(k, mu) if mode == "hl" else sampled_touch(k, h, mu)
    pred = tilted(drift) - tilted(-drift)
    dirs.append(("residual_side", valid & fitted, 2, pred[:, 2], 1.))
    if book.s in FX:
        dirs.append(("carry_side", valid & (np.abs(carry) >= .03), 3, 0., np.sign(carry)))
    for kind, use, code, ref, sign in dirs:
        i = np.flatnonzero(use)
        values = raw * sign
        gap, n = matched(values, i, peer * sign)
        sh = sims[:, code]
        direction = "earning_minus_paying" if code == 3 else "up_minus_down"
        extras = dict(up_rate=avg(up[i]), down_rate=avg(down[i]),
                      both_rate=avg((up & down)[i]),
                      symmetric_excess=avg((up[i].astype(float)+down[i])/2)-model)
        if code == 2:
            p = pred[i]
            mu = drift[i, 2]
            extras.update(carry_fit_n=int(x.mu_carry.notna().to_numpy()[i].sum()),
                          intercept_component=avg(p[:, 0]),
                          carry_component=avg(p[:, 1]-p[:, 0]),
                          trend_component=avg(p[:, 2]-p[:, 1]),
                          tail_after_drift=avg((up[i].astype(float)+down[i] -
                                                tilted(mu) - tilted(-mu))/2),
                          terminal_tail_after_drift=avg(np.abs(book.paths[i, 2]-mu) >= k)-touch(k))
        if code == 3:
            extras["earning_rate"] = avg(np.where(carry[i] > 0, up[i], down[i]))
            extras["paying_rate"] = avg(np.where(carry[i] > 0, down[i], up[i]))
        book.record(family=kind, h=h, k=k, side=direction, i=i, outcome=values,
                    vol=BASE[book.s], sample="overlap" if mode=="hl" else mode+"_overlap",
                    model=ref, shift=divide(sh[:, 1]-sh[:, 2], sh[:, 0]),
                    shift_observed=avg(values[i]), match=gap, matched_n=n,
                    rt_pts=2*touch_rt, extras=extras)


def strata(x, axis):
    # No match on the feature being tested. The split is always exact.
    key = 4 * (x.yr.to_numpy() >= SPLIT).astype(float)
    if axis != "vol":
        key += 2 * x.lowvol.to_numpy()
    if axis != "trend":
        key += x.trend.to_numpy()
    return np.nan_to_num(key, nan=8).astype(int)


def match_weights(key, is_case, is_other):
    """Within each cell, every case gets the mean of all same-cell controls."""
    nc = np.bincount(key[is_case], minlength=9)
    nb = np.bincount(key[is_other], minlength=9)
    case = is_case & (nb[key] > 0) & (key < 8)
    other = is_other * (key < 8) * (nc[key] / np.maximum(1, nb[key]))
    return case.astype(float), other


def states(book, x, fw, h, valid, scale, cost):
    # Each contrast separately. No fitted combinations or calendar hindsight.
    axes = state_axes(x, h) | {"month": x.mon.to_numpy()}
    lab = LABELS | {"month": {j: f"{j:02d}" for j in range(1, 13)}}
    groups, weights, labels = [], [], []
    for axis, values in axes.items():
        if axis == "carry" and book.s not in FX:
            continue
        strata_key = strata(x, axis)
        known = valid & np.isfinite(values)
        for value, name in lab[axis].items():
            flag = values == value
            a, b = match_weights(strata_key, known & flag, known & ~flag)
            weights.extend([a, b])
            groups.append(np.flatnonzero(known & flag))
            labels.append((axis, name))
    outcomes, names = [valid], []
    for k in STRIKES:
        up = fw.up.to_numpy() >= k * scale
        down = fw.down.to_numpy() >= k * scale
        for side, hit in (("up", up), ("down", down)):
            names.append((k, side, touch(k), 200 * density(k) * cost))
            outcomes.append(hit & valid)
        if k in WIDTHS:
            names.append((k, "both", corridor(k), 400 * density(k) * cost))
            outcomes.append(~(up|down) & valid)
    # A rotation acts on complete normalized excursions. Use an independent
    # normalization in each shifted arm to avoid turning holes into no-hits.
    sh = weighted_rotations(x.slot.to_numpy(), np.column_stack(weights),
                            np.column_stack(outcomes))
    for g, ((axis, state), i) in enumerate(zip(labels, groups)):
        m = int(weights[2*g].sum())
        ca, co = sh[2*g], sh[2*g+1]
        if not np.isclose(ca[0, 0], m) or not np.isclose(co[0, 0], m):
            raise ValueError("Common support changed")
        for o, (k, side, ref, stress) in enumerate(names, 1):
            if axis == "month" and side != "both":
                continue
            y = outcomes[o]
            family = "dnt_state" if side == "both" else "state"
            cont = divide(ca[o], ca[0]) - divide(co[o], co[0])
            match = float(np.dot(weights[2*g] - weights[2*g+1], y) / m) if m else np.nan
            book.record(family=family, h=h, k=k, side=side, feature=axis, state=state,
                        i=i, outcome=y, model=ref, shift=cont, shift_observed=match,
                        match=match, matched_n=m, rt_pts=stress,
                        extras=dict(matched_case_rate=ca[o, 0]/m if m else np.nan,
                                    matched_control_rate=co[o, 0]/m if m else np.nan,
                                    unique_controls=int((weights[2*g+1] > 0).sum())))
