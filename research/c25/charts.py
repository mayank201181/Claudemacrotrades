"""Render three figures from the frozen output tables. Requires Matplotlib."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
INK, MUTED, RULE = "#142C3B", "#526C79", "#D9E3E6"
BLUE, TEAL, RUST, FOG = "#225EA8", "#00796B", "#BE4F24", "#E5EEF1"
PAPER = "white"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "figure.facecolor": PAPER,
                     "axes.facecolor": PAPER, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.axisbelow": True,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.spines.bottom": False, "xtick.major.size": 0, "ytick.major.size": 0})


def canvas(number, title, subtitle, foot, bottom, size=(13.7, 8.2)):
    f = plt.figure(figsize=size)
    f.text(.045, .948, "C25    /    AFTER A BIG MOVE", fontsize=11, weight="bold", color=TEAL)
    f.text(.96, .948, f"26 DEC 2026      •      {number} / 3", fontsize=10, ha="right", color=MUTED)
    f.text(.043, .884, title, fontsize=23, weight="bold")
    f.text(.045, .834, subtitle, color=MUTED, fontsize=12)
    f.add_artist(Line2D([.045, .96], [.12, .12], color=RULE, lw=1., transform=f.transFigure))
    f.text(.045, .077, foot, color=INK, size=10)
    f.text(.045, .042, bottom, color=MUTED, size=9.5)
    return f


def marker(label, colour, shape="o", fill=True, size=8):
    return Line2D([], [], color=colour, marker=shape, markersize=size, label=label,
                  markerfacecolor=colour if fill else PAPER, markeredgewidth=1.7, linestyle="none")


def key(f, handles):
    f.legend(handles=handles, ncol=len(handles), loc="center left", fontsize=10.5,
             bbox_to_anchor=(.038, .777), frameon=False, columnspacing=2.8, handletextpad=.7)


def save(f, name):
    f.savefig(BASE / name, dpi=160, bbox_inches=None, metadata={"Software": "C25"})
    plt.close(f)


def direction():
    d = pd.read_csv(BASE / "directions.csv.gz")
    keys = ["All/both/all"] + ["All/" + side + "/" + band
                               for side in ["up", "down"] for band in ["2-3", "3-4", "4+"]]
    labels = ["All shocks", "Up   2–3", "Up   3–4", "Up   4+", "Down   2–3", "Down   3–4", "Down   4+"]
    f = canvas(1, "Five sessions after the shock",
               "Signed mean in normal days. A positive number means the move continued. The shaded interval is the round-trip hurdle.",
               "Counts refer to close-entry dates. The open entry excludes the initial gap. The matched sample can be smaller.",
               "Source   C25 directions.csv.gz   /   Requested markets with native observations. Fixings and sparse FX are separate.")
    key(f, [marker("Big day, close", BLUE), marker("Big day, next open", RUST, "s"),
            marker("Matched days, close", INK, "D", False, 6), Patch(color=FOG, label="Round-trip cost at the close")])
    parts = []
    for p in ("2000-18", "2019-26"):
        x = d.loc[(d.period == p) & (d.h == 5)]
        parts.append([x.loc[x.entry.eq(k)].set_index("cell").reindex(keys) for k in ("close", "open")])
    lim = max(.18, np.nanmax([np.nanmax(np.abs(k[["mean","cost","ordinary_mean"]].values))
                              for pair in parts for k in pair]) * 1.18)
    y = np.arange(len(keys))
    for i, (c, o) in enumerate(parts):
        ax = f.add_axes([.144+i*.432, .22, .362, .455])
        ax.set_title(["Through 2018", "2019–26"][i], size=14, weight="bold", loc="left", pad=18)
        ax.set_xlim(-lim, lim)
        ax.grid(axis="x", lw=.7, color=RULE)
        ax.axvline(0., color=MUTED, lw=1.)
        for z in (.5, 3.5):
            ax.axhline(z, color=RULE, lw=.8)
        ax.barh(y, 2*c.cost, left=-c.cost, height=.72, color=FOG, zorder=0)
        ax.scatter(c["mean"], y-.14, color=BLUE, s=62, zorder=4)
        ax.scatter(o["mean"], y+.14, color=RUST, s=46, marker="s", zorder=4)
        ax.scatter(c.ordinary_mean, y-.14, marker="D", facecolors="white", edgecolors=INK,
                   linewidths=1.2, s=29, zorder=5)
        ax.set_yticks(y, labels if i == 0 else [""]*len(y))
        ax.set_ylim(len(y)-.48, -.52)
        ax.tick_params(axis="y", pad=14)
        ax.locator_params(axis="x", nbins=6)
        ax.set_xlabel("Fade                         N                         Continue", fontsize=10, labelpad=8)
        ax.text(1.055, 1.045, "Dates", transform=ax.transAxes, ha="center", size=9, color=MUTED)
        for k, n in enumerate(c.dates):
            ax.text(1.055, k, f"{n:,.0f}", transform=ax.get_yaxis_transform(), ha="center", va="center",
                    size=9.5, color=MUTED)
    save(f, "01-direction.png")


def path():
    d = pd.read_csv(BASE / "paths.csv.gz")
    x = d.loc[d.entry.eq("close") & d.period.eq("all")].set_index("cell")
    keys = ["All/" + side + "/" + band for side in ["up", "down"] for band in ["2-3", "3-4", "4+"]]
    labels = ["Up   2–3", "Up   3–4", "Up   4+", "Down   2–3", "Down   3–4", "Down   4+"]
    t = x.reindex(keys)
    f = canvas(2, "Which levels traded within ten sessions?",
               "From the big close. One full retrace reaches the previous close. One more day means one pre-shock normal move.",
               "Walk comparisons use the same barriers. The second walk uses the volatility realised afterwards and cannot be known at entry.",
               "Source   C25 paths.csv.gz   /   Through 25 Dec 2026. Complete daily bars only. Percentages are date weighted.")
    key(f, [marker("Observed range", TEAL), marker("Walk at prior volatility", RUST, "D", False),
            marker("Walk at subsequent volatility", BLUE, "|", True, 14)])
    y = np.arange(len(t))
    for i, name in enumerate(["full", "half", "one"]):
        ax = f.add_axes([.143+i*.284, .217, .239, .455])
        ax.set_title(["Full retrace", "Half retrace", "One more day"][i], size=14, loc="left",
                     weight="bold", pad=17)
        ax.set_yticks(y, labels if not i else [""]*len(y))
        ax.tick_params(axis="y", pad=12)
        ax.set_xlim(0, 1.02)
        ax.set_xticks([0, .25, .5, .75, 1.])
        ax.xaxis.set_major_formatter(PercentFormatter(1., decimals=0))
        ax.set_ylim(len(y)-.45, -.55)
        ax.axhline(2.5, lw=1, color=RULE)
        ax.grid(axis="x", lw=.7, color=RULE)
        ax.hlines(y, t["rw_"+name], t[name], color=MUTED, lw=1.)
        ax.scatter(t["rw_"+name], y, s=52, facecolor=PAPER, edgecolor=RUST, lw=1.6, marker="D", zorder=3)
        ax.scatter(t["rvwalk_"+name], y, s=200, color=BLUE, marker="|", lw=2., zorder=4)
        ax.scatter(t[name], y, s=56, color=TEAL, zorder=5)
        for k, z in enumerate(t[name]):
            ax.text(z, k-.225, f"{z:.1%}", size=9.5, color=TEAL, va="center", ha="center",
                    bbox=dict(facecolor=PAPER, alpha=.95, edgecolor="none", pad=.5))
        ax.tick_params(axis="x", labelsize=10, pad=10)
    save(f, "02-touches.png")


def volatility():
    d = pd.read_csv(BASE / "volatility.csv.gz")
    keys = ["SPX", "NDX", "RUT", "EUR", "GOLD", "SILVER", "WTI", "BOVESPA", "US5", "US10", "US30"]
    labels = ["SPX  /  VIX", "NDX  /  VXN", "RUT  /  RVX", "EURUSD  /  EVZ", "Gold  /  GVZ",
              "Silver  /  VXSLV", "WTI  /  OVX", "Bovespa  /  VXEWZ", "US 5y  /  MOVE", "US 10y  /  MOVE", "US 30y  /  MOVE"]
    focus = d.loc[d.h.eq(21) & d.entry.eq("close")]
    early, late = [focus.loc[focus.period.eq(p)].set_index("cell").reindex([k + "/both/all" for k in keys])
                   for p in ("2000-18", "2019-26")]
    f = canvas(3, "The hurdle for volatility after the move",
               "Mean of each event’s 21-session realised volatility divided by its benchmark. A reading of 1.0 means equality.",
               "The prior and implied samples can differ. MOVE is a basket. EVZ, GVZ, VXSLV, OVX and VXEWZ use ETFs. Marks can follow the close.",
               "Source   C25 volatility.csv.gz   /   Gross volatility comparisons. Option returns also depend on tenor, skew, hedging and costs.",
               size=(14.1, 9.0))
    key(f, [marker("Through 2018", BLUE), marker("2019–26", RUST, "s"),
            Line2D([], [], label="Equal to benchmark", color=TEAL, lw=1.6)])
    y = np.arange(len(keys))
    for i, field in enumerate(("ratio", "iv_ratio")):
        ax = f.add_axes([.193+.396*i, .202, .332, .49])
        a, b = early[field].to_numpy(), late[field].to_numpy()
        ax.set_title(["Versus prior 21 sessions", "Versus same-day implied"][i],
                     fontsize=13.5, weight="bold", loc="left", pad=12)
        left = min(np.nanmin([a,b])-.08, .85)
        right = max(np.nanmax([a,b])+.1, 1.15)
        ax.set_xlim(max(0., left), right)
        ax.grid(axis="x", lw=.7, color=RULE)
        ax.axvline(1, color=TEAL, lw=1.4)
        for q in (2.5, 7.5):
            ax.axhline(q, color=RULE, lw=.85)
        ax.hlines(y, a, b, lw=1.3, color=MUTED)
        ax.scatter(a, y, s=50, color=BLUE, zorder=4)
        ax.scatter(b, y, s=42, marker="s", color=RUST, zorder=5)
        ax.set_ylim(len(y)-.5, -.5)
        ax.set_yticks(y, labels if i == 0 else [""]*len(y))
        ax.tick_params(axis="y", pad=16)
        ax.tick_params(axis="x", labelsize=10, pad=8)
        ax.locator_params(axis="x", nbins=6)
        ax.text(1.065, 1.033, "Later", transform=ax.transAxes, color=MUTED, size=9, ha="center")
        for k, z in enumerate(b):
            ax.text(1.065, k, f"{z:.2f}×" if np.isfinite(z) else "—", transform=ax.get_yaxis_transform(),
                    color=RUST, ha="center", size=10, va="center")
    save(f, "03-volatility.png")


if __name__ == "__main__":
    direction()
    path()
    volatility()
