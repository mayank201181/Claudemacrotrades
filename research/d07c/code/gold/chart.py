"""Offline plots from published event-level files. Run from research/d07c."""
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "gold"
CHARTS = ROOT / "charts"
INK = "#152F45"
TEXT = "#345267"
SOFT = "#516B7A"
TEAL = "#007566"
SEA = "#DFF3EC"
GOLD = "#A75C00"
AMBER = "#D8891E"
RUST = "#AD4325"
MUTED = "#92A8B9"
LINE = "#DCE4E7"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False, "axes.spines.bottom": False,
    "text.color": INK, "axes.labelcolor": TEXT, "xtick.color": SOFT, "ytick.color": SOFT,
    "xtick.major.size": 0, "ytick.major.size": 0, "xtick.major.pad": 7, "ytick.major.pad": 7,
    "figure.facecolor": "white", "axes.facecolor": "none", "axes.axisbelow": True,
})


def txt(fig, x, y, s, size=11, color=TEXT, bold=False, align="left"):
    return fig.text(x, y, s, fontsize=size, color=color, va="center", ha=align,
                    weight="bold" if bold else "normal")


def rule(fig, y):
    fig.add_artist(Line2D([.043, .965], [y, y], color=LINE, lw=1, transform=fig.transFigure))


def pct(axis):
    axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
    axis.grid(axis="y", color=LINE, lw=.8)


def finish(fig, name):
    CHARTS.mkdir(exist_ok=True)
    fig.savefig(CHARTS / name, dpi=144, facecolor="white", metadata={"Software": "D07c"})
    plt.close(fig)


def conditional():
    paths = pd.read_csv(OUT / "paths.csv")
    held = paths[paths.period.eq("holdout")]
    peers = pd.read_csv(OUT / "transfer_summary.csv").query("era == '2017_25'").set_index("asset")
    exact = pd.read_csv(OUT / "filter.csv").query("first == 2017").iloc[0]
    fig = plt.figure(figsize=(13.6, 8.9))
    txt(fig, .043, .957, "GOLD    /    DECEMBER ENTRY TO JANUARY END", 11, TEAL, True)
    txt(fig, .965, .957, "21 DEC 2026", 10, SOFT, True, "right")
    txt(fig, .043, .902, "All five recent signals beat the seasonal average", 23, INK, True)
    txt(fig, .043, .855,
        f"Net GC from the last pre-22 Dec close to January end. In 2017–25 the signals averaged +{exact.up:.2f}% versus +{exact.calendar:.2f}% for all nine entries.",
        12)
    ax = fig.add_axes([.083, .565, .877, .235])
    ax.axvspan(2016.5, 2025.5, facecolor=SEA, alpha=.75, zorder=-2)
    ax.bar(paths.year, paths.net, width=.69, color=np.where(paths.up, TEAL, MUTED))
    ax.axhline(0, color=INK, lw=.8, zorder=.5)
    ax.scatter([2012], [paths.loc[paths.year == 2012, "net"].iat[0]], s=12, c=TEAL, zorder=3)
    ax.set(xlim=(1999.45, 2025.55), ylim=(-5.5, 18), yticks=[-5, 0, 5, 10, 15],
           xticks=list(range(2000, 2026, 2)) + [2025])
    ax.tick_params(labelsize=9.8)
    pct(ax)
    ax.text(2017, 16.5, "D07b held years", color=TEAL, size=11, weight="bold")
    ax.text(2017, 12.4, "5/5 signals positive", color=TEAL, size=10)
    for x, col, label in [(.043, TEAL, "US 10y real yield rose over 63 marks"),
                          (.375, MUTED, "Flat or lower")]:
        txt(fig, x, .49, "■", 13, col)
        txt(fig, x + .018, .49, label, 10.3)
    txt(fig, .965, .49, "Returns include the nearby roll allowance.", 10, SOFT, False, "right")
    rule(fig, .458)
    txt(fig, .043, .416, "How rare was +6.19%?", 15, INK, True)
    txt(fig, .043, .379, "Every subset of five among the nine Decembers", 10.5)
    txt(fig, .533, .416, "Where did the filter add most?", 15, INK, True)
    txt(fig, .533, .379, "Signals less all entries, 2017–25 · percentage points", 10.5)
    ax = fig.add_axes([.064, .153, .397, .184])
    lottery = np.array([np.mean(c) for c in combinations(held.net, int(held.up.sum()))])
    is_tail = lottery >= exact.up - 1.e-10
    assert len(lottery) == exact.total_count and is_tail.sum() == exact.at_least
    bins = np.round(lottery * 4) / 4
    heights = pd.Series(bins).groupby(bins).cumcount().to_numpy() + 1
    ax.scatter(bins, heights, s=28, c=np.where(is_tail, GOLD, "#7E9BAC"), edgecolor="none")
    ax.set(xlim=(1.35, 7.1), ylim=(0, heights.max()+2), yticks=[], xticks=[2, 3, 4, 5, 6, 7])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
    ax.axvline(exact.up, ls="--", lw=1, color=GOLD)
    ax.text(.49, .95, "5 of 126 reached it", transform=ax.transAxes,
            va="top", fontsize=10.8, color=GOLD, weight="bold")
    ax.axhline(.2, color=LINE)
    txt(fig, .043, .092, "Net means grouped by 0.25 pp. Tails use exact returns.", 9.7, SOFT)
    ax = fig.add_axes([.648, .129, .294, .219])
    values = np.array([peers.loc["PHLX", "lift"], peers.loc["SI", "lift"], exact.lift,
                       peers.loc["Gold_EUR", "lift"], peers.loc["Gold_JPY", "lift"], peers.loc["Gold_AUD", "lift"]])
    names = ["Miners", "Silver", "Gold USD", "Gold EUR", "Gold JPY", "Gold AUD"]
    for i, change in enumerate(values):
        col = GOLD if i == 2 else TEAL if change > 0 else RUST
        ax.barh(i, change, height=.5, color=col)
        ax.text(max(change, 0.) + .09, i, f"{change:+.2f}", color=col, va="center", weight="bold", size=10.7)
    ax.axvline(0, color=TEXT, lw=.9)
    ax.set(xlim=(-.47, 6.4), ylim=(5.5, -.5), xticks=[], yticks=np.arange(len(names)), yticklabels=names)
    ax.tick_params(labelsize=10.6)
    txt(fig, .533, .092, "The same five signals drive every market.", 9.7, SOFT)
    rule(fig, .067)
    txt(fig, .043, .035,
        "D07c  ·  D07 GC, Treasury and NY FX panels, Yahoo SI and PHLX Gold/Silver. Prices through 18 Dec 2026. Holding periods overlap across markets.",
        9.15, SOFT)
    finish(fig, "gold.png")


