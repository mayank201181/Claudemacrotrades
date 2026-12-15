"""Daily and completed-week co-moves from January 2000 through 14 December 2026.

Use the intersection of all four calendars. Weekly labels are the actual
last common trading dates of completed Friday-ending weeks. A repeat marks
a qualifying week followed by the same signs on its next common session.
"""
import os
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
import requests

from prices import daily, CUT
from treasury import treasury

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "public"
GOLD_HISTORY = ("https://raw.githubusercontent.com/pst-group/pysystemtrade/"
                "bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/GOLD.csv")
NAMES = ["dxy_pct", "us10_bp", "spx_pct", "gold_pct"]


def prices():
    """Link the early GC price series at the first Yahoo observation."""
    PUBLIC.mkdir(parents=True, exist_ok=True)
    path = PUBLIC / "pst_GOLD.csv"
    if not path.exists():
        r = requests.get(GOLD_HISTORY, timeout=45, allow_redirects=False)
        if r.status_code != 200:
            raise ValueError(f"Gold archive unavailable ({r.status_code})")
        path.write_bytes(r.content)
    join = pd.Timestamp("2000-08-30")
    g = pd.read_csv(path, index_col="DATETIME", parse_dates=True)
    early = g.loc["1999-12-01":"2000-08-30", "PRICE"].round(1)
    if early.isna().any() or not (early.index.hour == 23).all():
        raise ValueError("Check early gold observations")
    early.index = early.index.normalize()
    recent = daily("GC=F").round(1).loc[join:]
    if early.index[-1] != join or recent.index[0] != join:
        raise ValueError("Gold bridge unavailable")
    # This leaves the Aug 30 move entirely within the early series and
    # the Aug 31 move entirely within the later series. No raw level jump.
    gold = pd.concat([early.iloc[:-1] * (recent.loc[join] / early.loc[join]), recent],
                     verify_integrity=True).round(8)
    d = pd.concat([daily("DX-Y.NYB").round(3), treasury()["10 Yr"].round(2),
                   daily("^GSPC").round(2), gold], axis=1).dropna().loc["1999-12":CUT]
    d.columns = ["dxy", "us10", "spx", "gold"]
    if (not d.index.is_unique or not d.index.is_monotonic_increasing or
            (d.index.dayofweek > 4).any() or d.index.max() != CUT or not (d > 0).all().all()):
        raise ValueError("Check common dates and price signs")
    return d


def moves(a, b):
    result = 100 * (b / a - 1)
    result["us10"] = (100 * (b.us10 - a.us10)).round()
    result.columns = NAMES
    return result


def panel(px, days_per_week):
    change = moves(px.shift(), px)
    hit = (change.dxy_pct > 0) & (change.us10_bp <= -1) & (change.gold_pct < 0)
    out = change.assign(prior_date=px.index.to_series().shift(), hit=hit).loc["2000":].copy()
    out["run_day_or_week"] = out.hit.groupby((~out.hit).cumsum()).cumsum()
    for h in [1, 4]:
        end = h * days_per_week
        out[f"end_{h}w"] = px.index.to_series().shift(-end)
        out = out.join(moves(px, px.shift(-end)).add_suffix(f"_{h}w"))
    return out


def sample():
    common = prices()
    weeks = common.index.to_period("W-FRI")
    complete = common.loc[weeks.end_time.normalize() <= CUT]
    weekly = complete.groupby(complete.index.to_period("W-FRI")).tail(1)
    if not (np.diff(weekly.index.to_period("W-FRI").asi8) == 1).all():
        raise ValueError("Empty week")
    d, w = panel(common, 5), panel(weekly, 1)
    d["first_session"] = ~d.index.to_period("W-FRI").duplicated()
    d["after_hit_week"] = d.prior_date.isin(w.index[w.hit])
    if not d.loc[d.after_hit_week, "first_session"].all():
        raise ValueError("Repeat date mismatch")
    return d, w


def describe(label, events):
    print(label, len(events))
    for h in [1, 4]:
        fwd = events[[f"{k}_{h}w" for k in NAMES]].dropna()
        print(f"{h}w n={len(fwd)}  median {fwd.median().round(4).tolist()}  "
              f"higher {fwd.gt(0).sum().tolist()}")


