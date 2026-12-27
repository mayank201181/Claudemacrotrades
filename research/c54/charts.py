"""Figures from the pre-specified tables, never a ranking of winning cells."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import colors
from matplotlib.lines import Line2D

from .design import HORIZONS, OUT

INK = "#142F44"
PALE = "#DBE3E9"
GREY = "#526878"
TEAL = "#056858"
GOLD = "#B75026"
LIGHT = "#F1F6F8"


def point(v):
    return f"{v:+.0f}" if np.isfinite(v) else "–"


def windows(t):
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.4), sharex=True, sharey=True)
    fig.subplots_adjust(
        top=0.773, bottom=0.193, left=0.076, right=0.965, wspace=0.12, hspace=0.36
    )
    fig.text(
        0.055,
        0.942,
        "01     /     ASIA FX     •     2005–2026",
        color=TEAL,
        fontsize=11,
        weight="bold",
    )
    fig.text(
        0.055,
        0.885,
        "The first close and the next three horizons",
        color=INK,
        fontsize=25,
        weight="bold",
    )
    fig.text(
        0.055,
        0.839,
        "Mean net basis points per event date. Positive means the currency moved as the rule intended.",
        color=GREY,
        fontsize=14,
    )
    for row, leg in enumerate(["usd", "basket"]):
        for col, group in enumerate(["against", "with"]):
            ax = axes[row, col]
            title = (
                ("Against" if col == 0 else "With")
                + " the trend   /   "
                + ("USD pair" if row == 0 else "relative to Asia")
            )
            ax.set_title(
                title, loc="left", pad=13, fontsize=13, weight="bold", color=INK
            )
            a = t.loc[[f"ny17.pool.{group}.{leg}_{h}" for h in HORIZONS]]
            for i, (name, color, marker, off, fill) in enumerate(
                [
                    ("early_net", TEAL, "o", -0.24, True),
                    ("late_net", GOLD, "o", -0.085, True),
                    ("net", INK, "D", 0.085, True),
                    ("control_net", INK, "D", 0.24, False),
                ]
            ):
                y = a[name].to_numpy()
                x = np.arange(4) + off
                ax.vlines(x, 0, y, lw=1.5, color=color, alpha=0.38)
                ax.scatter(
                    x,
                    y,
                    s=50 if i < 2 else 48,
                    marker=marker,
                    facecolors=color if fill else "white",
                    edgecolors=color,
                    linewidths=1.6,
                    zorder=4,
                )
            ax.axhline(0, lw=1.2, color=INK)
            ax.grid(axis="y", color=PALE, lw=0.75)
            ax.set_axisbelow(True)
            ax.spines[:].set_visible(False)
            ax.tick_params(length=0, colors=GREY, labelsize=10, pad=5, labelbottom=True)
            ax.set_xticks(range(4), ["News", "Next 5", "Next 20", "Next 60"])
            ax.set_xlim(-0.49, 3.49)
            for j, v in enumerate(a.n):
                ax.text(
                    j,
                    -0.19,
                    f"n = {int(v)}",
                    ha="center",
                    transform=ax.get_xaxis_transform(),
                    fontsize=9,
                    color=GREY,
                )
    symbols = [
        Line2D(
            [0],
            [0],
            ls="",
            marker=m,
            ms=8,
            mec=c,
            mew=1.5,
            mfc=c if f else "white",
            label=s,
        )
        for c, m, f, s in [
            (TEAL, "o", 1, "Through 2018"),
            (GOLD, "o", 1, "2019–26"),
            (INK, "D", 1, "All dates"),
            (INK, "D", 0, "Matched controls"),
        ]
    ]
    fig.legend(
        handles=symbols,
        ncol=4,
        loc="lower left",
        bbox_to_anchor=(0.055, 0.066),
        fontsize=11,
        frameon=False,
        labelcolor=INK,
        handletextpad=0.45,
        columnspacing=2,
    )
    fig.text(
        0.055,
        0.039,
        "17:00 New York  •  Next windows start at the news close. Controls use available prior matches. Counts are all-period dates.",
        fontsize=10.5,
        color=GREY,
    )
    fig.savefig(OUT / "windows.png", dpi=168, facecolor="white")
    plt.close(fig)


def families(t, f):
    fields = [
        ("all", "All signed rules", "all"),
        ("type_cost", "Lock-ups and costs", "cost"),
        ("type_conversion", "Conversion and retention", "conversion"),
        ("exporter", "    Exporter subset", "exporter"),
        ("type_window", "Windows and swaps", "window"),
        ("pension_hedge", "Pension hedges", "pension_hedge"),
        ("positions", "Position limits", "positions"),
        ("other_limits", "Other limits and quotas", "other_limits"),
    ]
    columns = [
        "News",
        "Next 5",
        "Next 20",
        "Next 60",
        "20-day\nexcess",
        "20-day\nturns",
        "Second\nstep",
    ]
    fig, ax = plt.subplots(figsize=(14.6, 8.3))
    fig.subplots_adjust(left=0.24, right=0.974, bottom=0.20, top=0.735)
    fig.text(
        0.046,
        0.938,
        "02     /     ASIA FX     •     2005–2026",
        color=TEAL,
        fontsize=11,
        weight="bold",
    )
    fig.text(
        0.046,
        0.876,
        "Which measures held, and when did officials return?",
        color=INK,
        fontsize=23,
        weight="bold",
    )
    fig.text(
        0.046,
        0.817,
        "Net USD-pair response in the intended direction, in basis points. Small figures count dates.",
        color=GREY,
        fontsize=13.5,
    )
    ax.set_xlim(-0.5, len(columns) - 0.5)
    ax.set_ylim(len(fields) - 0.5, -0.5)
    ax.set_axis_off()
    for i, c in enumerate(columns):
        ax.text(
            i, -0.70, c, ha="center", va="bottom", color=INK, fontsize=11, weight="bold"
        )
    for j, (k, title, fam) in enumerate(fields):
        ax.text(
            -0.61,
            j,
            title,
            ha="right",
            va="center",
            color=INK,
            fontsize=12.2,
            weight="bold" if j == 0 else "normal",
        )
        key = "ny17.pool." + k

        def get(test, field):
            return t.at[test, field] if test in t.index else np.nan

        vals = [
            (get(key + ".usd_" + str(h), "net"), get(key + ".usd_" + str(h), "n"))
            for h in HORIZONS
        ]
        vals.append((get(key + ".usd_20", "excess"), get(key + ".usd_20", "matched_n")))
        against = (
            "ny17.pool." + ("against" if k == "all" else k + "_against") + ".usd_20"
        )
        vals.append((get(against, "turn_pct"), get(against, "class_n")))
        vals.append(
            (f.at[fam, "next_tool_pct"], f.at[fam, "n"])
            if fam in f.index
            else (np.nan, 0)
        )
        for i, (val, n) in enumerate(vals):
            num = point(val)
            background = LIGHT
            txt = INK
            if np.isfinite(val) and i < 5:
                alpha = min(abs(val) / 125, 0.95)
                bg = colors.to_rgb(TEAL if val >= 0 else GOLD)
                background = tuple((1 - alpha) * 0.975 + alpha * v for v in bg)
                if alpha > 0.68:
                    txt = "white"
            if np.isfinite(val) and i >= 5:
                num = f"{val:.0f}%"
            ax.add_patch(
                plt.Rectangle(
                    (i - 0.486, j - 0.477), 0.972, 0.954, fc=background, ec="none"
                )
            )
            ax.text(
                i,
                j - 0.12,
                num,
                ha="center",
                va="center",
                color=txt,
                fontsize=14,
                weight="bold",
            )
            ax.text(
                i,
                j + 0.23,
                "n = " + str(int(n)) if n > 0 else "no dates",
                ha="center",
                va="center",
                color=GREY if txt == INK else "white",
                fontsize=9,
            )
    fig.text(
        0.046,
        0.119,
        "Teal favours the rule. Orange goes against it. Excess is relative to matched days. A turn reverses the prior trend by at least one normal day.",
        fontsize=10.8,
        color=GREY,
    )
    fig.text(
        0.046,
        0.080,
        "Turn rates use opposing rules only. Second steps count another use of the same tool within 60 sessions, including reversals, even without a price.",
        fontsize=10.8,
        color=GREY,
    )
    fig.text(
        0.046,
        0.042,
        "17:00 New York, through 24 Dec 2026  •  Fewer than ten dates are descriptive. The exporter row overlaps the conversion row.",
        fontsize=10.6,
        color=GREY,
    )
    fig.savefig(OUT / "types.png", dpi=168, facecolor="white")
    plt.close(fig)


def charts():
    t = pd.read_csv(OUT / "tests.csv").set_index("test")
    f = pd.read_csv(OUT / "followups.csv")
    f = f[f.period.eq("all")].set_index("family")
    windows(t)
    families(t, f)


if __name__ == "__main__":
    charts()