def path_and_price():
    paths = pd.read_csv(OUT / "paths.csv").query("up").set_index("year")
    marks = pd.read_csv(OUT / "path_marks.csv.gz")
    options = pd.read_csv(OUT / "options.csv").query("up and asset == 'Gold'")
    today = pd.read_csv(OUT / "current.csv").iloc[0]
    fig = plt.figure(figsize=(13.6, 6.7))
    txt(fig, .043, .945, "GOLD    /    PATH RISK AND OPTION COST", 11, TEAL, True)
    txt(fig, .965, .945, "21 DEC 2026", 10, SOFT, True, "right")
    txt(fig, .043, .868, "The modeled bull spread exceeds the price limit", 23, INK, True)
    txt(fig, .043, .804,
        f"At {today.vol_pct:.2f} flat vol the 100/104 call spread costs {today.debit_pct:.2f}% of notional all-in. The most it can earn is {today.max_gain_pct:.2f}% or {today.max_r:.2f}R.",
        12)
    rule(fig, .754)
    txt(fig, .043, .696, "Gold can surrender a large gain", 14, INK, True)
    txt(fig, .043, .648, "Gross return from entry at each close · 15 signals", 10.5)
    txt(fig, .54, .696, "Only two prior signals met the limit", 14, INK, True)
    txt(fig, .54, .648, "Model debit as % of entry · below the line qualifies", 10.5)
    ax = fig.add_axes([.088, .249, .38, .34])
    for y, grp in marks[marks.year.isin(paths.index)].groupby("year"):
        featured = y in (2025, 2010)
        col = {2025: TEAL, 2010: RUST}.get(y, "#9AAEBB")
        ax.plot(grp.session, grp.gross_pct, color=col, lw=2 if featured else 1,
                alpha=1 if featured else .75, zorder=3 if featured else 1)
    ax.axhline(0, color=INK, lw=.8)
    ax.set(xlim=(0, 27.7), xticks=[0, 5, 10, 15, 20, 25], ylim=(-6, 23), yticks=[-5, 0, 5, 10, 15, 20])
    pct(ax)
    ax.text(1, 18, "2025 entry", fontsize=10.5, color=TEAL, weight="bold")
    ax.text(1, 15.4, "−10.78% on 30 Jan 2026", fontsize=10.5, color=TEAL)
    ax.text(1.8, -4.7, "2010 entry", fontsize=10.5, color=RUST, weight="bold")
    ax.set_xlabel("GC sessions after entry", fontsize=10.3, labelpad=9)
    ax = fig.add_axes([.60, .249, .35, .34])
    ax.axhspan(1.1, today.limit_pct, color=SEA)
    ax.axhline(today.limit_pct, linestyle="--", color=TEAL, lw=1)
    ax.scatter(options.year, options.debit_pct, s=49,
               c=np.where(options.within_limit, TEAL, "#7691A3"), zorder=3)
    ax.scatter([2026], [today.debit_pct], s=82, marker="D", c=GOLD, zorder=4)
    ax.set(xlim=(2000, 2027), xticks=[2001, 2006, 2011, 2016, 2021, 2026],
           ylim=(1.1, 1.8), yticks=[1.2, 1.4, 1.6, 1.8])
    pct(ax)
    ax.set_xlabel("December of entry", fontsize=10.3, labelpad=9)
    ax.text(2001, 1.25, "1.33% cap", color=TEAL, fontsize=10.7, weight="bold")
    ax.text(2026, 1.715, "2026 estimate", color=GOLD, fontsize=10.5, ha="right", weight="bold")
    rule(fig, .122)
    txt(fig, .043, .083,
        "D07c  ·  Nearby GC prices, Yahoo GVZ from 2008, trailing 20-day realized vol +3 vol points before that. Flat zero-carry Black plus 5 bp.",
        9.6, SOFT)
    txt(fig, .043, .045,
        "The 2026 point uses 18 December GVZ for a 21 December entry to 29 January 2027. The actual option surface and entry price are unobserved.",
        9.6, SOFT)
    finish(fig, "gold_paths.png")


