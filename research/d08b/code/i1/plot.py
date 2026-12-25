"""Signal-level risk and the holdout paths, dollars per barrel."""
import matplotlib.pyplot as plt
import pandas as pd

from inputs import HERE, HOME

NAVY, TEAL, BRICK, GREY = "#18314b", "#086f6b", "#b34b32", "#536c82"


def plot(x):
    fig = plt.figure(figsize=(11.7, 5.55), facecolor="white")
    fig.text(.025, .925, "Brent shorts faced a 27.93 drawdown against a 4.49 median gain",
             size=17, weight="bold", color=NAVY)
    fig.text(.025, .864, "Original second delivery  •  Signal dates  •  Gross USD per barrel  •  D+1 close to D+20",
             size=11, color=GREY)
    left = fig.add_axes([.125, .165, .365, .555])
    right = fig.add_axes([.595, .165, .325, .555])
    for ax in (left, right):
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, labelsize=9.5, pad=7, colors=GREY)
    left.set_title("Worst close  ▏   and exit  ●", loc="left", color=NAVY, weight="bold", size=11, pad=17)
    left.set_yticks(range(len(x)), [d.strftime("%d %b %Y") for d in x.signal])
    left.set_ylim(len(x)-.45, -.55)
    left.set_xlim(-31, 29)
    left.axvline(0, color="#758696", lw=1)
    left.grid(axis="x", color="#dee5e9", linewidth=.75)
    left.axhspan(5.5, 8.55, color="#f0f5f8", zorder=-3)
    left.set_xticks([-30, -20, -10, 0, 10, 20])
    for i, row in enumerate(x.itertuples()):
        start, finish = -row.adverse, row.pnl
        colour = TEAL if finish > 0 else BRICK
        left.plot([start, finish], [i, i], color="#90a7b5", lw=2)
        left.plot(start, i, marker="|", ms=11, mew=2, color=NAVY)
        left.plot(finish, i, marker="o", ms=6, color=colour)
        left.text(finish+1.4, i, f"{finish:+.2f}", va="center", color=colour, fontsize=9.1,
                  weight="bold" if i >= 6 else "normal",
                  bbox=dict(facecolor="#f0f5f8" if i >= 6 else "white",
                            edgecolor="none", pad=.2))
    right.set_title("2026 holdout  •  Cumulative P&L", loc="left", color=NAVY, weight="bold", size=11, pad=17)
    right.axhline(0, color="#758696", lw=1)
    right.grid(axis="y", color="#dee5e9", linewidth=.75)
    right.set_xticks([1, 5, 10, 15, 20], ["D+1", "+5", "+10", "+15", "+20"])
    right.set_xlim(1, 20.6)
    right.set_ylim(-32, 22)
    paths = pd.read_csv(HERE / "paths.csv", parse_dates=["signal"])
    lines = paths[(paths.asset == "Brent") & (paths.split == "holdout")]
    for (day, path), c in zip(lines.groupby("signal"), [BRICK, TEAL, NAVY], strict=True):
        right.plot(path.step, path.pnl, color=c, lw=2.2)
        right.plot(20, path.pnl.iloc[-1], marker="o", color=c, ms=5)
        right.text(20.9, path.pnl.iloc[-1], day.strftime("%d %b"), va="center", fontsize=9.5,
                   color=c, weight="bold")
    worst = lines.loc[lines.pnl.idxmin()]
    right.scatter(worst.step, worst.pnl, s=30, color=BRICK)
    right.text(worst.step - .8, worst.pnl-.8, f"−{abs(worst.pnl):.2f}", ha="right",
               va="center", fontsize=10, weight="bold", color=BRICK)
    fig.text(.025, .037, "D08 public curve reconstruction through 21 Dec 2026. Shading marks the holdout. "
             "Closing marks miss intraday excursions.", color=GREY, size=9.2)
    fig.savefig(HOME / "charts/i1.png", dpi=164, facecolor="white")
    plt.close(fig)
