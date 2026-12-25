"""Paired reaction dots for each decision, with its pre-event state alongside."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

from t02_sources import ROOT

NAVY, TEAL, AMBER, SLATE = "#142D48", "#007971", "#B75D09", "#456077"
PATH = "charts/t02_boj.png"


def chart(h, t):
    h = h.sort_values("date").reset_index(drop=True)
    n = len(h)
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor="white")

    def text(x, y, s, size=11, color=NAVY, bold=False, **kwargs):
        fig.text(x, y, s, fontsize=size, color=color, fontweight="bold" if bold else "normal",
                 va="center", **kwargs)

    text(.025, .944, f"USDJPY rose through +1 after {h.fx_1_pct.gt(0).sum()} of {n} BoJ decisions to tighten",
         20, bold=True)
    text(.025, .88, "From the last pre-decision 17:00 NY close to each market’s +1 and +5 closes. "
         "JGBs use the prior and subsequent Tokyo marks.", 11.6, SLATE)

    desc = fig.add_axes([.025, .19, .305, .556])
    cols = [("USDJPY change (%)", "fx_1_pct", "fx_5_pct", .363, .28, (-4.35, 2.1), [-4, -3, -2, -1, 0, 1, 2]),
            ("JGB 2y change (bp)", "post_1_bp", "post_5_bp", .698, .277, (-11.3, 10.4), [-10, -5, 0, 5, 10])]
    for title, first, last, left, width, limits, ticks in cols:
        ax = fig.add_axes([left, .19, width, .556])
        ax.set(xlim=limits, ylim=(n-.5, -.5), xticks=ticks, yticks=[])
        for spine in ax.spines.values():
            spine.set_visible(False)
        for k in ticks:
            ax.axvline(k, lw=1.2 if k == 0 else .65, color="#7891A4" if k == 0 else "#E3EAF0", zorder=1)
        ax.tick_params(axis="x", length=0, labelsize=10.5, colors=SLATE, pad=8)
        ax.axhline(2.5, lw=1.2, color=SLATE, ls=(0, (2, 3)), zorder=0)
        # Separate dots vertically where the two prices would otherwise obscure one another.
        offset = (h[first] - h[last]).abs().lt(.04 * (limits[1] - limits[0])).astype(float) * .157
        for i in range(n):
            ax.plot([h.at[i, first], h.at[i, last]], [i-offset[i], i+offset[i]],
                    color="#AABDCB", linewidth=2.4, zorder=2)
        ax.scatter(h[first], np.arange(n) - offset, s=90, facecolors=TEAL, edgecolors="white", zorder=3,
                   lw=1, label="+1")
        ax.scatter(h[last], np.arange(n) + offset, s=57, facecolors=AMBER, edgecolors="white", marker="D", zorder=4,
                   lw=1, label="+5")
        text(left, .796, title, 11.4, bold=True)
        ax.legend(loc="lower right", bbox_to_anchor=(1.03, 1.04), borderaxespad=0, frameon=False,
                  handletextpad=.14, handlelength=1.3, columnspacing=.8,
                  ncol=2, labelcolor=NAVY, fontsize=10.5)
    desc.set(xlim=(0, 1), ylim=(n-.5, -.5))
    desc.axis("off")
    for i, r in h.iterrows():
        d = pd.Timestamp(r.date)
        label = d.strftime("%d %b %Y") + ("*" if d.strftime("%Y-%m") == "2024-03" else "")
        desc.text(0, i, label, color=NAVY, va="center", fontsize=10.7, weight="bold")
        desc.text(.68, i, f"{r.fx_21d_pct:+.2f}%", color=SLATE, ha="right", va="center", fontsize=10.7)
        net = "—" if pd.isna(r.tff_net) else f"{r.tff_net / 1000:+.1f}"
        desc.text(.986, i, net, color=SLATE, ha="right", va="center", fontsize=10.7)
    desc.axhline(2.5, lw=1.2, color=SLATE, ls=(0, (2, 3)))
    text(.025, .796, "BoJ date", 11, bold=True)
    text(.232, .796, "FX 21d", 11, bold=True, ha="right")
    text(.326, .796, "JPY net (k)", 11, bold=True, ha="right")
    fig.add_artist(Rectangle((.025, .058), .95, .057, transform=fig.transFigure,
                             facecolor="#E9F4F3", edgecolor="none", zorder=0))
    text(.036, .087, f"18 Dec 2026 setup   ·   USDJPY {t.fx_21d_pct:+.2f}% over 21 closes to 17 Dec"
         f"   ·   Funds net {t.tff_net/1000:+.1f}k contracts on 14 Dec, less short than in all {h.tff_net.count()} cases",
         11.1, TEAL, True)
    text(.025, .026, "* March 2024 exit. Left columns end before the decision. CFTC futures-only leveraged fund data were "
         "unavailable before 2010. Data from C12, CFTC and Japan MoF.", 9.7, SLATE)
    fig.savefig(ROOT / PATH, dpi=120)
    plt.close(fig)
