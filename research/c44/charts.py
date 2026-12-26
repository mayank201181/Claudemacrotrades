"""Render the three registered displays from distributed tables only."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd

INK = "#102B3C"
MUTED = "#4F6470"
TEAL = "#04776B"
RED = "#BD4C28"
LIGHT = "#DBE3E6"
PAPER = "#FAFAF7"

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.labelcolor": MUTED, "axes.edgecolor": LIGHT,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.facecolor": PAPER, "figure.facecolor": PAPER})


def canvas(title, sub, tag, foot):
    f = plt.figure(figsize=(13.6, 8.2))
    f.text(.055, .946, "C44     /     ENERGY CURVES                                          "+tag,
           weight="bold", color=TEAL, fontsize=11)
    f.text(.055, .877, title, fontsize=22, weight="bold")
    f.text(.055, .83, sub, fontsize=11.5, color=MUTED)
    f.text(.055, .062, foot, color=MUTED, fontsize=9.5, linespacing=1.5)
    return f


def save(f, path):
    f.savefig(path, dpi=160, facecolor=PAPER, metadata={"Software": "Matplotlib, C44"})
    plt.close(f)


def inventory(path):
    base = pd.read_csv(path/"kink.csv")
    names = [("crude", "WTI", "US crude → WTI"), ("cushing", "WTI", "Cushing → WTI"),
             ("gas", "NG", "US gas → Henry Hub"), ("gasoline", "RB", "Gasoline → RBOB"),
             ("distillate", "HO", "Distillate → NY Harbor"), ("eu", "TTF", "EU storage → TTF")]
    f = canvas("How much does a stock surprise move the prompt spread?",
               "Median first-day change in M1 less M2 per unit of seasonal surprise, both in normal moves",
               "01     /     INVENTORY",
               "A positive bar means the spread firmed on a tighter report or weakened on a looser one. Numbers below bars count dates.\n"
               "Gross response on reports at least one usual error from season. No cost deduction. EIA, GIE and contract archives through 24 Dec 2026.")
    grid = f.add_gridspec(2, 3, left=.069, right=.966, bottom=.202, top=.733, wspace=.30, hspace=.86)
    rows = base[(base.period == "all") & (base.shock == "both") & base.target.str.endswith("_1_2")]
    bound = max(.05, rows.response_per_unit.abs().max()*1.16)
    for i, (label, root, title) in enumerate(names):
        a = f.add_subplot(grid[i//3, i % 3])
        t = rows[(rows.inventory == label) & (rows.target == root+"_1_2")].sort_values("lo")
        v = t.response_per_unit.to_numpy()
        a.set_title(title, loc="left", weight="bold", fontsize=12, pad=11)
        a.axhline(0, color=MUTED, lw=.8)
        a.bar(np.arange(6), v, color=np.where(v >= 0, TEAL, RED), width=.68, zorder=2)
        a.set_ylim(-bound, bound)
        a.yaxis.set_major_locator(mt.MaxNLocator(4, symmetric=True))
        a.grid(axis="y", color=LIGHT, lw=.8, zorder=0)
        a.set_xticks(np.arange(6), ["0–10", "10–25", "25–50", "50–75", "75–90", "90–100"], fontsize=8.5)
        a.tick_params(length=0, pad=6)
        for j, n in enumerate(t.n):
            a.text(j, -.26, str(n), transform=a.get_xaxis_transform(), color=INK, ha="center",
                   va="center", fontsize=9, weight="bold")
    f.text(.5, .124, "Stock percentile before publication relative to the same season in the prior five years",
           ha="center", color=MUTED, fontsize=10)
    save(f, path/"01_inventory.png")


def shocks(path):
    a = pd.read_csv(path/"paired_shocks.csv")
    a = a[(a.period == "all") & (a.shock == "disruption")]
    pairs = [("WTI_1_2", "WTI   1–2"), ("WTI_1_6", "WTI   1–6"), ("WTI_1_12", "WTI   1–12"),
             ("BRENT_1_2", "Brent   1–2"), ("BRENT_1_6", "Brent   1–6"),
             ("BRENT_1_12", "Brent   1–12"), ("RB_WTI", "Gasoline crack"), ("HO_WTI", "Diesel crack")]
    f = canvas("Which initial moves were still there after a disruption?",
               "Share of dates still on the same side of the pre-news close, on identical event samples",
               "02     /     SUPPLY",
               "Both first moves had to clear estimated round-trip costs. Percentages track direction and can hide substantial giveback.\n"
               "Each crack is paired with WTI. Counts are dates, with fewer than ten shown for context only. C33 news and contract archives through 24 Dec 2026.")
    f.text(.21, .763, "●    Spread or crack", color=TEAL, weight="bold")
    f.text(.365, .763, "◆    Outright crude", color=RED, weight="bold")
    for j, h in enumerate([5, 20]):
        ax = f.add_axes([.21+j*.406, .20, .305, .485])
        ax.set_title(f"{h} sessions later", loc="left", weight="bold", fontsize=13)
        ax.text(1.053, 1.025, "Dates", transform=ax.transAxes, color=MUTED, fontsize=10)
        ax.set_xlim(-2, 102)
        ax.set_ylim(7.6, -.6)
        ax.grid(axis="x", color=LIGHT, lw=.8)
        ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.set_yticks(range(len(pairs)), [p[1] for p in pairs] if not j else [""]*len(pairs))
        ax.tick_params(length=0, pad=9)
        for i, (k, _) in enumerate(pairs):
            x = a[(a.target == k) & (a.h == h)]
            n = int(x.iloc[0].n) if len(x) else 0
            ax.text(111, i, str(n), ha="center", va="center", color=MUTED)
            if not n:
                continue
            spread, oil = 100*x.iloc[0][["held", "oil_held"]].to_numpy(float)/n
            ax.plot([spread, oil], [i-.06, i+.06], color=LIGHT, lw=3, zorder=2)
            ax.scatter(oil, i+.06, s=48, marker="D", color=RED, edgecolor=PAPER, zorder=3)
            ax.scatter(spread, i-.06, s=70, color=TEAL, edgecolor=PAPER, zorder=4)
    save(f, path/"02_shocks.png")


def macro(path):
    t = pd.read_csv(path/"tests.csv")
    t = t[t.family.eq("macro") & t.horizon.eq(0)]
    f = canvas("Do short yields and inflation compensation move together?",
               "Median change on a two-normal-day energy rise, by the prior 63-session average US 5-year breakeven",
               "03     /     MACRO",
               "Gross co-moves in bp. Estimated round trips are 1.25 bp for 2y and 2 bp for each breakeven. Parentheses count dates.\n"
               "Timing cannot establish causality. US Treasury nominal and real par yields, energy futures, 2003 through 24 Dec 2026. Adjusted probabilities in tests.csv.")
    f.text(.21, .755, "●    Below 2%", color=TEAL, weight="bold")
    f.text(.34, .755, "◆    At or above 2%", color=RED, weight="bold")
    columns = (("US2", "2y Treasury"), ("BE5", "5y breakeven"), ("BE10", "10y breakeven"))
    sizes = t[t.signal.str.endswith(("_below", "_above"))]["median"].abs()
    bound = max(2., np.ceil(sizes.max()*1.6))
    for col, (target, title) in enumerate(columns):
        ax = f.add_axes([.172+.274*col, .21, .229, .46])
        ax.set_title(title, weight="bold", fontsize=13, pad=15)
        ax.set_xlim(-bound, bound)
        ax.set_ylim(3.55, -.55)
        ax.axvline(0, color=MUTED, lw=1)
        ax.set_yticks(range(4), ["WTI", "Brent", "Henry Hub", "Dutch TTF"] if col == 0 else [""]*4)
        ax.tick_params(length=0, pad=9)
        ax.grid(axis="x", color=LIGHT)
        ax.xaxis.set_major_locator(mt.MaxNLocator(5, integer=True))
        for j, src in enumerate(("WTI", "BRENT", "NG", "TTF")):
            for cond, delta, color, marker in (("below", -.145, TEAL, "o"), ("above", .145, RED, "D")):
                row = t[t.target.eq(target) & t.signal.eq(src+"_"+cond)].iloc[0]
                v = row["median"]
                if row.n:
                    ax.scatter(v, j+delta, color=color, marker=marker, s=50, zorder=3)
                offset = -.07*bound if v > .25*bound else .07*bound
                xx = (v if row.n else 0)+offset
                ax.text(xx, j+delta, f"{v:+.1f}  ({row.n})" if row.n else "–",
                        ha="right" if offset < 0 else "left", va="center", color=color, fontsize=9.5)
    save(f, path/"03_macro.png")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    target = p.parse_args().folder
    for draw in (inventory, shocks, macro):
        draw(target)
