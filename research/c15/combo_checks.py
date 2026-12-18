"""Paired diagnostics for the combined score. No scoring, search or live inputs.

Every row in the post-2015 common comparison has the same instrument, entry,
clock, risk and realized path under all six methods. Direction can differ.
The score is unsigned. The sign of its signed counterpart orients the path.

Pre and post use the public date. Breadth counts unique baskets before
horizon censoring. Channel counts overlap. Agreement and matched tables
only include multi-tab baskets in the post period. Their n excludes blanks
and abstentions. Up and down use the path quote, other returns are signed
and scaled. Opposed and delta_hit_pp compare each method to Equal where
both have a direction. The separate same_dates table compares agreement
with disagreement on shared entry dates, allowing different markets.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import external
from .combined import FIT_END, HORIZONS, METHODS, SPLIT, TABS

ANCHOR = "source_event"
RAW = [f"r{h}" for h in HORIZONS]
EXCURSIONS = [f"{field}{h}" for h in HORIZONS for field in ("mfe", "mae")]
PATH = ["asset", "map", "entry_date", "known_date", "bar_utc", "orientation",
        "unit", "n_tabs", "n75", "signal", "sd60", *RAW]


def signs(votes):
    up, down = (votes > 0).sum(axis=1), (votes < 0).sum(axis=1)
    return np.select([(up + down) == 0, (up + down) == 1, (up * down) > 0],
                     ["unsigned", "one_signed", "disagree"], default="agree")


def excursions(frame):
    """Undo the method-specific excursion signs for a path-by-path comparison."""
    high = frame[[f"mfe{h}" for h in HORIZONS]].to_numpy()
    low = frame[[f"mae{h}" for h in HORIZONS]].to_numpy()
    raw = frame[RAW].to_numpy()
    reverse = frame.direction.lt(0).to_numpy()[:, None]
    path = np.stack([np.where(reverse, -low, high), np.where(reverse, -high, low)])
    if (np.isinf(raw).any() or np.isinf(path).any() or (np.isnan(path) != np.isnan(raw)).any() or
            (path[0] < np.maximum(raw, 0)).any() or (path[1] > np.minimum(raw, 0)).any()):
        raise ValueError("Invalid path or missing excursion")
    return path


def panels(events, votes, locks):
    """Reconcile unique anchors, membership, timing and payoff before comparing."""
    if set(events.metric) != set(METHODS) or events.duplicated(["metric", ANCHOR]).any():
        raise ValueError("Missing or repeated method")
    all_rows = {name: df.set_index(ANCHOR).sort_index() for name, df in events.groupby("metric")}
    anchors = all_rows["equal"]
    if (anchors.duplicated(["asset", "entry_date"]).any() or not locks.index.is_unique or
            not anchors.index.equals(votes.index.sort_values()) or
            not anchors.index.equals(locks.index[locks.status.eq("keep")].sort_values()) or
            not anchors.known_date.le(anchors.entry_date).all() or anchors.r2.isna().any() or
            not anchors.sd60.gt(0).all() or not np.isfinite(anchors.sd60).all() or
            not anchors.orientation.isin([-1, 1]).all()):
        raise ValueError("Inconsistent combined anchors")
    multi = anchors.n_tabs.ge(2)
    post = anchors.known_date.ge(SPLIT)
    path = excursions(anchors)
    for name, frame in all_rows.items():
        eligible = multi | (name == "equal")
        if name == "fitted":
            eligible &= post
        if (not frame[PATH].equals(anchors.loc[eligible, PATH]) or
                not np.array_equal(excursions(frame), path[:, eligible], equal_nan=True)):
            raise ValueError(f"{name} has different anchors or outcomes")
        limit = len(TABS) if name == "count" else 100
        if (not frame.score.between(0, limit).all() or
                not frame.direction.eq(np.sign(frame.signed_score)).all() or
                (frame.signed_score.abs() > frame.score + 1e-9).any()):
            raise ValueError(f"{name} has invalid signed scores")

    votes = votes.loc[anchors.index]
    if ("cftc_basis" not in votes or
            not votes.cftc_basis.fillna("").eq(np.where(votes.cftc_event.gt(0), "net", "")).all()):
        raise ValueError("Expected CFTC net positioning votes")
    event = votes[[k + "_event" for k in TABS]].to_numpy()
    active = event > 0
    v = votes[[k + "_vote" for k in TABS]].to_numpy()
    s = votes[[k + "_score" for k in TABS]].to_numpy()
    high = s >= 75
    if (not (event == votes.index.to_numpy()[:, None]).any(axis=1).all() or
            not (event[~active] == 0).all() or len(np.unique(event[active])) != active.sum() or
            not np.array_equal(active, np.isfinite(v)) or not np.array_equal(active, np.isfinite(s)) or
            not np.isin(v[active], [-1, 0, 1]).all() or (s < 0).any() or (s > 100).any() or
            not anchors.n_tabs.eq(active.sum(axis=1)).all() or not anchors.n75.eq(high.sum(axis=1)).all() or
            not votes.n_signed.eq(np.nansum(abs(v), axis=1)).all() or
            not votes.conflicts.between(0, anchors.n_tabs - votes.n_signed).all() or
            not votes.signal.eq(anchors.signal).all() or not votes.n75.eq(anchors.n75).all() or
            not anchors.signal.eq(np.where(multi, signs(v), "single")).all()):
        raise ValueError("Invalid vote coverage")
    if (not np.allclose(anchors.score, np.nanmean(s, axis=1), rtol=1e-10) or
            not np.allclose(anchors.signed_score, np.nanmean(v * s, axis=1) * anchors.orientation, rtol=1e-10)):
        raise ValueError("Equal scores do not match anchor quote votes")
    high_votes = np.where(high, v, 0)
    count = all_rows["count"]
    if (not count.score.eq(count.n75).all() or
            not count.signed_score.eq(high_votes[multi].sum(axis=1) * count.orientation).all()):
        raise ValueError("Count conflates attention and signed support")
    fit = locks.loc[anchors.index, "fit"]
    if fit.dtype != bool or (fit & (~multi | (anchors.entry_date >= FIT_END))).any():
        raise ValueError("Training enters the embargo or test period")
    anchors = anchors.join(votes.drop(columns=["signal", "n75"])).assign(
        fit=fit, sample=np.where(post, "post", "pre"), n_signed75=abs(high_votes).sum(axis=1).astype(int),
        signal75=np.where(anchors.n75.eq(0), "none", signs(high_votes)),
        count75=np.select([anchors.n75 == i for i in (0, 1, 2)], ["0", "1", "2"], "3+"))
    return anchors, all_rows


def coverage(anchors, weights):
    """One entry per underlying and date. Tab rows overlap, counts of baskets do not."""
    breadth, channels = [], []
    for period, df in [("full", anchors), *anchors.groupby("sample")]:
        for stream, subset in (("single", df[df.n_tabs == 1]), ("multi", df[df.n_tabs >= 2])):
            for field in ("all", "n_tabs", "n_signed", "count75", "n_signed75", "signal", "signal75"):
                groups = [("all", subset)] if field == "all" else subset.groupby(field)
                for level, g in groups:
                    breadth.append(dict(sample=period, stream=stream, field=field, level=level, n=len(g),
                                        dates=g.entry_date.nunique(), assets=g.asset.nunique(),
                                        fit_n=(g.fit & g.r5.notna()).sum(), with_tied_conflict=g.conflicts.gt(0).sum(),
                                        any75=g.n75.gt(0).sum(), at_least_two_signed=g.n_signed.ge(2).sum(),
                                        at_least_two_signed75=g.n_signed75.ge(2).sum(),
                                        agree75=g.signal75.eq("agree").sum(),
                                        disagree75=g.signal75.eq("disagree").sum()))
        for tab in TABS:
            seen = df[df[tab + "_event"].gt(0)]
            g = seen[seen.n_tabs.ge(2)]
            # Convert canonical votes into the common anchor quote exactly once.
            side = g[tab + "_vote"] * g.orientation
            signed = side.ne(0)
            high = g[tab + "_score"].ge(75)
            eligible = signed & g.r5.notna() & g.fit
            # The original fit credits flats with half a hit. Reported win rates
            # elsewhere count flats in the denominator only, as in C13.
            hit = (1 + np.sign((side * g.r5)[eligible])) / 2
            average = hit.groupby(g.entry_date).mean()
            if period == "pre":
                fitted = (average.sum() + 50) / (len(average) - average.sum() + 50)
                expected = weights.loc[tab, ["n", "dates", "hit_days", "weight"]].to_numpy()
                if not np.allclose([len(hit), len(average), average.sum(), fitted], expected, rtol=1e-9):
                    raise ValueError(f"First-half weight mismatch for {tab}")
            channels.append(dict(sample=period, tab=tab, single=len(seen)-len(g), multi=len(g),
                                 dates=g.entry_date.nunique(), assets=g.asset.nunique(),
                                 signed=signed.sum(), high=high.sum(), high_signed=(high & signed).sum(),
                                 fit_n=len(hit), fit_dates=len(average)))
    return pd.DataFrame(breadth), pd.DataFrame(channels)


def summarize(frame, h):
    """Statistics pool C13 σ outcomes only. Dates with many alerts have one date vote."""
    valid = frame[f"r{h}"].notna()
    g = frame[valid & frame.direction.ne(0)].sort_values("entry_date")
    scale = g.sd60 * np.sqrt(h)
    ret = g[f"r{h}"] / scale
    x = ret * g.direction
    per_date = x.groupby(g.entry_date).median()
    early = g.entry_date < g.entry_date.iloc[len(g) // 2] if len(g) else g.direction.ne(0)
    equal = g.equal_side.ne(0)
    opposed = (g.direction != g.equal_side) & equal
    hits = x > 0
    return dict(h=h, baskets=len(frame), mature=valid.sum(), abstain=(valid & frame.direction.eq(0)).sum(),
                n=len(g), dates=len(per_date), assets=g.asset.nunique(), up=(ret > 0).sum(), down=(ret < 0).sum(),
                hit=hits.sum(), miss=(x < 0).sum(), flat=(x == 0).sum(), hit_pct=100 * hits.mean(),
                mean=x.mean(), median=x.median(),
                mfe=(g[f"mfe{h}"] / scale).median(), mae=(g[f"mae{h}"] / scale).median(),
                date_median=per_date.median(), first_n=early.sum(), first_median=x[early].median(),
                second_median=x[~early].median(), equal_nonzero=equal.sum(), opposed=opposed.sum(),
                delta_hit_pp=100 * (hits[equal].mean() - (ret[equal] * g.equal_side[equal] > 0).mean()),
                agree=g.signal.eq("agree").sum(), disagree=g.signal.eq("disagree").sum(),
                one_signed=g.signal.eq("one_signed").sum())


def same_dates(frame, h):
    """Match the day, never claim the two groups cover identical instruments."""
    f = frame[frame.direction.ne(0) & frame[f"r{h}"].notna() &
              frame.signal.isin(["agree", "disagree"])].copy()
    f["x"] = f[f"r{h}"] * f.direction / (np.sqrt(h) * f.sd60)
    by_day = f.groupby(["entry_date", "signal"]).x.median().unstack().reindex(
        columns=["agree", "disagree"]).dropna()
    matched = f[f.entry_date.isin(by_day.index)]
    result = dict(h=h, dates=len(by_day))
    for name in ("agree", "disagree"):
        group = matched[matched.signal == name]
        result[name + "_n"] = len(group)
        result[name + "_date_median"] = by_day[name].median()
        result[name + "_date_hit_pct"] = 100 * (group.x > 0).groupby(group.entry_date).mean().mean()
    result["median_daily_difference"] = (by_day.agree - by_day.disagree).median()
    result["delta_hit_pp"] = result["agree_date_hit_pct"] - result["disagree_date_hit_pct"]
    return result


def diagnostics(anchors, methods):
    """Post = same set of alerts known since January 2016. Use count ≥1 on the count scale."""
    post = anchors.index[(anchors.n_tabs >= 2) & (anchors["sample"] == "post")]
    floors = {"common": 0, "common60": 60, "common75": 75}
    common = pd.DataFrame(True, index=post, columns=list(floors))
    for name, rows in methods.items():
        g = rows.loc[post]
        for sel, floor in floors.items():
            minimum = 1 if name == "count" else floor
            common[sel] &= g.direction.ne(0) & g.score.ge(minimum)

    methods_out, groups, paired = [], [], []
    for name in METHODS:
        df = methods[name].loc[post].assign(equal_side=anchors.direction, signal75=anchors.signal75,
                                          count75=anchors.count75)
        masks = {"own": df.score.notna(), **dict(common.items())}
        thresholds = (1,) if name == "count" else (60, 75)
        for floor in thresholds:
            masks[f"score{floor}"] = df.score.ge(floor)
            masks[f"net{floor}"] = df.signed_score.abs().ge(floor)
        for sel, selection in masks.items():
            for h in HORIZONS:
                methods_out.append(dict(method=name, selection=sel, **summarize(df[selection], h)))
        for field in ("n_tabs", "signal", "signal75", "count75"):
            for label, g in df.groupby(field):
                for h in HORIZONS:
                    groups.append(dict(method=name, field=field, level=label, **summarize(g, h)))
        for h in HORIZONS:
            paired.append(dict(method=name, **same_dates(df, h)))
    return {"matched": pd.DataFrame(methods_out), "agreement": pd.DataFrame(groups),
            "same_dates": pd.DataFrame(paired)}


def build(combo, out):
    out = external(out)
    out.mkdir(exist_ok=True, parents=True)
    fields = [ANCHOR, *PATH, *EXCURSIONS, "metric", "score", "signed_score", "direction"]
    events = pd.read_csv(combo / "events.csv.gz", usecols=fields)
    votes = pd.read_csv(combo / "votes.csv.gz", index_col=ANCHOR)
    locks = pd.read_csv(combo / "locks.csv.gz", index_col="event")
    weights = pd.read_csv(combo / "weights.csv", index_col="tab")
    anchors, methods = panels(events, votes, locks)
    breadth, channels = coverage(anchors, weights)
    output = diagnostics(anchors, methods)
    for name, frame in dict(breadth=breadth, channels=channels, **output).items():
        frame.to_csv(out / (name + ".csv"), index=False, float_format="%.10g", lineterminator="\n")
    return output["matched"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combo", type=Path)
    parser.add_argument("out", type=Path)
    table = build(**vars(parser.parse_args()))
    print(table.loc[table.selection.eq("common") & table.h.eq(5),
                    ["method", "n", "dates", "hit_pct", "median", "date_median", "opposed"]].to_string(index=False))
