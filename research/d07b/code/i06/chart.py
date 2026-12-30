"""Rebuild the Taiwan chart directly from the released net event evidence."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NAVY = "#172F49"
INK = "#53697D"
TEAL = "#007D72"
RUST = "#B44B36"
GOLD = "#A25D09"
LINE = "#D3DEE5"


def plot():
    events = pd.read_csv(ROOT / "i06/events.csv", parse_dates=["entry"])
    current = pd.read_csv(ROOT / "i06/current.csv").iloc[0]
    s = events.loc[events.variant.eq("tw20")].sort_values("entry").copy()
    s["year"] = s.entry.dt.year
    main = s[s.era.eq("main")]
    flagged = main[main.chip_status.eq("chip")]
    assert len(s) == 36 and len(main) == 15 and len(flagged) == 4 and flagged.w.lt(0).all()
    assert current.w_pct > main.w.max()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": NAVY,
                         "axes.labelcolor": NAVY, "xtick.color": INK, "ytick.color": INK})
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 7.6), gridspec_kw={"width_ratios": [1.27, 1]})
    fig.subplots_adjust(left=.063, right=.967, top=.725, bottom=.26, wspace=.17)
    fig.text(.034, .939, "06    /    TAIEX     •     DECEMBER TO JANUARY", fontsize=11, weight="bold", color=TEAL)
    fig.text(.034, .871, "All four past chip-control windows followed a down week", fontsize=23, weight="bold")
    fig.text(.034, .819, "From the last close before 21 December to 20 observed closes later. "
             "Net local price return after 5.2 index points of costs.", fontsize=12, color=INK)

    def pct(v, _):
        return f"{v:g}%".replace("-", "−")

    for ax in (a, b):
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=LINE, lw=.8)
        ax.axhline(0, color=NAVY, linewidth=.95, zorder=1)
        ax.tick_params(length=0, pad=6, labelsize=10)
        ax.yaxis.set_major_formatter(FuncFormatter(pct))
        for side in ax.spines.values():
            side.set_visible(False)

    a.set_title("Annual net returns by entry year", loc="left", pad=14, fontsize=13, weight="bold")
    a.set(xlim=(1989.35, 2025.65), ylim=(-12, 25), yticks=np.arange(-10, 21, 5))
    a.set_xticks([1990, 1995, 2000, 2005, 2010, 2015, 2020, 2025])
    a.axvspan(2020.5, 2025.65, color="#E6F4F1", zorder=-2)
    for border in (2010.5, 2020.5):
        a.axvline(border, color="#A9B8C5", linewidth=.9)
    a.bar(s.year, s.net, width=.71, color=np.where(s.net > 0, TEAL, RUST))
    for key, text in (("pre", "1990–2010"), ("is", "In sample"), ("holdout", "Holdout")):
        q = s[s["sample"].eq(key)]
        col = TEAL if key == "holdout" else NAVY
        a.text(q.year.mean(), 23.7, text, color=col, ha="center", va="center", fontsize=10, weight="bold")
        a.text(q.year.mean(), 21.65, f"{q.net.gt(0).sum()}/{len(q)} up", color=col,
               ha="center", va="center", fontsize=9.5)
    a.set_xlabel("December entry year", labelpad=12)

    b.set_title("2011–25 entries by prior move", loc="left", pad=14, fontsize=13, weight="bold")
    b.set(xlim=(-4.15, 5.3), ylim=(-7, 16.9), yticks=range(-5, 16, 5))
    b.axvline(0, color="#99ADB8", lw=1, ls=":")
    b.axvline(current.w_pct, color=GOLD, linewidth=1.4, dashes=[4, 3])
    b.xaxis.set_major_formatter(FuncFormatter(pct))
    b.set_xlabel("Five-close move ending at entry", labelpad=12)
    b.text(current.w_pct-.15, 13.2, "18 Dec 2026\n" + f"{current.w_pct:+.2f}%", color=GOLD,
           fontsize=10.5, weight="bold", ha="right", va="top", linespacing=1.4)
    for row in main.itertuples(index=False):
        color = TEAL if row.net > 0 else RUST
        is_chip = row.chip_status == "chip"
        unknown = row.chip_status == "unknown"
        b.scatter(row.w, row.net, s=78 if is_chip else 50, marker="D" if is_chip else "o",
                  facecolors="white" if unknown else color, edgecolors=color if unknown else "white",
                  linewidth=1.6 if unknown else .8, zorder=3)
        if is_chip:
            dx = -9 if row.year == 2024 else 9
            b.annotate(str(row.year), (row.w, row.net), xytext=(dx, 1), textcoords="offset points",
                       fontsize=10, ha="left" if dx > 0 else "right", va="center", weight="bold", color=NAVY)
    symbols = [Line2D([], [], marker=marker, linestyle="none", markersize=8, markeredgecolor=TEAL,
                      markerfacecolor=fill, label=label)
               for marker, fill, label in (("D", TEAL, "US chip action in window"),
                                           ("o", TEAL, "None recorded"),
                                           ("o", "white", "Before coverage"))]
    b.legend(handles=symbols, loc="upper center", bbox_to_anchor=(.5, -.221), ncol=3,
             frameon=False, borderaxespad=0, fontsize=9.2, handletextpad=.35, columnspacing=.9)
    fig.add_artist(Line2D([.034, .968], [.106, .106], transform=fig.transFigure, color=LINE))
    fig.text(.034, .065, "The D07 calendar starts in 2018. Policy labels are known only after entry. "
             "The dashed line marks the current setup, with no completed return.", color=INK, fontsize=10.2)
    fig.text(.034, .028, "Sources   TWSE archives through June 1997, Yahoo Finance ^TWII thereafter and D07 US policy dates. "
             "Cut   18 Dec 2026, Taipei close.", color=INK, fontsize=9.4)
    fig.savefig(ROOT / "charts/i06.png", facecolor="white", dpi=120, metadata={"Software": "D07b"})
    plt.close(fig)


if __name__ == "__main__":
    plot()
