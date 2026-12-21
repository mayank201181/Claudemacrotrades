"""Same-clock comparison graphic built solely from the published control tables."""
from pathlib import Path

from matplotlib import pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
IN = ROOT / "controls"
INK, MUTED, GRID = "#112c42", "#506477", "#dce4e8"
UP, OCHRE = "#00766d", "#b26a0b"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.labelcolor": MUTED,
                     "text.color": INK, "axes.edgecolor": GRID, "xtick.color": MUTED, "ytick.color": INK})


def graphic():
    q = pd.read_csv(IN / "finals.csv.gz", parse_dates=["date"])
    d = q[q.date.ge("2021-01-01") & q.feed.eq("direct") & q.summer & q.quarter_end]
    assert len(d) == 16 and d.clock.eq("07:00").all()
    z = pd.read_csv(IN / "conditional.csv")
    z = z[z.feed.eq("direct")].set_index("condition")
    sel = ["", "_month", "_month_ca_sign", "_month_ca_size"]
    y = z.loc[["clock_BST_QE" + s for s in sel]]
    obs = y.observed.iloc[0] * 100
    fig = plt.figure(figsize=(13.1, 6.8), dpi=150, facecolor="white")
    fig.text(.037, .947, "D07c    /    STERLING     •     21 DEC 2026", size=9, weight="bold", color=UP)
    fig.text(.035, .876, "Six of seven GDP upgrades came with a current-account beat",
             size=19, weight="bold")
    fig.text(.037, .825, "UK finals at 07:00 BST on the last London business day of a quarter, 2021–26. "
             "Short EURGBP from +30 minutes to 17:00 New York.", size=10.8, color=MUTED)
    fig.text(.037, .744, "GDP revisions and current-account news", size=13, weight="bold")
    fig.text(.523, .744, "Matching the news shrinks the gap", size=13, weight="bold")
    fig.text(.523, .696, "Expected mean if the seven upgrade labels move across like dates",
             color=MUTED, size=9.4)
    left = fig.add_axes([.082, .246, .369, .411])
    ax = fig.add_axes([.654, .246, .224, .411])
    for a in [ax, left]:
        a.set_axisbelow(True)
        a.spines[:].set_visible(False)
        a.tick_params(length=0, labelsize=9.4, pad=6)
    left.grid(axis="y", color=GRID, lw=.8)
    left.axvline(0, lw=.8, c=MUTED)
    left.axhline(0, lw=.8, c=MUTED)
    left.set_xlim(-14.7, 17.6)
    left.set_ylim(-67, 110)
    left.set_xticks([-10, -5, 0, 5, 10, 15])
    left.set_yticks([-60, -20, 20, 60, 100])
    left.set_ylabel("Net return  /  bp", fontsize=9.8)
    left.set_xlabel("Current account minus forecast  /  £bn", labelpad=8, fontsize=9.8)
    for mask, marker, col, label in [
            (d.revision_pp.le(0), "o", MUTED, "Flat or lower"),
            (d.revision_pp.eq(.1), "s", OCHRE, "+0.1 pp"),
            (d.revision_pp.ge(.2), "^", UP, "+0.3 pp or more")]:
        w = d[mask]
        left.scatter(w.ca_surprise_bn, w.net * 100, label=label, marker=marker,
                     facecolors="white" if marker == "o" else col, s=66, edgecolors=col,
                     linewidths=1.2, zorder=3)
    left.legend(ncol=3, loc="lower left", bbox_to_anchor=(-.091, 1.043), fontsize=9.2,
                borderpad=0, frameon=False, handletextpad=.2, columnspacing=1.)
    for dt, offset in [("2022-03-31", (-52, -4)), ("2022-09-30", (8, 2)),
                       ("2024-06-28", (-56, -6)), ("2026-03-31", (8, -2))]:
        row, = d[d.date.eq(dt)].itertuples()
        left.annotate(row.date.strftime("%b %Y"), xy=(row.ca_surprise_bn, row.net * 100),
                      xytext=offset, textcoords="offset points", size=8.8, color=INK)
    ax.set_xlim(0, 36)
    ax.set_ylim(3.55, -.78)
    ax.set_xticks([0, 10, 20, 30])
    ax.set_yticks(np.arange(4), ["Clock and quarter-end", "Also month",
                                "Month and CA sign", "Month and CA size"])
    ax.set_xlabel("Mean net return  /  bp", labelpad=8, fontsize=9.8)
    ax.grid(axis="x", color=GRID, lw=.8)
    ax.axvline(obs, ymax=.90, c=UP, linewidth=1.7, zorder=1)
    ax.text(obs, -.58, f"Actual  {obs:.1f}", fontsize=9, ha="right", va="center",
            color=UP, weight="bold", bbox={"fc": "white", "ec": "none", "pad": 1})
    ax.text(41.0, -.58, "Exact p", fontsize=9.1, ha="center", va="center", weight="bold")
    for i, row in enumerate(y.itertuples()):
        bp = 100 * row.null_mean
        ax.barh(i, bp, color=INK, height=.36)
        ax.text(bp+.9, i, f"{bp:.1f}", ha="left", va="center", color=INK, weight="bold", size=9.5)
        ax.text(41.0, i, f"{row.exact_p:.3f}", ha="center", va="center", color=INK, size=10)
    fig.text(.037, .095, "Every comparison holds the clock and quarter-end fixed. CA size groups "
             "misses, beats under £5bn and larger beats. Only 32 assignments remain in the last row.",
             fontsize=9.5, weight="bold")
    fig.text(.037, .045, "D07 calendars, OANDA M1, 1.2 pips round trip. One-sided exact tails are "
             "conditional diagnostics. Two upgrades have no alternative date in the last row.",
             fontsize=9.1, color=MUTED)
    fig.savefig(ROOT / "charts" / "controls.png", dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    graphic()
