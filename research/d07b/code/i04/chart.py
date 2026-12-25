"""Holdout risk and payoff from the published sale-10 rows. No network or daily histories."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

NAVY, TEAL, RUST = "#172F49", "#007D72", "#B44B36"
SLATE, MID, PALE = "#485F74", "#ADBDC8", "#E3EBEF"


def signed(x):
    return f"{x:+.1f}".replace("-", "−")


def draw(events, target):
    def by_variant(id):
        z = events.loc[events.variant.eq("i04_" + id) & events["sample"].eq("holdout")]
        return z.set_index("date", verify_integrity=True).sort_index()

    k20, k60, f20, f60 = [by_variant(v) for v in ("k10_h20", "k10_h60", "f10_h20", "f10_h60")]
    dates = pd.to_datetime(k60.index)
    assert all(q.index.equals(k60.index) for q in (k20, f20, f60))
    assert len(dates) == 6 and k60.net.gt(0).all() and k60.max_drawdown_pct.le(-5).sum() == 3
    fig = plt.figure(figsize=(13, 6.85), dpi=120, facecolor="white")

    def text(x, y, value, size=11, color=NAVY, bold=False, **kwargs):
        fig.text(x, y, value, color=color, fontsize=size, weight="bold" if bold else "normal",
                 family="DejaVu Sans", va="center", **kwargs)

    text(.038, .946, "KOREA    /    SIX HOLDOUT EVENTS    /    2016–25", 10.6, TEAL, True)
    text(.038, .876, "KOSPI gained in all six cases by day 60. Three drew down over 5%.", 17.7, bold=True)
    text(.038, .811, "The 10th consecutive foreign sale follows a KOSPI close below the 50- and 200-day averages.", 11.8, SLATE)
    text(.038, .727, "Signal date", 11.3, bold=True)
    y = np.arange(len(dates))
    bottom, height = .243, .448
    for row, date in enumerate(dates):
        text(.038, bottom + height * (1 - (row + .5) / len(dates)), date.strftime("%d %b %Y"), 11.5, SLATE)

    groups = [
        (.152, .352, "Long KOSPI  (%)", (-5., 42.), [0, 10, 20, 30, 40], k60.net, k20.net),
        (.54, .167, "KOSPI drawdown  (%)", (-12., .25), [-10, -5, 0], k60.max_drawdown_pct, None),
        (.75, .215, "Short USDKRW  (%)", (-5.3, 7.9), [-4, 0, 4], f60.net, f20.net),
    ]
    for left, width, title, limits, ticks, final, early in groups:
        text(left, .727, title, 11.3, bold=True)
        ax = fig.add_axes([left, bottom, width, height])
        ax.set_xlim(*limits)
        ax.set_ylim(len(y) - .5, -.5)
        ax.set_yticks([])
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}".replace("-", "−")))
        ax.tick_params(axis="x", length=0, labelsize=9.7, colors=SLATE, pad=7)
        for sp in ax.spines.values():
            sp.set_visible(False)
        for tick in ticks:
            ax.axvline(tick, color=MID if tick == 0 else PALE, lw=1.1 if tick == 0 else .8, zorder=0)
        for row in y:
            value = final.iloc[row]
            shade = TEAL if value >= 0 else RUST
            ax.barh(row, value, color=shade, height=.365, zorder=1)
            tip = value
            if early is not None and early.iloc[row] * value > 0:
                tip = np.sign(value) * max(abs(value), abs(early.iloc[row]))
            ax.annotate(signed(value), (tip, row), xytext=(7 if value >= 0 else -7, 0),
                        textcoords="offset points", ha="left" if value >= 0 else "right",
                        va="center", color=shade, fontsize=10, fontweight="bold")
        if early is not None:
            ax.scatter(early, y, color="white", edgecolor=NAVY, s=46, linewidth=1.55, zorder=3)

    mark = Line2D([.045], [.137], marker="o", markersize=6.7, markeredgewidth=1.55, markeredgecolor=NAVY,
                  markerfacecolor="white", ls="none", transform=fig.transFigure)
    fig.add_artist(mark)
    text(.059, .137, "+20 net return", 10.5, bold=True)
    fig.add_artist(Line2D([.195, .213], [.137, .137], lw=7, solid_capstyle="butt",
                          color=TEAL, transform=fig.transFigure))
    text(.223, .137, "+60 net return", 10.5, bold=True)
    text(.37, .137, "Drawdown is the largest gross fall from a running high through +60.", 10.5, SLATE)
    fig.add_artist(Line2D([.038, .962], [.095, .095], lw=.8, color=MID, transform=fig.transFigure))
    text(.038, .051, "Naver / KRX closes and Fed H.10 noon NY fixes, each on its own calendar. Costs are 2 bp on KOSPI and 10.5 bp on FX.", 10, SLATE)
    fig.savefig(target, dpi=120, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    draw(pd.read_csv(Path("i04/events.csv")), Path("charts/i04_korea.png"))
