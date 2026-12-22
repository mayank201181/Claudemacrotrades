"""Event, rollover and calendar-control chart for item 5."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from inputs import PROJECT

NAVY, TEAL, BRICK, GREY = "#18314b", "#086f6b", "#b34b32", "#53687b"


def plot(events, costs, nulls):
    a = events[events.variant == "annual"].reset_index(drop=True)
    y = a.bp.to_numpy()
    x = np.arange(len(y))
    y_fixed = a.event.map(costs.set_index("report").fixed_proxy_bp)
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": NAVY,
                         "axes.labelcolor": GREY, "axes.titlecolor": NAVY,
                         "xtick.color": GREY, "ytick.color": GREY, "font.size": 10})
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12.8, 5.35), gridspec_kw={"width_ratios": [1.18, 1]})
    fig.subplots_adjust(left=.065, right=.979, top=.76, bottom=.205, wspace=.23)
    fig.text(.032, .933, "Bund cheapening depends on which bond you keep", fontsize=18,
             fontweight="bold", ha="left")
    fig.text(.032, .865, "D+5 to D+20  ·  10y Bund yield change less 10y EUR swap change  ·  positive favours the short",
             fontsize=11.5, color=GREY)
    for axis in (ax, bx):
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color("#d0dadf")
        axis.set_axisbelow(True)
        axis.grid(axis="y", color="#e4ebf0")
        axis.tick_params(length=0, pad=6)
    ax.set_title("Annual financing reports  /  bp", loc="left", fontweight="bold", pad=11, fontsize=12)
    ax.axvspan(3.5, 5.55, color="#eef4f7", lw=0)
    ax.text(4.97, 17.45, "HOLDOUT", ha="center", fontsize=9, color=GREY, fontweight="bold")
    ax.bar(x - .09, y, color=[TEAL if v > 0 else BRICK for v in y], width=.48)
    ax.set_xticks(x, a.event.dt.year)
    ax.set_xlim(-.63, 5.58)
    ax.set_ylim(-3, 19)
    ax.axhline(0, color=NAVY, lw=.8)
    ax.set_yticks([0, 4, 8, 12, 16])
    for i, v in enumerate(y):
        ax.text(i - .09, v + (.45 if v > 0 else -1.45), f"{v:+.1f}".replace("-", "−"),
                ha="center", fontsize=9.5, fontweight="bold")
        if np.isfinite(y_fixed[i]):
            z = y_fixed[i]
            ax.scatter(i + .29, z, s=56, marker="D", color=NAVY, zorder=4, edgecolor="white")
            ax.text(i + .29, z + .8, f"{z:.1f}", ha="center", fontsize=9, color=NAVY)
    ax.legend(handles=[Line2D([], [], color=TEAL, lw=7, label="Rolling benchmark"),
                       Line2D([], [], marker="D", lw=0, color=NAVY, label="Same ISIN at noon")],
              loc="upper left", frameon=False, fontsize=9.5, borderpad=.25)
    bx.set_title("Six-event mean  /  1,000 draws", loc="left", fontweight="bold", pad=11, fontsize=12)
    bins = np.arange(np.floor(nulls[["annual_bp", "matched_bp"]].min().min()),
                     np.ceil(nulls[["annual_bp", "matched_bp"]].max().max()) + 1)
    bx.hist(nulls.annual_bp, bins=bins, color="#b7c9d9", edgecolor="white", lw=.55, label="Same-year shuffle")
    bx.hist(nulls.matched_bp, bins=bins, histtype="step", color=TEAL, lw=2,
            label="Matched December¹")
    bx.axvline(y.mean(), color=BRICK, lw=2.3)
    bx.text(y.mean() - .35, bx.get_ylim()[1] * .69, f"Actual\n+{y.mean():.2f} bp",
            ha="right", va="top", color=BRICK, fontweight="bold", fontsize=10,
            bbox=dict(boxstyle="square,pad=.15", fc="white", ec="none", alpha=.93))
    bx.set_ylabel("Draws", fontsize=10)
    bx.set_xlabel("Mean cheapening (bp)", labelpad=5)
    bx.legend(loc="upper left", frameon=False, fontsize=9.5, borderpad=.25)
    fig.text(.032, .074, "¹ Weekday, month and prior trend. Only three other Decembers supply matches, so controls repeat.",
             color=GREY, fontsize=9)
    fig.text(.032, .032, "Sources   D08 T09, Bloomberg and Reuters report dates, Bundesbank noon marks. All figures exclude execution and carry.",
             color=GREY, fontsize=9)
    dest = PROJECT / "charts" / "i5.png"
    dest.parent.mkdir(exist_ok=True, parents=True)
    fig.savefig(dest, dpi=170, facecolor="white")
    plt.close(fig)
