"""Three fixed views. No ranking by later outcomes."""
from pathlib import Path
import os
from config import CACHE, HERE, FOCUS, LABEL, SIDES, HS
os.environ.setdefault("MPLCONFIGDIR", str(CACHE / "mpl"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from publish import ledger_table

NAVY, TEAL, RED, INK, GREY, PALE = "#123454", "#007e77", "#b85028", "#1c2a38", "#586d7d", "#d8e3ea"
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.spines.bottom": False, "axes.axisbelow": True, "xtick.color": GREY,
                     "ytick.color": INK, "xtick.major.size": 0, "ytick.major.size": 0,
                     "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlepad": 14})


def canvas(title, subtitle, height=7):
    f = plt.figure(figsize=(13, height), facecolor="white")
    f.text(.055, .95, "C41    /    US MACRO SURPRISES                                     24 DEC 2026     •     HISTORICAL SAMPLE",
           color=TEAL, fontsize=10, fontweight="bold")
    f.text(.055, .886, title, color=NAVY, fontsize=22, fontweight="bold")
    f.text(.055, .836, subtitle, color=GREY, fontsize=11.5)
    return f


def save(f, number, note):
    f.text(.055, .049, note, color=GREY, fontsize=9.5, linespacing=1.5)
    (HERE / "charts").mkdir(exist_ok=True)
    f.savefig(HERE / "charts" / (number + ".png"), dpi=150)
    plt.close(f)


def reversal(t):
    five = t.loc["USDJPY/new/close/5/fade"]
    interval = pd.read_csv(HERE / "precision.csv").query(
        'basis == "close" and h == 5 and era == "all" and metric == "excess"').iloc[0]
    f = canvas("USDJPY reversals look ordinary after five sessions",
               f"Excluding C33 dates   /   Five-session gap {100*five.edge:+.1f} pp   •   95% quarterly bootstrap interval "
               f"{100*interval.low:+.1f} to {100*interval.high:+.1f} pp   •   Shift p = {five.p:.3f}")
    a, b = [f.add_axes(pos) for pos in ([.075, .235, .40, .48], [.568, .235, .37, .48])]
    x = np.arange(4)
    d = t.loc[[f"USDJPY/new/close/{h}/fade" for h in HS]]
    for ax, col, base, label, ref in [(a, "rate", "matched", "Reversal frequency", .5),
                                      (b, "kept", "base_kept", "Share of day one still in the price", 1.)]:
        y, m = d[col].to_numpy(), d[base].to_numpy()
        ax.set_title(label, loc="left", color=NAVY)
        ax.axvspan(1.81, 2.19, color="#eef6f5", zorder=-1)
        ax.axhline(ref, c=GREY, lw=1, ls=":")
        ax.grid(axis="y", color=PALE)
        ax.plot(x, m, "o--", color=GREY, lw=1.8, ms=6, label="Ordinary days")
        ax.plot(x, y, "o-", color=TEAL, lw=2.8, ms=9, label="Release days")
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.set_xticks(x, [f"+{h}\nn={int(n)}" for h, n in zip(HS, d.n)])
        ax.set_xlim(-.28, 3.33)
        space = max(.04, (max(y.max(), m.max(), ref) - min(y.min(), m.min(), ref)) * .32)
        ax.set_ylim(min(y.min(), m.min(), ref)-space, max(y.max(), m.max(), ref)+space)
        for j, v in enumerate(y):
            ax.annotate(f"{v:.1%}", (j, v), xytext=(0, 12 if v >= m[j] else -19), ha="center",
                        textcoords="offset points", fontsize=10, weight="bold", color=TEAL)
    a.legend(frameon=False, ncol=2, loc="upper left", bbox_to_anchor=(0., -.15), fontsize=10, borderaxespad=0)
    save(f, "01_close", "A reversal is any opposite move from the first close to the stated horizon. It need not erase the whole first day.\n"
         "Retention divides the remaining signed move by the initial absolute move, both in prior normal days. Source  •  tests.csv, USDJPY/new/close.")