def chart(d, w, repeats):
    navy, teal, red, grey, light = "#142F49", "#007F79", "#C24B3C", "#627587", "#E4EAEF"
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": navy,
                         "xtick.color": grey, "ytick.color": grey,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "axes.spines.bottom": False,
                         "xtick.major.size": 0, "ytick.major.size": 0})
    fig = plt.figure(figsize=(11, 6.1), dpi=170)
    left = fig.add_axes([.073, .245, .397, .47])
    right = fig.add_axes([.625, .205, .326, .51])
    gold = repeats.gold_pct_1w.dropna()
    fig.text(.03, .93, f"Gold rose in {gold.gt(0).sum()} of {len(gold)} cases like 14 December",
             fontsize=18, weight="bold")
    fig.text(.03, .87, "DXY rose, US 10y yields fell and gold fell over a full week and again on the next trading day.",
             fontsize=11.3, color=grey)
    fig.text(.03, .793, "Share of periods with all three moves", fontsize=12.2, weight="bold")
    fig.text(.535, .793, "Gold over the next five sessions", fontsize=12.2, weight="bold")
    fig.text(.535, .746, f"From the repeat date    ·    Median {gold.median():+.2f}%",
             fontsize=9.8, color=grey)
    yd, yw = [p.hit.groupby(p.index.year).mean() * 100 for p in (d, w)]
    left.bar(yd.index, yd, color=teal, alpha=.76, width=.75, label=f"Days  {d.hit.sum():,}/{len(d):,}")
    left.scatter(yw.index, yw, s=25, color=navy, edgecolor="white", linewidth=.6, zorder=3,
                 label=f"Weeks  {w.hit.sum():,}/{len(w):,}")
    left.grid(axis="y", color=light)
    left.set_axisbelow(True)
    left.set_xlim(1999.1, 2026.9)
    left.set_ylim(0, 25)
    left.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    left.set_xticks([2000, 2005, 2010, 2015, 2020, 2026])
    left.tick_params(axis="x", pad=8, labelsize=9)
    left.tick_params(axis="y", labelsize=9)
    handles, labels = left.get_legend_handles_labels()
    left.legend(handles[::-1], labels[::-1], loc="lower left", bbox_to_anchor=(-.118, 1.028),
                ncol=2, frameon=False, fontsize=9.6, handlelength=1.4, columnspacing=1.6,
                borderaxespad=0, borderpad=0)
    first = d.loc[d.first_session, "hit"]
    nxt = d.loc[d.after_hit_week, "hit"]
    fig.text(.03, .13, f"The moves repeated after {nxt.mean():.1%} of qualifying weeks",
             fontsize=9.4, weight="bold")
    fig.text(.03, .098, f"({nxt.sum()}/{len(nxt)}) versus {first.mean():.1%} on all first sessions of the week "
             f"({first.sum()}/{len(first):,}).", fontsize=9.4, color=grey)
    right.axvline(0, color=grey, linewidth=.9)
    right.axvline(gold.median(), color=navy, linestyle=(0, (3, 3)), linewidth=1)
    right.set_xlim(-3.0, 5.0)
    right.set_xticks([-2, 0, 2, 4])
    right.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    right.grid(axis="x", color=light)
    right.set_axisbelow(True)
    ypos = np.arange(len(gold))
    right.set_ylim(len(gold)-.4, -.6)
    right.set_yticks(ypos, gold.index.strftime("%d %b %Y"), fontsize=8.6, color=navy)
    right.tick_params(axis="x", pad=5, labelsize=9)
    right.barh(ypos, gold, height=.57, color=np.where(gold >= 0, teal, red))
    fig.text(.03, .033, "Jan 2000–14 Dec 2026   ·   2026 to date   ·   US Treasury, ICE DXY and COMEX GC via Yahoo, early gold via pysystemtrade   ·   Rolls included",
             fontsize=8.4, color=grey)
    (ROOT / "charts").mkdir(exist_ok=True)
    fig.savefig(ROOT / "charts/t5_crossasset.png", facecolor="white")
    plt.close(fig)


def main():
    d, w = sample()
    for name, p in [("sessions", d), ("weeks", w)]:
        hits = p[p.hit]
        starts = hits.run_day_or_week.eq(1).sum()
        print(name, len(hits), "of", len(p), "runs", starts, "max streak", hits.run_day_or_week.max())
        print(p.tail(1)[NAMES + ["hit"]])
        describe(name + " after pattern", hits)
        describe(name + " unconditional", p)
    repeats = d[d.hit & d.after_hit_week]
    for label, cond in [("all first sessions", d.first_session), ("following a hit", d.after_hit_week)]:
        print(label, d.loc[cond, "hit"].sum(), "of", cond.sum())
    describe("repeats", repeats)
    print(repeats.tail(3)[["gold_pct", "gold_pct_1w", "gold_pct_4w"]])
    table = pd.concat([d[d.hit], w[w.hit]], keys=["day", "week"], names=["frequency", "date"])
    table = table.drop(columns="hit").reset_index()
    (ROOT / "tables").mkdir(exist_ok=True)
    table.to_csv(ROOT / "tables/t5_crossasset.csv", index=False, float_format="%.6f")
    chart(d, w, repeats)


if __name__ == "__main__":
    main()
