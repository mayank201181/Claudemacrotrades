"""Plot three fixed cuts only. Read published percentages and counts."""
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(os.environ.get("C28_WORK", "/workspace/scratch/c28")) / "mpl"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

from inputs import ADDED, BASE, CL, FX, OUT, PROXY_FX, RATES

INK = "#142e42"
SLATE = "#466174"
SEA = "#00746c"
RUST = "#ae4826"
PALE = "#e0e7e7"
BG = "#fafbf9"
CMAP = mcolors.LinearSegmentedColormap.from_list("odds", [RUST, "#f8f6f1", SEA])
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "text.color": INK, "axes.labelcolor": SLATE,
                     "ytick.color": SLATE, "xtick.color": SLATE})


def base(no, title, note, size):
    fig = plt.figure(figsize=size, facecolor=BG)
    fig.text(.045, .966, f"C28   /   FIRST PASSAGE                                  {no:02d}   /   03",
             size=10, color=SEA, weight="bold", va="top")
    fig.text(.045, .924, title, va="top", size=21, weight="bold")
    fig.text(.045, .868, note, size=11, color=SLATE, va="top")
    return fig


def end(fig, name, msg):
    fig.text(.045, .048, msg, color=SLATE, size=9, va="center", linespacing=1.5)
    fig.savefig(OUT/name, dpi=160, facecolor=fig.get_facecolor(),
                metadata={"Software": "C28"})
    plt.close(fig)


def term():
    x = pd.read_csv(OUT/"panel.csv")
    x = x[(x.group == "FX") & (x["mode"] == "hl") & (x["sample"] == "overlap") &
          (x.tag.isin(["vol_low", "vol_high"])) & (x.period != "all") & (x.k == 1)]
    x = x[x.side.isin(["up", "down", "dnt"])]
    fig = base(1, "Quiet starts produced more FX touches at every horizon",
               "27 pairs   ·   Walls at 1× RV21 × √sessions   ·   Observed share of paths in %   ·   Each start date gets one vote",
               (14, 8.8))
    for t, (era, title) in enumerate((("through_2018", "Through 2018"), ("2019_26", "2019–26"))):
        for col, side in enumerate(["up", "down", "dnt"]):
            ax = fig.add_axes([.082+.312*col, .522-.343*t, .257, .226], facecolor=BG)
            sel = x[(x.period == era) & (x.side == side)]
            p = 100*sel.model.iloc[0]
            ax.axhline(p, color=INK, lw=1.6, ls=(0, (3, 3)))
            for state, c, shape in [("vol_low", SEA, "o"), ("vol_high", RUST, "s")]:
                v = sel[sel.tag == state].sort_values("h")
                ax.plot(range(4), v.real*100, color=c, linewidth=2.4, marker=shape, markersize=7)
            bounds = [min(p, x.real.min()*100)-2.5, max(p, x.real.max()*100)+2.5]
            ax.set_ylim(5*np.floor(bounds[0]/5), 5*np.ceil(bounds[1]/5))
            ax.set_xlim(-.15, 3.15)
            ax.set_xticks(range(4), ["5", "10", "21", "63"])
            ax.grid(axis="y", color=PALE)
            ax.set_axisbelow(True)
            ax.spines[:].set_visible(False)
            ax.tick_params(length=0, pad=7)
            if t == 0:
                ax.set_title(["Upper touch", "Lower touch", "Double no-touch"][col],
                             loc="left", fontsize=14, pad=15, weight="bold")
            else:
                ax.set_xlabel("Sessions", labelpad=7)
            if col == 0:
                ax.set_ylabel(title, weight="bold", color=INK, labelpad=10)
    fig.text(.08, .445, "●   Below prior annual vol median", color=SEA, weight="bold")
    fig.text(.407, .445, "■   At or above median", color=RUST, weight="bold")
    fig.text(.675, .445, "– –   Continuous model", color=INK, weight="bold")
    end(fig, "01_fx_regimes.png",
        "C28 panel.csv   ·   Observed highs and lows, overlapping windows. Both touches may occur in one window.\n"
        "USD legs and crosses in market convention. Eight markets include earlier prints or London-open proxies. Latest FX close 24 Dec 2026.")


