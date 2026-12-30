"""Descriptive date-weighted summaries of the fixed market tests."""
import numpy as np
import pandas as pd

from book import avg
from figures import MANAGED
from inference import best_years, divide, panel, score_test
from inputs import (ADDED, BASE, CLASSES, CL, DAYS, FX, INDEX, LABELS, N, SPLIT,
                    YEAR0, disjoint, effective_cost, forward, state_axes, study_window)
from law import HORIZONS, STRIKES, WIDTHS, corridor, density, grid, touch

DATE = panel(INDEX.to_numpy(), DAYS.strftime("%Y-%m-%d").to_numpy(), "", object)
YEAR = panel(INDEX.to_numpy(), DAYS.year.to_numpy(), -1, int)
BLOCK = panel(INDEX.to_numpy(), (2*(DAYS.year-YEAR0)+(DAYS.month > 6)).to_numpy(), -1, int)


def assemble(s, x, h, mode):
    fw = study_window(s, forward(x, h, mode))
    scale = x[BASE[s]].to_numpy() * np.sqrt(h)
    booked = fw.valid.to_numpy() & np.isfinite(scale) & (scale > 0)
    slots = x.slot.to_numpy()
    a = dict(valid=booked, up=fw.up.to_numpy()/scale, down=fw.down.to_numpy()/scale,
             end=fw.terminal.to_numpy()/scale, nocross=disjoint(x,h),
             strict=fw.strict.to_numpy(), highcarry=(x.carry.abs().ge(.03)).to_numpy(),
             carry=x.carry.to_numpy(), rt=x.rt_bp.to_numpy(), c=effective_cost(s, x, scale))
    for key, y in state_axes(x, h).items():
        a["tag_"+key] = y
    return {k: panel(slots, v, False if v.dtype == bool else np.nan,
                     bool if v.dtype == bool else float) for k, v in a.items()}


def pooled(data, *, only_fx=False):
    """One vote per start date, including in the drop-class checks.

    These are prespecified descriptive portfolios of the primary rows. No
    additional claims, ranking or grades are based on group estimates.
    """
    rows = []
    universe_main = [s for s in data if s != "XAGUSD"]
    groups = {
        "FX": FX, "dollar": FX[:21], "cross": FX[21:], "managed": MANAGED,
        "other_FX": [s for s in FX if s not in MANAGED],
        "JPY_cross": ["EURJPY", "AUDJPY"], "all_JPY": ["USDJPY", "EURJPY", "AUDJPY"],
        "G10_USD": FX[:9], "all": universe_main,
        **ADDED, **{"ex_"+key: [s for s in universe_main if s not in v] for key, v in CLASSES.items()}}
    for h in HORIZONS:
        for mode in ("hl", "close"):
            universe = FX if only_fx else list(data)
            if only_fx and mode == "close":
                continue
            frames = {s: assemble(s, data[s], h, mode) for s in universe}
            for name, members in groups.items():
                if only_fx and (name == "all" or name.startswith("ex_") or name in ADDED):
                    continue
                if mode == "close" and name not in ("rates", "all", "FX"):
                    continue
                f = {k: np.array([frames[s][k] for s in members]) for k in frames[members[0]]}
                cases = {"all": f["valid"]}
                if name in ("FX", "managed", "JPY_cross", "other_FX") and mode == "hl":
                    cases["strict_ny"] = f["valid"] & f["strict"]
                    cases["earning"] = f["valid"] & f["highcarry"]
                if name == "FX" and mode == "hl":
                    for feature, lab in LABELS.items():
                        for key, val in lab.items():
                            cases[feature+"_"+val] = f["valid"] & (f["tag_"+feature] == key)
                for tag, valid in cases.items():
                    up, dn, end = f["up"], f["down"], f["end"]
                    if tag == "earning":
                        flip = f["carry"] < 0
                        up, dn = np.where(flip, dn, up), np.where(flip, up, dn)
                        end = np.where(flip, -end, end)
                    for sample in ("overlap", "nonoverlap"):
                        if sample == "nonoverlap" and tag not in ("all", "vol_low", "vol_high"):
                            continue
                        keep = valid & f["nocross"] if sample == "nonoverlap" else valid
                        n = keep.sum(axis=0)
                        i = np.flatnonzero(n)
                        if not len(i):
                            continue
                        def means(value):
                            return np.where(keep, value, 0.).sum(axis=0)[i]/n[i]
                        attr = dict(group=name, tag=tag, h=h, mode=mode, sample=sample)
                        bp, exp_cost = means(f["rt"]), means(f["c"])
                        # Compute group rates after grouping markets by date.
                        for k in STRIKES:
                            if tag != "all" and k not in (1., 2.):
                                continue
                            hit_up, hit_down = up >= k, dn >= k
                            ref = touch(k) if mode == "hl" else grid(k, h)
                            series = [("up", hit_up, end > k, ref), ("down", hit_down, end < -k, ref),
                                      ("up-down", hit_up.astype(float) - hit_down, None, 0.)]
                            if k in WIDTHS:
                                series.append(("dnt", ~(hit_up | hit_down), None,
                                               corridor(k) if mode == "hl" else grid(k, h, True)))
                            for side, outcome, beyond, model in series:
                                y = means(outcome)
                                d = means(beyond) if beyond is not None else np.full(len(i), np.nan)
                                cost = exp_cost * 200*density(k)*(1 if beyond is not None else 2)
                                for period, p in (("all", np.ones(len(i), bool)),
                                                  ("through_2018", YEAR[i] < SPLIT),
                                                  ("2019_26", YEAR[i] >= SPLIT)):
                                    if not p.any():
                                        continue
                                    delta = y[p]-model
                                    years = YEAR[i][p]
                                    row = dict(**attr, k=k, side=side, period=period,
                                               n_dates=int(p.sum()), n_windows=int(n[i][p].sum()),
                                               first=DATE[i][p][0], last=DATE[i][p][-1],
                                               real=avg(y[p]), model=model, gap=avg(delta),
                                               digital=avg(d[p]), rt_bp=avg(bp[p]),
                                               rt_stress_points=avg(cost[p]))
                                    if beyond is not None:
                                        row.update(finish_given_touch=avg(d[p])/avg(y[p]) if avg(y[p]) else np.nan,
                                                   ratio=avg(y[p])/avg(d[p]) if avg(d[p]) else np.nan)
                                    if period == "all":
                                        annual, omit = best_years(years, delta, np.ones(len(delta)), avg(delta))
                                        _, half, blocks = score_test(BLOCK[i][p], delta)
                                        row.update(half95=half, blocks=blocks,
                                                   drop_two=annual, ex_best=omit,
                                                   ex_08_20=avg(delta[~np.isin(years, [2008, 2020])]))
                                    rows.append(row)
    return pd.DataFrame(rows)
