"""Matching, diagnostics and rotating the entire calendar with common offsets."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.stats import binomtest, rankdata

from sources import END
from tapes import EARLY, START, SPLIT
from windows import events

DRAWS = 2000
BLOCKS = {
    0: pd.bdate_range(EARLY, "1999-12-31"),
    1: pd.bdate_range(START, "2018-12-31"),
    2: pd.bdate_range(SPLIT, END),
}
GEN = np.random.default_rng(20261227)
OFFSETS = {k: GEN.choice(np.arange(1, len(ix)), DRAWS, replace=False)
           for k, ix in BLOCKS.items()}
ERAS = {1: "through_2018", 2: "since_2019"}


def median(x):
    return pd.Series(x).median() if len(x) and pd.notna(x).any() else np.nan


def match(f, rule="quiet", candidates=None):
    """Other-year nearest-five in *this* era. Donor returns never enter distance."""
    base = f.prior.gt(0) & f.z.notna()
    donors = base & f.z.abs().lt(2)
    if rule == "no_fall":
        donors = base & f.z.gt(-2)
    if rule == "no_rise":
        donors = base & f.z.lt(2)
    # C44's broad controls are only for the reconciliation of its quoted excess.
    if rule.startswith("broad_"):
        base = f.gross.notna()
        donors = base & ~events(f, rule.split("_")[1])
    keys = (["era", "quarter", "bucket"] if rule.startswith("broad_")
            else ["era", "month", "delivery"])
    data = f.assign(quarter=f.index.quarter)
    if candidates is not None:
        base &= f.index.isin(candidates)
    v = f["close" if rule == "remaining" else "prior"].to_numpy()
    dates = f.index
    years = dates.year.to_numpy()
    avail = (donors & f.gross.notna()).to_numpy()
    targets = base.to_numpy()
    y, net, cost = (f[k].to_numpy(float) for k in ("gross", "net", "cost"))
    out = np.full((len(f), 7), np.nan)
    picks = {}
    for positions in data.groupby(keys, sort=False).indices.values():
        options = positions[avail[positions]]
        if len(options) < 5:
            continue
        for i in positions[targets[positions]]:
            if rule.startswith("broad_"):
                js = options
            else:
                js = options[years[options] < years[i] if rule == "past" else years[options] != years[i]]
                if len(js) < 5:
                    continue
                dist = np.round(abs(v[js]-v[i]), 12)
                js = js[np.lexsort((js, dist))]
                if rule == "unique_years":
                    js = js[~pd.Index(years[js]).duplicated()]
                if len(js) < 5:
                    continue
                js = js[:5]
                picks[dates[i]] = dates[js]
            out[i] = [np.median(y[js]), np.median(net[js]), np.median(cost[js]),
                      np.median(v[js])-v[i], np.max(abs(v[js]-v[i])),
                      len(set(years[js])), len(js)]
    names = ["control", "control_net", "control_cost", "imbalance", "max_distance",
             "donor_years", "donors"]
    result = pd.DataFrame(out, index=dates, columns=names)
    result["difference"] = (f.gross-result.control).round(12)
    result["after"] = (f.net-result.control).round(12)
    result["like_for_like"] = (f.net-result.control_net).round(12)
    return result, picks


def attach(f, choice="quiet", candidates=None):
    matched, picks = match(f, choice, candidates)
    return f.drop(columns=matched.columns, errors="ignore").join(matched), picks


def matched_rows(label, choice, f, picks, anchors):
    """Return only derived changes, distances and identifiers."""
    out = []
    v = f["close" if choice == "remaining" else "prior"]
    for date in anchors:
        for order, other in enumerate(picks.get(date, []), 1):
            out.append(dict(id=label, match=choice, date=date, z=f.at[date, "z"],
                            contract=f.at[date, "contract"], order=order, donor=other,
                            donor_contract=f.at[other, "contract"], donor_z=f.at[other, "z"],
                            premium_gap=v[other]-v[date], donor_gross=f.at[other, "gross"],
                            donor_cost=f.at[other, "cost"], donor_net=f.at[other, "net"]))
    return out


def periods(f):
    yield "all", f
    for k, name in ERAS.items():
        if f.era.eq(k).any():
            yield name, f[f.era.eq(k)]


def results(f, group):
    """All effects are oriented as a narrowing, after the extra close."""
    hits = group[group.gross.notna()]
    ok = f[f.gross.notna()]
    base = ok.groupby("era").gross.median()
    residual = hits.net-hits.era.map(base)
    out = dict(anchors=len(group), n=len(hits), normal_n=len(ok),
               first=hits.index.min(), last=hits.index.max(),
               gross=median(hits.gross), mean=hits.gross.mean(), worst=hits.gross.min(),
               p25=hits.gross.quantile(.25), p75=hits.gross.quantile(.75),
               cost=median(hits.cost), mean_cost=hits.cost.mean(), net=median(hits.net),
               mean_net=hits.net.mean(), worst_net=hits.net.min(),
               wins=int(hits.net.gt(0).sum()), hit=hits.net.gt(0).mean(),
               normal=median(ok.gross), normal_cost=median(ok.cost),
               base_rate=ok.net.gt(0).mean(), edge=median(residual),
               matched_n=hits.control.count(), matched_gross=median(hits.loc[hits.control.notna(), "gross"]),
               control=median(hits.control), control_cost=median(hits.control_cost),
               difference=median(hits.difference), after=median(hits.after),
               like_for_like=median(hits.like_for_like),
               mean_difference=hits.difference.mean(),
               beat_donor=int(hits.after.gt(0).sum()), donor_years=median(hits.donor_years),
               abs_imbalance=median(hits.imbalance.abs()),
               max_imbalance=hits.imbalance.abs().max(),
               median_hold=median(hits.planned))
    return out


def bh(p):
    p = np.asarray(p, dtype=float)
    order = np.argsort(p, kind="stable")
    q = np.empty_like(p)
    q[order] = np.minimum.accumulate((p[order]*len(p)/np.arange(1, len(p)+1))[::-1])[::-1]
    return q.clip(0, 1)


def midrank(x):
    values = np.full(len(x), np.nan)
    good = np.isfinite(x)
    n = good.sum()
    if n:
        values[good] = (rankdata(x[good], method="average")-(n+1)/2)*np.sqrt(12)/n
    return values


@dataclass
class Panel:
    """Shapes by asset, weekday. Observed dates and null dates use the same weights."""
    fired: np.ndarray
    score: np.ndarray


def panel(members, block, field):
    ix = BLOCKS[block]
    scores, fired = [], []
    for f, anchors in members:
        a = f[field].reindex(ix).to_numpy(float)
        scores.append(midrank(a))
        fired.append(ix.isin(anchors))
    return Panel(np.array(fired), np.array(scores))


def rotate(block, offsets):
    """Move all market events together. Average available scores once per date."""
    n = block.fired.shape[1]
    columns = np.flatnonzero(block.fired.any(axis=0))
    sums = np.zeros(len(offsets))
    counts = np.zeros(len(offsets), dtype=int)
    if len(columns):
        for start in range(0, len(offsets), 250):
            batch = slice(start, start+250)
            idx = (columns[None, :]+offsets[batch, None]) % n
            total = np.zeros_like(idx, dtype=float)
            k = np.zeros_like(idx)
            for active, value in zip(block.fired, block.score):
                selected = value[idx]
                ok = active[columns] & np.isfinite(selected)
                total += np.where(ok, selected, 0.)
                k += ok
            sums[batch] = (total/np.maximum(k, 1)).sum(axis=1)
            counts[batch] = (k > 0).sum(axis=1)
    return sums, counts


def rotation(members, field):
    pieces = {}
    for k in BLOCKS:
        if not any(f.era.eq(k).any() for f, a in members):
            continue
        pieces[k] = rotate(panel(members, k, field), np.r_[0, OFFSETS[k]])
    pairs = {"all": tuple(np.sum(v, axis=0) for v in zip(*pieces.values()))}
    pairs.update({ERAS[k]: p for k, p in pieces.items() if k in ERAS})
    info, draws = {}, {}
    for name, (sums, counts) in pairs.items():
        statistic = sums/np.sqrt(np.maximum(counts, 1))
        empty = counts[1:] == 0
        exceed = (np.abs(statistic[1:]) >= abs(statistic[0])-1e-12) | empty
        p = (1+exceed.sum())/(DRAWS+1) if counts[0] else 1.
        info[name] = dict(stat=statistic[0] if counts[0] else np.nan, p=p,
                          rotated_n=counts[0], empty_draws=int(empty.sum()),
                          median_draw_n=np.median(counts[1:]))
        draws[name] = (statistic[1:], counts[1:])
    return info, draws


def grade(a, early, late):
    # The split cannot be passed by a decade ending in 1999.
    cut = a["q"] <= .10 and a["stat"] > 0
    split = all(s and s["n"] >= 10 and s["edge"] > 0 for s in (early, late))
    beat = a["matched_n"] >= max(10, a["n"]/2) and a["after"] > 0
    score = sum(map(bool, [cut, split, beat]))
    g = ("C" if a["n"] < 10 else "D" if a["gross"] < 0 else
         "A" if score == 3 else "B" if score == 2 else "C")
    return dict(grade=g, passed_cut=bool(cut), split=bool(split), beat_match=bool(beat))


def say(x):
    return "unavailable" if pd.isna(x) else f"{x:+.4g}"


def explain(a, early, late):
    """No inference for a thin cell. Keep numerical counterevidence visible."""
    if a["grade"] not in ("C", "D"):
        return {}
    if not a["n"]:
        return dict(appeal="The matched calendar structure is testable in principle.",
                    break_point=f"No complete outcome on {a['anchors']} triggers.",
                    survives="There is no measured payoff here.")
    appeal = (f"The typical narrowing was {say(a['gross'])} {a['unit']}." if a["gross"] > 0
              else f"{a['wins']} of {a['n']} still cleared costs.")
    bad = []
    if a["n"] < 10:
        bad.append(f"Only {a['n']} complete dates")
    if a["grade"] == "D":
        bad.append(f"median widening {say(-a['gross'])} {a['unit']}")
    if not a["passed_cut"]:
        bad.append(f"q {a['q']:.3f} with rank score {say(a['stat'])}")
    if not a["split"]:
        bad.append("net above ordinary through 2018 and since 2019 " +
                   " / ".join(f"{say(s['edge'])} on {s['n']}" if s else "outside sample"
                              for s in (early, late)))
    if not a["beat_match"]:
        bad.append(f"after cost against peers {say(a['after'])} on {a['matched_n']} dates")
    if a["after"] > 0:
        keep = f"After cost it beat matched days by {say(a['after'])} on {a['matched_n']} pairs."
    elif a["mean_net"] > 0:
        keep = f"Mean after costs was {say(a['mean_net'])}, sensitive to the largest moves."
    elif a["net"] > 0:
        keep = f"The raw median still cleared costs by {say(a['net'])}."
    elif any(s and s["edge"] > 0 for s in (early, late)):
        keep = "One period still beat the ordinary median after costs."
    else:
        keep = f"No positive median edge remains. {a['wins']} of {a['n']} beat cost."
    return dict(appeal=appeal, break_point=". ".join(bad)+".", survives=keep)


def rare(label, period, f, active, p, units, reason="primary"):
    chosen = active[active.gross.notna()]
    if not 3 <= len(chosen) <= 9:
        return []
    base = f.loc[f.gross.notna(), "net"].gt(0).mean()
    hits = int(chosen.net.gt(0).sum())
    exact = binomtest(hits, len(chosen), base).pvalue
    if not np.isfinite(p):
        # Conditional on a stress cut. This does not re-select the best years
        # on each shift, so no inference or promotion uses this diagnostic.
        p = rotation([(f, chosen.index)], "gross")[0]["all"]["p"]
    return [dict(id=label, period=period, sample=reason, unit=units, n=len(chosen),
                 date=day, z=r.z, contract=r.contract, entry=r.entry, exit=r.exit,
                 gross=r.gross, cost=r.cost, net=r.net, donors=r.donors,
                 difference=r.difference, after=r.after, hits=hits, base_rate=base,
                 exact_p=exact, circular_p=p, interpretation="thin, descriptive only")
            for day, r in chosen.iterrows()]