def yield_search():
    data = pd.read_csv(OUT / "yield_search.csv")
    all_perms = data[data.method.eq("all")].reset_index(drop=True)
    rotate = data[data.method.eq("rotate")].reset_index(drop=True)
    assert all_perms.trials.tolist() == [1, 35, 1225, 6125]
    assert rotate.menu.equals(all_perms.menu)
    fig = plt.figure(figsize=(13.6, 6.2))
    txt(fig, .043, .941, "GOLD    /    THE INCREMENTAL YIELD TEST", 11, TEAL, True)
    txt(fig, .965, .941, "2017–25   ·   NINE DECEMBERS", 10, SOFT, True, "right")
    txt(fig, .043, .859, "The yield result becomes common once timing is flexible", 21, INK, True)
    txt(fig, .043, .781,
        "Share of yield-history assignments with at least one result as unusual as the 63-session rule, holding gold returns fixed.",
        11.9)
    rule(fig, .727)
    labels = ["63 sessions, rise > 0", "Choose lag and threshold",
              "Also choose entry and exit", "Also allow price screens"]
    for x, label, align in [(.043, "CHOICE AVAILABLE", "left"), (.338, "RULES", "right"),
                            (.378, "ALL 362,880 ASSIGNMENTS", "left"), (.946, "ROTATIONS", "right")]:
        txt(fig, x, .664, label, 9.9, SOFT, True, align)
    for i, v in all_perms.iterrows():
        mid = .563 - .105*i
        txt(fig, .043, mid, labels[i], 11.6, INK, i == 0)
        txt(fig, .338, mid, f"{int(v.trials):,}", 11.6, TEXT, False, "right")
        txt(fig, .946, mid,
            f"{int(rotate.at[i, 'as_good_as_fixed'])} of {int(rotate.at[i, 'assignments'])}", 11.6,
            TEXT, False, "right")
        col = TEAL if i == 0 else GOLD if i == 1 else TEXT
        fig.add_artist(plt.Rectangle((.378, mid-.025), .386, .05, color="#EEF2F5", lw=0,
                                     transform=fig.transFigure))
        fig.add_artist(plt.Rectangle((.378, mid-.025), .386*v.fixed_adjusted, .05, color=col, lw=0,
                                     transform=fig.transFigure))
        txt(fig, .829, mid, f"{v.fixed_adjusted:.1%}", 12, col, True, "right")
    rule(fig, .176)
    txt(fig, .043, .115, "Benchmark   ·   Five of 126 possible five-year subsets matched the +6.19% net return. Each search uses that same tail threshold.", 10.1, SOFT)
    txt(fig, .043, .057, "D07c   ·   Joint year permutations preserve gold seasonality. Nine circular shifts also retain runs of yield signals. Post hoc diagnostic.", 10.1, SOFT)
    finish(fig, "gold_search.png")


if __name__ == "__main__":
    conditional()
    path_and_price()
    yield_search()
