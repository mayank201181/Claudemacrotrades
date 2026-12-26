"""Three reproducible static figures. Only CSV outputs enter the plots."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
INK, GREY, SEA, WARM, RULE, LIGHT = "#102c41", "#516375", "#007e7c", "#b34220", "#d7e1e7", "#f2f6f8"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.labelcolor": GREY,
                     "xtick.color": GREY, "ytick.color": INK, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.bottom": False,
                     "axes.spines.right": False, "axes.spines.left": False,
                     "xtick.major.size": 0, "ytick.major.size": 0, "axes.titleweight": "bold"})


def canvas(k, title, sub, h=8.5):
    f = plt.figure(figsize=(14, h), facecolor="white")
    f.text(.052, .946, "C24   /   BIG DAYS     •     " + k, color=SEA, weight="bold", fontsize=11)
    f.text(.052, .878, title, size=23, weight="bold")
    f.text(.052, .827, sub, size=12, color=GREY)
    return f


def finish(f, tag, note):
    f.text(.052, .073, note, color=GREY, fontsize=10)
    f.text(.052, .035, "Source  ·  C24 public market and event histories through 24 Dec 2026", color=GREY, fontsize=9)
    f.text(.948, .035, tag + ".png", ha="right", color=GREY, fontsize=9)
    path = ROOT / "charts"
    path.mkdir(exist_ok=True)
    f.savefig(path / (tag + ".png"), dpi=155)
    plt.close(f)


def dotted(ax, labels, first, second, one, two):
    y = np.arange(len(labels))
    ax.set_ylim(len(labels)-.35, -.65)
    ax.set_yticks(y, labels=labels)
    ax.tick_params(axis="y", pad=11)
    ax.axvline(0, color=GREY, lw=1, alpha=.7)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=RULE, linewidth=.7)
    a, b = 100*np.array(first), 100*np.array(second)
    ax.hlines(y, a, b, color="#96a8b3", lw=1.8)
    ax.scatter(a, y, color=WARM, s=65, edgecolors="white", zorder=3, label=one)
    ax.scatter(b, y, color=SEA, s=80, marker="D", edgecolors="white", zorder=4, label=two)
    ax.legend(loc="lower center", bbox_to_anchor=(.48, 1.025), ncol=2, frameon=False, fontsize=11)
    ax.margins(x=.12)
    ax.set_xlabel("Change in probability, percentage points", labelpad=10)


def lifts():
    t = pd.read_csv(ROOT / "tests.csv")
    a = t[(t.market == "ALL") & (t.metric == "odds") & (t.horizon == 1) &
          (t.denominator == 21)].set_index("event")
    s = pd.read_csv(TABLES / "sensitivity.csv")
    s = s[(s.period == "all") & (s.horizon == 1)]
    left = {"payrolls": "Payrolls", "us_cpi": "US CPI", "fed": "Fed", "own_event": "Own event",
            "ecb": "ECB", "month_end": "Month-end", "option_month": "Monthly expiry",
            "msci": "MSCI", "post_holiday": "Reopening"}
    right = {"tight_range": "Tight range", "inside_week": "Inside week", "rv_low": "RV at low",
             "big1": "Big last day", "big5": "Big in five", "rv_high": "High RV",
             "extreme52": "52w extreme", "z21_move": "21-day stretch", "cot_tail": "CFTC tail"}
    f = canvas("01", "Which flags change the odds at the next close?",
               "Equal weight per entry date. Each market is compared with its own eligible history.")
    aa = a.reindex(left)
    ax = f.add_axes([.165, .20, .30, .51])
    dotted(ax, list(left.values()), aa.early_lift, aa.late_lift, "Through 2018", "2019–26")
    ax = f.add_axes([.65, .20, .29, .51])
    def v(code):
        return s[s.check == code].set_index("event").lift.reindex(right)
    dotted(ax, list(right.values()), v("common_21"), v("common_250"), "21-day scale", "250-day scale")
    finish(f, "odds", "Right panel keeps exactly the same dates and signals and changes only the scale used to classify the following move.")


def strip():
    data = pd.read_csv(TABLES / "spx_strip.csv").set_index("event")
    keep = {"all": "All closes", "us_event": "Any US news", "payrolls": "Payrolls",
            "us_cpi": "US CPI", "fed": "Fed", "option_month": "Monthly expiry",
            "tight_range": "Tight range", "big1": "Big last day"}
    t = data.reindex(keep).dropna(subset=["n"])
    f = canvas("02", "How much of the next SPX move was in the strip?",
               "Same cash bell and next expiry. Mean absolute return versus ATM premium proxies, in S&P 500 basis points.")
    ax = f.add_axes([.22, .19, .70, .51])
    y = np.arange(len(t))
    ax.set_ylim(len(t)-.4, -.6)
    ax.set_yticks(y, labels=[f"{keep[k]}   ·   {int(n)}" for k, n in t.n.items()])
    ax.tick_params(axis="y", pad=12)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=RULE, lw=.7)
    ax.barh(y, t.realised_bp, color="#a9c5d4", height=.56, label="Realised")
    ax.scatter(t.day_bp, y, color=SEA, edgecolors="white", s=98, zorder=4, label="VIX1D")
    ax.scatter(t.month_bp, y, color=INK, marker="D", s=63, zorder=4, label="VIX scaled to one day")
    breakeven = t.day_bp + t.round_trip_bp + t.extra_cost_bp
    ax.scatter(breakeven, y, color=WARM, marker="|", s=300, linewidths=2.5, zorder=5,
               label="VIX1D plus costs")
    ax.legend(loc="lower center", bbox_to_anchor=(.45, 1.025), frameon=False, ncol=4, fontsize=11)
    ax.set_xlim(0, max(t.realised_bp.max(), t.month_bp.max(), breakeven.max()) * 1.09)
    ax.set_xlabel("Basis points of spot", labelpad=10)
    finish(f, "strip", "Matched cash marks start in March 2024. Costs are 2 bp plus 10% of premium. A volatility strip is a proxy for an ATM price.")


def model():
    t = pd.read_csv(TABLES / "brier.csv")
    b = pd.read_csv(TABLES / "calibration.csv")
    t = t[(t["sample"] == "all") & (t.period == "late")]
    b = b[(b["sample"] == "all") & (b.period == "late") & (b.block == "neighbours")]
    labels = {"own_vol": "Own vol", "schedule": "Schedule", "flows": "Flows",
              "quiet": "Quiet", "stretched": "Stretched", "neighbours": "Neighbours"}
    f = canvas("03", "What survives a yearly refit?",
               "2019–26 forecasts. The left panel measures each block against the preceding specification. The right shows calibration.")
    left = f.add_axes([.155, .21, .34, .50])
    right = f.add_axes([.64, .21, .30, .50])
    y = np.arange(len(labels))
    left.axvline(0, color=GREY, lw=1)
    left.set_axisbelow(True)
    left.grid(axis="x", color=RULE)
    left.set_yticks(y, labels=list(labels.values()))
    left.set_ylim(len(y)-.40, -.60)
    left.tick_params(axis="y", pad=12)
    right.plot([0, .7], [0, .7], color=GREY, ls="--", lw=1.2)
    for i, (h, color, mark) in enumerate([(1, INK, "o"), (3, WARM, "^"), (5, SEA, "D")]):
        a = t[t.horizon == h].set_index("block").reindex(labels)
        left.errorbar(a.gain_vs_previous*1e4, y+.22*(i-1), xerr=a.gain_se*1e4*1.96,
                      ls="none", marker=mark, markersize=7, capsize=2, color=color, label=f"{h}d")
        cal = b[(b.horizon == h) & (b.dates >= 30)]
        right.plot(cal.predicted, cal.actual, ls="-", marker=mark, color=color, label=f"{h}d")
    left.set_xlabel("Brier improvement × 10,000", labelpad=10)
    left.legend(loc="lower center", bbox_to_anchor=(.48, 1.025), frameon=False, ncol=3)
    right.set_xlim(0, .7)
    right.set_ylim(0, .7)
    right.grid(color=RULE, lw=.75)
    right.xaxis.set_major_formatter(PercentFormatter(1, 0))
    right.yaxis.set_major_formatter(PercentFormatter(1, 0))
    right.set_xlabel("Predicted", labelpad=10)
    right.set_ylabel("Observed", labelpad=12)
    right.set_title("Full model", pad=22)
    finish(f, "skill", "Whiskers show ±1.96 date-based HAC standard errors. Calibration bins require 30 represented dates. Dashed line denotes equality.")


if __name__ == "__main__":
    lifts()
    strip()
    model()
