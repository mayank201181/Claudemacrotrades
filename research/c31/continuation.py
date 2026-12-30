"""What happened to the flow itself? Endings, first reversals and opposing prices."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .inference import NA, cluster, mean, median, up
from .match import RUNS, DIRECTIONS, screens, SCREENS
from .observations import KR
from .prices import GRID, LABEL, BOUNDARY, YEAR, HORIZONS, date_label


def flow_path(d, h):
    """Next h actual flow observations after the gate. No unreported future known today."""
    amount = d.f.flow.to_numpy()
    nxt = d.date.searchsorted(GRID, side="right")
    end = nxt+h-1
    index = np.minimum(end, len(amount)-1)
    total = pd.Series(amount).rolling(h).sum().to_numpy()
    obs = np.where((end < len(amount)) & ((GRID >= BOUNDARY) == (d.gate[index] >= BOUNDARY)),
                   total[index], np.nan)
    return obs, d.gate[index]


def follow(d, s, h, paths, null):
    x, exits = paths
    i = np.flatnonzero(s.mask & np.isfinite(x[d.gate]))
    j = s.control[i]
    a, b = d.gate[i], d.gate[j.clip(min=0)]
    use = (j >= 0) & (exits[b] < a) & np.isfinite(x[b])
    side = -1 if s.direction == "sell" else 1
    if s.family == "turn":
        side *= -1
    raw, raw_x = cluster(a, x[a])
    a, b = a[use], b[use]
    unique, after, ctrl = cluster(a, x[a], x[b])
    diff = after-ctrl
    p, n_draws = null.paired(x, a, b, mean(diff))
    return dict(line=d.key, window=d.w, frequency=d.line.freq, family=s.family, screen=s.name,
                side=s.direction, next_reports=h, raw_n=len(raw), raw_median_usdm=median(raw_x),
                raw_reverses=up(-side*raw_x), n=len(unique), next_median_usdm=median(after),
                next_reverses=up(-side*after), usual_reverses=up(-side*ctrl), usual_median_usdm=median(ctrl),
                mean_gap_usdm=mean(diff), pre_n=int((unique < BOUNDARY).sum()),
                pre_gap=mean(diff[unique < BOUNDARY]), late_n=int((unique >= BOUNDARY).sum()),
                late_gap=mean(diff[unique >= BOUNDARY]), p=p, valid_draws=n_draws)


def episodes(d):
    """One record per run of at least five, including zeros, missing prints and right censoring."""
    run = d.f.run.to_numpy()
    vals = d.f.flow.to_numpy()
    for i in np.flatnonzero(np.abs(run) == 5):
        k = i
        while k+1 < len(run) and run[k]*run[k+1] > 0:
            k += 1
        start = i-4
        first = k+1
        why = ("open" if first == len(run) else "gap" if not np.isfinite(vals[first]) else
               "zero" if not run[first] else "first_opposite")
        yield dict(line=d.key, frequency=d.line.freq, side="buy" if run[i]>0 else "sell",
                   start=LABEL[d.date[start]], fifth=LABEL[d.date[i]], last=LABEL[d.date[k]],
                   length=int(abs(run[k])), usd_mn=float(vals[start:k+1].sum()), ending=why,
                   next_date=LABEL[d.date[first]] if why != "open" else "",
                   next_usd_mn=vals[first] if why != "open" else NA)


def duration(records, lines):
    table = []
    for key in lines:
        if lines[key].freq == "monthly":
            continue
        for sign in DIRECTIONS:
            for count in RUNS:
                pool = [u for u in records if u["line"] == key and u["side"] == sign and u["length"] >= count]
                for split in ("all", "through2018", "2019on"):
                    use = [u for u in pool if split == "all" or
                           (u["fifth"] < "2019-01-01" and (u["next_date"] or u["last"]) < "2019-01-01" if split == "through2018"
                            else u["start"] >= "2019-01-01")]
                    done = [u for u in use if u["ending"] in ("first_opposite", "zero")]
                    flips = [u for u in done if u["ending"] == "first_opposite"]
                    table.append(dict(line=key, side=sign, reached=count, split=split, n=len(use),
                                      closed=len(done), gap=sum(u["ending"]=="gap" for u in use),
                                      live=sum(u["ending"]=="open" for u in use), flips=len(flips),
                                      zeros=len(done)-len(flips),
                                      median_extra=median([u["length"]-count for u in done]),
                                      share_ends_here=mean([u["length"]==count for u in done]),
                                      median_turn_usdm=median([u["next_usd_mn"] for u in flips])))
    return table


def next_flows(designs, panel, null):
    table, runs = [], []
    for d in designs.values():
        if d.members or d.line.freq == "monthly":
            continue
        if d.w == 1:
            runs.extend(episodes(d))
        if d.w not in SCREENS[d.line.freq]:
            continue
        counts = (1, 4) if d.line.freq=="weekly" else HORIZONS
        paths = {h:flow_path(d,h) for h in counts}
        for s in screens(d,panel,designs):
            if s.family in ("divergence","streak","turn","absorber") or (s.family=="tail" and s.threshold==10):
                for h in counts:
                    table.append(follow(d,s,h,paths[h],null))
    return table, runs


def announced(d, end):
    """Net flow on subsequent dates, publicly observable by each FX endpoint.

    A simultaneous batch counts in full. Gaps or no intervening release leave it unknown.
    """
    x = d.f.flow.to_numpy(dtype=float)
    first = d.date.searchsorted(GRID, side="right")
    past = d.gate.searchsorted(end, side="right")
    cum = np.r_[0., np.cumsum(np.nan_to_num(x))]
    miss = np.r_[0, np.cumsum(~np.isfinite(x))]
    return np.where((past > first) & (miss[past] == miss[first]), cum[past]-cum[first], np.nan)


def resolves(designs, panel, null):
    """Flow changes side vs FX catching up, observed by the same future NY date."""
    from .study import exposures
    output = []
    for d in designs.values():
        if (d.members or d.line.freq not in SCREENS or d.w not in SCREENS[d.line.freq]
                or not d.line.fx_sign):
            continue
        tape = panel[d.line.home[0]]
        for s in screens(d,panel,designs):
            if s.family != "divergence" or s.name != "holds_or_opposes":
                continue
            side = 1 if s.direction == "buy" else -1
            for h in HORIZONS:
                path = tape.future(h)
                flow = announced(d, path.exit)
                usable = np.isfinite(flow) & np.isfinite(path.obs)
                fx = np.where(usable, (side*d.line.fx_sign*path.obs > 0).astype(float), np.nan)
                turn = np.where(usable, (side*flow < 0).astype(float), np.nan)
                _, raw, i, j = exposures(d,s,tape,h)
                a, b = d.gate[i], d.gate[j]
                keep = usable[a] & usable[b]
                a, b = a[keep], b[keep]
                when, f, v, cf, cv = cluster(a,fx[a],turn[a],fx[b],turn[b])
                _, rf, rv = cluster(d.gate[raw], fx[d.gate[raw]],turn[d.gate[raw]])
                score = (f-v) - (cf-cv)
                p, draws = null.paired(fx-turn, a, b, mean(score))
                early = when < BOUNDARY
                output.append(dict(line=d.key, window=d.w, frequency=d.line.freq, side=s.direction,
                                   market=tape.name, h=h, n=len(when), raw_n=int(np.isfinite(rf).sum()),
                                   raw_fx_follows=mean(rf), raw_flow_flips=mean(rv),
                                   fx_follows=mean(f), flow_flips=mean(v), both=mean(f*v),
                                   neither=mean((1-f)*(1-v)), fx_only=mean(f*(1-v)),
                                   flow_only=mean(v*(1-f)), normal_fx=mean(cf),normal_flips=mean(cv),
                                   difference_vs_normal=mean(score), pre_n=int(early.sum()),
                                   pre_gap=mean(score[early]), late_n=int((~early).sum()),
                                   late_gap=mean(score[~early]), p=p, valid_draws=draws))
    return output
