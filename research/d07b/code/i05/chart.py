"""Recreate the WTI figure from disclosed tables, no downloads."""
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NAVY, SLATE, GRID = "#172F49", "#47637B", "#DCE6EC"
TEAL, RED = "#007D72", "#B44B36"
mpl.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "text.color": NAVY,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.bottom": False, "axes.spines.left": False,
                     "xtick.color": SLATE, "ytick.color": SLATE})


def signed(value):
    return f"{value:+.2f}%".replace("-", "−")


def chart():
    src = ROOT / "i05"
    e = pd.read_csv(src / "events.csv", parse_dates=["date"]).query("variant == 'wti_1824'")
    s = pd.read_csv(src / "summary.csv").query("variant == 'wti_1824'").set_index("sample")
    annual = pd.read_csv(src / "within_eia.csv").set_index("sample").loc["holdout"]
    h = s.loc["holdout"]
    assert sorted(e.date.dt.year) == [y for y in range(2002, 2025) if y != 2005]

    fig = plt.figure(figsize=(14, 8.5), facecolor="white")
    fig.text(.045, .942, "WTI rose on all five holdout dates. The calendar test is weak.",
             fontsize=20, weight="bold")
    fig.text(.046, .899, "18–24 December  |  Long nearby crude, prior close to report close  "
             "|  Net of USD 0.024/bbl round trip", color=SLATE, fontsize=12)
    ax = fig.add_axes([.085, .495, .865, .302])
    ax.set_xlim(2001.35, 2024.65)
    ax.set_ylim(-10.7, 4.6)
    ax.axvspan(2019.5, 2024.65, color="#EAF6F3", zorder=-2)
    for x in [2010.5, 2019.5]:
        ax.axvline(x, color="#98ADBD", lw=1, ls=(0, (3, 3)))
    ax.set_yticks([-10, -5, 0, 4], ["−10%", "−5%", "0%", "+4%"])
    ax.set_xticks(range(2002, 2025), [str(y) if y in [2002, 2011, 2020] else
                                      f"’{y % 100:02d}" for y in range(2002, 2025)])
    ax.grid(axis="y", color=GRID, zorder=-1)
    ax.axhline(0, color=SLATE, lw=1.1)
    ax.tick_params(length=0, pad=6, labelsize=10)
    ax.bar(e.date.dt.year, e.net, width=.64, color=[TEAL if x > 0 else RED for x in e.net], zorder=3)
    for label, key, x in [("EIA bulletin proxy", "pre", 2006), ("In sample", "is", 2015),
                           ("Holdout", "holdout", 2022)]:
        row = s.loc[key]
        ax.text(x, 1.045, f"{label}   {row.hits}/{row.n}   {signed(row['mean'])}",
                ha="center", transform=ax.get_xaxis_transform(), color=SLATE, weight="bold")
    ax.text(2005, -.6, "No\nmark", ha="center", va="top", fontsize=9, color=SLATE)
    ax.text(2008.53, -9.0, signed(e.net.min()), color=RED, weight="bold")
    ax.text(2015.49, 3.17, signed(e.net.max()), color=TEAL, weight="bold")
    fig.text(.046, .399, "How unusual was the holdout mean?", fontsize=15, weight="bold")
    fig.text(.046, .362, "Bars show the middle 90% of 1,000 simulated means. "
             "Dots mark simulation averages.", color=SLATE)

    bx = fig.add_axes([.26, .142, .5, .178])
    bx.set_xlim(-2.6, 2.8)
    bx.set_ylim(-.5, 2.55)
    bx.set_xticks([-2, -1, 0, 1, 2], ["−2%", "−1%", "0%", "+1%", "+2%"])
    bx.tick_params(length=0, pad=7)
    bx.set_yticks([])
    bx.grid(axis="x", color=GRID)
    bx.axvline(h["mean"], ls=(0, (4, 2)), color=TEAL, lw=2, zorder=4)
    bx.text(h["mean"], 1.04, f"Actual {signed(h['mean'])}", color=TEAL, weight="bold",
            ha="center", transform=bx.get_xaxis_transform())
    def label(x, y, word, **kwargs):
        bx.text(x, y, word, va="center", transform=bx.get_yaxis_transform(), **kwargs)
    label(1.115, 2.81, "Rank", ha="right", weight="bold", color=SLATE)
    label(1.31, 2.81, "One-sided p", ha="right", weight="bold", color=SLATE)
    for y, name, row, prefix in [(2, "Matched non-reports¹", h, "matched_"),
                                 (1, "Shuffled dates", h, "shuffle_"),
                                 (0, "EIA days within year", annual, "")]:
        label(-.425, y, name)
        bx.plot([row[prefix + "q05"], row[prefix + "q95"]], [y, y],
                lw=8, solid_capstyle="round", color="#A5BCCD", zorder=3)
        bx.scatter(row[prefix + "null_mean"], y, s=65, color=NAVY, zorder=5)
        label(1.115, y, f"{row[prefix + 'rank']:.1f}%", ha="right", weight="bold")
        label(1.31, y, f"{row[prefix + 'p']:.3f}", ha="right")
    fig.text(.046, .057, "¹ Only three non-report December Wednesdays in 2020–25, all negative. "
             "Each simulated set of five must repeat dates.", color=SLATE, fontsize=10.5)
    fig.text(.046, .025, "Sources   EIA WPSR, This Week in Petroleum, RCLC1 and D07 CL=F. "
             "No qualifying release in 2025. Group labels give hits / n and mean net return.",
             color=SLATE, fontsize=9.5)
    out = ROOT / "charts" / "i05.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=120, metadata={"Software": "D07b"})
    plt.close(fig)


if __name__ == "__main__":
    chart()