def table(no, markets, labels, cuts, matrix, title, subtitle, name, msg, separators=()):
    h = 12.3 if no == 2 else 10.4
    fig = base(no, title, subtitle, (14.6, h))
    n, m = matrix.shape
    ax = fig.add_axes([.175, .115, .776, .649])
    ax.set_facecolor(BG)
    ax.set_xlim(-.5, m-.5)
    ax.set_ylim(n-.5, -.5)
    ax.spines[:].set_visible(False)
    ax.set_xticks(range(m), labels)
    ax.set_yticks(range(n), markets)
    ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=8, labelsize=10)
    for r in range(n):
        for c in range(m):
            v = matrix[r, c]
            scale = cuts[c]
            color = CMAP(np.clip(.5+v/(2*scale), 0, 1)) if np.isfinite(v) else PALE
            ax.add_patch(plt.Rectangle((c-.5, r-.5), 1, 1, facecolor=color,
                                       edgecolor=BG, linewidth=1.4))
            label = (f"{v:+.1f}" if abs(v) >= .05 else "0.0") if np.isfinite(v) else "—"
            ax.text(c, r, label, ha="center", va="center", size=10,
                    color="white" if abs(v)>.66*scale else INK)
    for row in separators:
        ax.axhline(row-.5, lw=2.4, color=INK)
    for c in range(2, m, 2):
        ax.axvline(c-.5, color=BG, lw=6)
    for c, name_group in enumerate((["Touch at 1×", "Touch at 2×", "Finish | 1× hit", "Double no-touch"]
                                     if no == 2 else ["Upper 1×", "Lower 1×", "Upper 2×", "Lower 2×"])):
        fig.text(.175+.776*(2*c+1)/m, .807, name_group, ha="center", size=12, weight="bold")
    fig.text(.175, .082, "■   Below model", color=RUST, weight="bold", size=10)
    fig.text(.34, .082, "■   Above model", color=SEA, weight="bold", size=10)
    fig.text(.525, .082, "Darker tones show larger absolute gaps. Values in points.", size=10, color=SLATE)
    end(fig, name, msg)


def maps(data):
    a = data[(data["sample"] == "overlap") & (data.h == 21) &
             (data.vol == data.market.map(BASE)) &
             data.family.isin(["dnt", "touch", "finish"])]
    lookup = a.set_index(["market", "family", "k", "side"])
    def get(s, family, k, side, era):
        key = (s, family, k, side)
        if key not in lookup.index:
            return np.nan
        row = lookup.loc[key]
        return 100*row[era+"_effect"] if row[era+"_n"] >= 20 else np.nan
    fx = np.array([[get(s, f, k, side, "late")
                    for f, k, side in (("touch", 1, "up"), ("touch", 1, "down"),
                        ("touch", 2, "up"), ("touch", 2, "down"),
                        ("finish", 1, "up"), ("finish", 1, "down"),
                        ("dnt", 1, "both"), ("dnt", 2, "both"))] for s in FX])
    table(2, [s+(" *" if s in PROXY_FX else "") for s in FX], ["Up", "Down"]*3 + ["±1×", "±2×"],
          [10, 10, 6, 6, 15, 15, 12, 12], fx,
          "Where the hit and the finish diverged",
          "2019–26   ·   21 sessions   ·   Actual minus model, in percentage points   ·   Finish is conditional on a touch, relative to 50%",
          "02_touch_and_finish.png",
          "C28 tests.csv   ·   * Includes clock proxies. Lines separate G10 dollar pairs, managed FX, other USD pairs and crosses.\n"
          "Colour limits by column group are ±10, ±6, ±15 and ±12 pt. Fewer than 20 observations shown as a dash. Dates through 24 Dec 2026.",
          (9, 18, 21))
    more = sum(ADDED.values(), [])
    x = np.array([[get(s, "touch", k, side, era) for k in (1, 2) for side in ("up", "down")
                   for era in ("early", "late")] for s in more])
    table(3, more, ["To 2018", "2019–26"]*4, [10.,10.,10.,10.,6.,6.,6.,6.], x,
          "Yield, equity and commodity touch gaps",
          "21 sessions   ·   Actual minus reflection in percentage points   ·   60-session yield volatility in bp, 21-session volatility elsewhere",
          "03_other_markets.png",
          "C28 tests.csv   ·   Intraday ranges only. Dashes indicate fewer than 20 valid starts. US 2y, Bund and JGB have limited candle history.\n"
          "An upper yield touch means yields rose. Colour limits are ±10 pt for 1× and ±6 pt for 2×. Local sessions through 25 Dec 2026.", (4, 12))


if __name__ == "__main__":
    term()
    maps(pd.read_csv(OUT/"tests.csv", low_memory=False))