def markets(t):
    d = t.loc[[f"{m}/new/close/5/fade" for m in FOCUS]]
    f = canvas("How much of day one remains after five sessions?",
               "First local close after the release   /   Below 100% means partial giveback. Above 100% means the initial move extended.", 9)
    a = f.add_axes([.16, .15, .50, .595])
    levels = np.arange(len(d))[::-1]
    a.set_yticks(levels, FOCUS, fontsize=11)
    a.grid(axis="x", color=PALE)
    a.axvline(1., c=GREY, lw=1.2, ls=":")
    a.set_xlim(.60, 1.25)
    a.set_xticks(np.arange(.60, 1.21, .1))
    a.axhspan(levels[0]-.5, levels[0]+.5, color="#eef6f5", zorder=-1)
    a.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    for k, (label, col, mark, color) in enumerate([("2007–18", "early_kept", "o", NAVY), ("2019–26", "late_kept", "D", RED)]):
        a.scatter(d[col], levels + (.085 if not k else -.085), s=52, c=color, marker=mark, label=label, zorder=4)
    for y, (_, r) in zip(levels, d.iterrows()):
        a.plot([r.early_kept, r.late_kept], [y+.085, y-.085], lw=1.5, color="#adc2cd")
    a.set_ylim(-.6, len(d) - .35)
    a.legend(loc="lower left", bbox_to_anchor=(-.07, 1.015), frameon=False, ncol=2, borderaxespad=0)
    for left, col, name in ((1.13, "n", "Dates"), (1.35, "kept", "Pooled"), (1.56, "base_kept", "Ordinary")):
        a.text(left, 1.035, name, transform=a.transAxes, ha="right", color=GREY, weight="bold")
        for y, v in zip(levels, d[col]):
            a.text(left, y, str(int(v)) if col == "n" else f"{v:.0%}", transform=a.get_yaxis_transform(),
                   va="center", ha="right", color=TEAL if col == "kept" else NAVY, weight="bold" if col == "kept" else "normal")
    save(f, "02_markets", "One observation per release date within each market. Omitted points indicate no paired period. Different holidays and rolls change the samples.\n"
         "The two-year mark is a subsequent official observation. Source  •  tests.csv, new/close/5. Market clocks and costs are in markets.csv.")


def touch(t):
    keys = ["new"] + SIDES
    labels = ["Fresh dates"] + [LABEL[tag.rsplit("_", 1)[0]] + "  " + ("+" if tag.endswith("above") else "−") for tag in SIDES]
    f = canvas("USDJPY often revisits the pre-release level",
               "The two benchmarks imply similar odds. Monitoring starts at 17:00 New York. Individual sides include C33 dates and can overlap.", 9.2)
    for j, h in enumerate((5, 10)):
        d = t.loc[[f"USDJPY/{tag}/pre/{h}/touch" for tag in keys]]
        a = f.add_axes([.25 + j * .375, .15, .295, .575])
        y = np.arange(len(d))[::-1]
        a.set_title(f"Within {h} sessions", loc="left", color=NAVY)
        a.set_yticks(y, labels if j == 0 else [""] * len(d), fontsize=10)
        a.set_xticks(np.arange(.6, 1.01, .1))
        a.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        a.set_xlim(.55, 1.01)
        a.set_ylim(-.65, len(d)-.4)
        a.grid(axis="x", color=PALE)
        a.axhspan(y[0]-.5, y[0]+.5, color="#eff6f6", zorder=-1)
        for row in y[1::2]:
            a.axhline(row + .5, c=PALE, lw=.6)
        a.scatter(d.matched, y-.14, s=37, color=NAVY, label="Matched ordinary date", marker="s", zorder=4)
        a.scatter(d.walk, y+.14, s=44, color=RED, label="Random walk", marker="|", linewidths=2.3, zorder=4)
        a.scatter(d.rate, y, s=55, color=TEAL, label="Observed", marker="o", edgecolors="white", linewidth=.6, zorder=5)
        for yy, n in zip(y, d.n):
            a.text(1.035, yy, f"{int(n)}", transform=a.get_yaxis_transform(), va="center", fontsize=9, color=GREY)
        a.text(1.035, 1.035, "n", transform=a.transAxes, color=GREY, weight="bold")
        if j == 0:
            a.legend(loc="lower left", bbox_to_anchor=(-.025, 1.095), ncol=3, frameon=False, borderaxespad=0)
    save(f, "03_touch", "Plus and minus indicate above and below the survey. The walk uses each close’s distance from the pre-release mark and the prior 21-session scale.\n"
         "A session must contain the mark in its high-low range. These are historical frequencies. Source  •  tests.csv, USDJPY/pre, and paths.csv.gz.")


if __name__ == "__main__":
    data = ledger_table()
    reversal(data)
    markets(data)
    touch(data)
