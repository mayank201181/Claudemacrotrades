"""Rebuild the Korea figures entirely from the small published ledgers."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

from kgrid import ROOT, OUT, PRIMARY, AGES, HORIZONS

NAVY, TEAL, RUST = "#172F49", "#007D72", "#B44B36"
SLATE, MID, PALE = "#485F74", "#ADBDC8", "#E3EBEF"
CHARTS = ROOT / "charts"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.unicode_minus": True})


def title(fig, kicker, headline, note):
    label(fig, .042, .952, kicker, 10, TEAL, True)
    label(fig, .042, .892, headline, 19.2, NAVY, True)
    label(fig, .042, .837, note, 11.15, SLATE)


def label(fig, x, y, value, size=10, color=NAVY, bold=False, **kwargs):
    return fig.text(x, y, value, fontsize=size, color=color, va="center",
                    weight="bold" if bold else "normal", **kwargs)


def border(fig, x1, x2, y, color=MID, width=.8):
    fig.add_artist(Line2D([x1, x2], [y, y], lw=width, color=color, transform=fig.transFigure))


def finish(fig, file, foot):
    border(fig, .042, .965, .083)
    label(fig, .042, .043, foot, 9.35, SLATE)
    CHARTS.mkdir(exist_ok=True)
    fig.savefig(CHARTS / file, dpi=132, facecolor="white", metadata={"Software": "D07c research"})
    plt.close(fig)


def setup(ax):
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, colors=SLATE, labelsize=9.4, pad=6)


def path_chart():
    paths = pd.read_csv(OUT / "paths.csv.gz", parse_dates=["date"])
    paths = paths[paths.delay.eq(0)].pivot(index="session", columns="date", values="gross_pct")
    events = pd.read_csv(OUT / "events.csv.gz", parse_dates=["date"])
    events = events[events.variant.eq(PRIMARY) & events.era.eq("main")].set_index("date").sort_index()
    crisis = events.mae_pct.idxmin()
    shock = events.loc[crisis]
    assert crisis == pd.Timestamp("2008-09-01") and shock.slowing and len(events) == 20
    fig = plt.figure(figsize=(13.65, 7.90), facecolor="white")
    title(fig, "KOREA    /    20 COMPLETED SIGNALS    /    2005–26",
          "The slower-selling filter still bought before the 2008 crash",
          f"The September 2008 entry lost {abs(shock.mae_pct):.1f}% at the low. "
          f"It took {int(shock.low_to_entry)} more sessions to recover the entry price.")
    label(fig, .042, .76, "KOSPI from the tenth sale", 11.2, NAVY, True)
    label(fig, .27, .76, "Gross change from entry (%)", 9.9, SLATE)
    ax = fig.add_axes([.075, .233, .456, .47])
    setup(ax)
    ax.set_xlim(0, 60)
    ax.set_ylim(-40, 40)
    ax.set_xticks(range(0, 61, 10))
    ax.set_yticks(range(-40, 41, 10))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}".replace("-", "−")))
    for tick in range(-40, 41, 10):
        ax.axhline(tick, color=MID if tick == 0 else PALE, lw=1 if tick == 0 else .75)
    for d, e in events.iterrows():
        held = e["sample"] == "holdout"
        color, width, order = (TEAL, 1.45, 2) if held else ("#B2C3CF", 1, 1)
        if d == crisis:
            color, width, order = RUST, 2.35, 3
        ax.plot(paths.index, paths[d], color=color, lw=width, alpha=1 if d == crisis else .85,
                zorder=order, solid_capstyle="round")
    ax.scatter([shock.day_low], [shock.mae_pct], s=38, color=RUST, zorder=5)
    ax.annotate("24 Oct 2008", (shock.day_low, shock.mae_pct), xytext=(-8, -1),
                va="center", ha="right", fontsize=9.5, color=RUST, weight="bold", textcoords="offset points")
    label(fig, .301, .176, "Seoul sessions after entry", 9.6, SLATE, ha="center")
    for x, txt, tint in [(.076, "Training", "#8A9FAF"), (.193, "Holdout", TEAL), (.306, "1 Sep 2008  ·  training", RUST)]:
        border(fig, x, x + .022, .122, tint, 3.1)
        label(fig, x + .029, .122, txt, 9.6, SLATE)

    # Each bar uses the same zero. Showing the two crisis episodes beside the other 18
    # makes the recovery tail visible without shrinking the ordinary cases to a dot.
    label(fig, .586, .76, "Signal", 10.1, NAVY, True)
    label(fig, .707, .76, "Low versus entry", 10.1, NAVY, True)
    label(fig, .957, .76, "To recover", 10.1, NAVY, True, ha="right")
    label(fig, .707, .727, "Gross close (%)", 9, SLATE)
    label(fig, .957, .727, "Sessions from low", 9, SLATE, ha="right")
    right = fig.add_axes([.707, .104, .153, .599])
    right.axis("off")
    right.set_xlim(-35, 0)
    right.set_ylim(19.5, -.5)
    right.axvline(0, lw=.8, color=MID)
    for i, (d, e) in enumerate(events.iterrows()):
        y = .104 + .599 * (1 - (i + .5) / 20)
        held = e["sample"] == "holdout"
        emphasis = not e.back_by_60
        tint = RUST if emphasis else (TEAL if held else SLATE)
        label(fig, .586, y, d.strftime("%d %b %Y"), 8.95, tint, emphasis)
        mark = f"{e.mae_pct:.1f}".replace("-", "−")
        label(fig, .701, y, mark, 8.95, tint, emphasis, ha="right")
        if e.mae_pct < 0:
            right.barh(i, e.mae_pct, color=tint if emphasis or held else MID, height=.46)
        recovery = f"{int(e.low_to_entry)}" if e.day_low else "—"
        label(fig, .953, y, recovery, 9, tint, emphasis, ha="right")
    finish(fig, "korea_path.png",
           "KRX cash sales and Naver closes. Worst close through session 60, including entry. "
           "A dash means no loss. Red recovery counts extend past session 60.")


def grid_chart():
    g = pd.read_csv(OUT / "variants.csv.gz")
    g = g[g.instrument.eq("cash") & g.delay.eq(1) & g.fast.eq(50) & g.slow.eq(200) & ~g.slowing]
    assert len(g) == len(AGES) * len(HORIZONS)
    fig = plt.figure(figsize=(13.65, 7.8), facecolor="white")
    title(fig, "KOREA    /    NEXT-CLOSE EXECUTION    /    50- AND 200-SESSION FILTER",
          "The 60-session rebound extends beyond the tenth sale",
          "Each cell is the mean net KOSPI return (%) from the next close. "
          "An earlier or later checkpoint changes which runs qualify.")
    colors = LinearSegmentedColormap.from_list("return", [(0, "#AD432F"), (.5, "#FBF7F2"), (.68, "#B8DCD5"), (1, "#006D63")])
    norm = TwoSlopeNorm(vmin=-3, vcenter=0, vmax=22)
    for col, (value, heading, caption) in enumerate([
        ("mean_train", "Training", "First 70% rounded down"),
        ("mean", "Held out", "Remaining completed signals"),
    ]):
        x = .066 + .471 * col
        label(fig, x, .764, heading, 11.3, NAVY, True)
        label(fig, x + .102, .764, caption, 9.6, SLATE)
        ax = fig.add_axes([x, .199, .419, .50])
        setup(ax)
        ax.set_xlim(-.5, len(HORIZONS)-.5)
        ax.set_ylim(len(AGES)-.5, -.5)
        ax.set_xticks(range(len(HORIZONS)), HORIZONS)
        ax.set_yticks(range(len(AGES)), AGES)
        ax.xaxis.tick_top()
        ax.set_ylabel("Consecutive sales", fontsize=9.5, color=SLATE, labelpad=10)
        field = g.pivot(index="age", columns="horizon", values=value)
        counts = g.pivot(index="age", columns="horizon", values="n_train" if not col else "n")
        for i, age in enumerate(AGES):
            for j, h in enumerate(HORIZONS):
                v = field.at[age, h]
                ok = counts.at[age, h] >= 3
                shade = colors(norm(v)) if ok else PALE
                ax.add_patch(Rectangle((j-.5, i-.5), 1, 1, facecolor=shade, ec="white", lw=1.15))
                ink = "white" if ok and (v >= 18 or v < -2.8) else "#0E253B"
                ax.text(j, i, f"{v:.1f}".replace("-", "−") if ok else "—", ha="center", va="center",
                        fontsize=8.8, color=ink, weight="bold" if (age, h) == (10, 60) else "normal")
        ax.add_patch(Rectangle((HORIZONS.index(60)-.5, AGES.index(10)-.5), 1, 1, fill=False, ec=NAVY, lw=2.2))
        label(fig, x+.209, .166, "Holding period in Seoul sessions", 9.4, SLATE, ha="center")
    label(fig, .066, .117, "Outlined cell", 9.6, NAVY, True)
    label(fig, .164, .117, "Tenth sale, delayed entry, 60 sessions", 9.6, SLATE)
    label(fig, .537, .117, "Held cases", 9.6, NAVY, True)
    label(fig, .624, .117, f"{g.n.min()}–{g.n.max()} per cell, {g.query('age==10 & horizon==60').n.item()} in the outlined cell", 9.6, SLATE)
    finish(fig, "korea_grid.png",
           "KRX cash sales and Naver closes, 2005–26. Cost is 2 bp per round trip. "
           "Splits reset within each cell. Nearby cells often reuse the same runs.")


if __name__ == "__main__":
    path_chart()
    grid_chart()
