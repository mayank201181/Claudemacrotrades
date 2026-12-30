"""Three exhibits from committed summary tables. No selection or model fitting."""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

from capture import HERE, WORK

os.environ.setdefault("MPLCONFIGDIR", str(WORK / "mpl"))
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle

INK, GREY, PALE = "#122c42", "#486074", "#e4ebee"
TEAL, ORANGE, RED, BLUE = "#007a70", "#ad540b", "#a33338", "#406bb2"
PRE, POST = "through_2018", "2019_2026"
NAMES = {
    "NKVI": "Nikkei VI",
    "VKOSPI": "VKOSPI",
    "VHSI": "VHSI",
    "INDIAVIX": "India VIX",
    "AVIX": "A-VIX",
    "VIXTWN": "VIXTWN",
    "iVX": "SSE iVX",
    "QVIX50": "50 ETF QVIX",
    "VIX": "VIX",
    "VXN": "VXN",
    "VSTOXX": "VSTOXX",
}
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 12,
        "text.color": INK,
        "axes.labelcolor": GREY,
        "xtick.color": GREY,
        "ytick.color": INK,
    }
)


def read(name):
    return pd.read_csv(HERE / (name + ".csv"))


def label(f, x, y, msg, size=12, color=INK, weight="normal", align="left"):
    f.text(x, y, msg, fontsize=size, color=color, weight=weight, ha=align, va="center")


def line(f, x, x2, y, color=PALE, width=0.001):
    f.add_artist(Rectangle((x, y), x2 - x, width, color=color, linewidth=0, transform=f.transFigure))


def canvas(no, title, sub):
    f = plt.figure(figsize=(14, 8.5), facecolor="white")
    label(
        f,
        0.045,
        0.951,
        f"C43    /    ASIAN INDEX VOLATILITY                                      {no}   OF   03",
        10,
        TEAL,
        "bold",
    )
    label(f, 0.954, 0.951, "DATA THROUGH 25 DEC 2026", 10, GREY, "bold", "right")
    label(f, 0.045, 0.885, title, 24, INK, "bold")
    label(f, 0.045, 0.832, sub, 12, GREY)
    return f


def finish(f, name, foot, src):
    line(f, 0.045, 0.955, 0.111)
    label(f, 0.045, 0.079, foot, 10.4, INK)
    label(f, 0.045, 0.041, src, 9.5, GREY)
    f.savefig(HERE / (name + ".png"), dpi=165, facecolor="white", metadata={"Software": "C43"})
    plt.close(f)


def gaps():
    a = read("premium").set_index(["sample", "index", "period"])
    b = read("shocks").set_index(["index", "period"])
    f = canvas(
        "01",
        "Where implied volatility fell short",
        "Implied less the next 21 sessions’ realised volatility, in annualised points. Red means realised exceeded implied.",
    )
    x = [0.227, 0.310, 0.393, 0.476, 0.57, 0.667, 0.75, 0.833, 0.916]
    hints = ["To 2018", "2019–26", "Joint", "2026", "Worst", "Aug 2015", "Mar 2020", "Aug 2024", "Jan 2026"]
    for i, title in enumerate(hints):
        label(f, x[i], 0.718, title, 10.6, INK, "bold", "center")
    for l, r, s in [
        (0.188, 0.515, "MEDIAN GAP BY START DATE"),
        (0.531, 0.609, "MONTH"),
        (0.628, 0.955, "LAST CLOSE BEFORE THE MONTH"),
    ]:
        label(f, (l + r) / 2, 0.769, s, 9.3, GREY, "bold", "center")
        line(f, l, r, 0.747, GREY)
    for i, key in enumerate(NAMES):
        y = 0.668 - i * 0.047 - 0.014 * (i >= 8)
        if i == 8:
            line(f, 0.045, 0.955, y + 0.030)
        label(f, 0.045, y, NAMES[key], 12.5, INK, "bold" if i < 8 else "normal")
        series = [a.loc[("own", key, g), "median_gap"] for g in (PRE, POST)]
        series += [
            a.loc[("joint9", key, "all"), "median_gap"] if ("joint9", key, "all") in a.index else np.nan
        ]
        series += [b.loc[(key, "2026"), "median_gap"], a.loc[("own", key, "all"), "worst_month_gap"]]
        series += [b.loc[(key, g), "before_gap"] for g in ("2015-08", "2020-03", "2024-08", "2026-01")]
        for j, v in enumerate(series):
            strength = min(1.0, np.sqrt(abs(v) / 12)) if np.isfinite(v) else 0.0
            tone = np.array(to_rgb(TEAL if v > 0 else RED))
            fill = (
                (1 - strength) * np.array([0.975, 0.98, 0.98]) + strength * tone
                if np.isfinite(v)
                else np.array(to_rgb("#f0f3f5"))
            )
            f.add_artist(
                Rectangle(
                    (x[j] - 0.039, y - 0.0205),
                    0.078,
                    0.041,
                    color=fill,
                    linewidth=0,
                    transform=f.transFigure,
                )
            )
            text = f"{v:+.1f}" if np.isfinite(v) else "—"
            label(f, x[j], y, text, 11.4, "white" if strength > 0.71 else INK, "bold", "center")
    finish(
        f,
        "premium",
        "Joint uses common dates for nine indices. Worst is the lowest monthly median with at least ten starts. A dash means unavailable.",
        "Sources include Nikkei, BIS, KRX, TAIFEX, Cboe, STOXX and public archives in sources.csv. Index gaps exclude trading costs.",
    )


def paired():
    f = canvas(
        "02",
        "What followed a rise in both spot and implied?",
        "The first column measures frequency. The other three compare the next 21 sessions with prior matched up days.",
    )
    label(f, 0.048, 0.760, "●   Through 2018", 11, BLUE, "bold")
    label(f, 0.214, 0.760, "◆   2019–26", 11, TEAL, "bold")
    label(
        f,
        0.952,
        0.760,
        "A positive number means a larger outcome after a joint rise.",
        10.5,
        GREY,
        align="right",
    )
    a = read("spot_vol")
    b = read("periods").set_index(["test", "period"])
    markets = [
        ("KOSPI", "KOSPI"),
        ("VIXTWN", "TAIEX"),
        ("NKVI", "Nikkei 225"),
        ("VIX", "S&P 500"),
        ("VKOSPI", "KOSPI 200"),
    ]
    for j, (name, var, multiplier) in enumerate(
        [
            ("On up days (%)", "share_up", 100),
            ("Cash return (%)", "ret21", 1),
            ("IV change (pts)", "div21", 1),
            ("Big fall (pp)", "big_fall21", 100),
        ]
    ):
        p = 0.185 + j * 0.201
        ax = f.add_axes([p, 0.202, 0.161, 0.447])
        vals = []
        for key, _ in markets:
            pair = []
            for era in (PRE, POST):
                if j == 0:
                    rec = a[(a["index"] == key) & (a.period == era) & (a.h == 21) & (a.state == "co_up")]
                    v = rec.share_up.iloc[0]
                else:
                    v = b.loc[("T3.warn_" + var + "." + key, era), "matched_effect"]
                pair.append(v * multiplier)
            vals.append(pair)
        vals = np.array(vals)
        label(f, p + 0.0805, 0.693, name, 12.5, INK, "bold", "center")
        y = np.arange(len(markets))
        lim = np.nanmax(abs(vals)) * 1.18
        for num, v in enumerate(vals):
            ax.plot(v, [num, num], color="#b9c6cb", lw=2, zorder=1)
            ax.axhline(num, color=PALE, linewidth=0.8, zorder=0)
        if j:
            ax.axvline(0, color=GREY, lw=0.95, ls="--", zorder=0)
        ax.scatter(vals[:, 0], y, color=BLUE, marker="o", s=95, zorder=2, edgecolors="white")
        ax.scatter(vals[:, 1], y, color=TEAL, marker="D", s=80, zorder=3, edgecolors="white")
        ax.set_xlim(-lim if j else 0, lim)
        ax.set_ylim(len(markets) - 0.5, -0.5)
        ax.set_yticks(y, [n for k, n in markets] if j == 0 else [])
        ax.tick_params(axis="y", length=0, pad=19, labelsize=12)
        ax.tick_params(axis="x", length=0, pad=8, labelsize=10.5)
        ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(5))
        for s in ax.spines:
            ax.spines[s].set_visible(False)
    finish(
        f,
        "spot_vol",
        "Big fall means at least one day with z ≤ −2. The last column shows changes in percentage points. Cash returns are gross.",
        "C43 spot_vol.csv and periods.csv, with underlying round trips alongside outcomes. A joint rise cannot identify option order flow.",
    )


def legs():
    t = read("relative")
    a = t.loc[t.period.eq("all")].set_index(["index", "tail"])
    f = canvas(
        "03",
        "Which leg closed the gap with VIX?",
        "Mean contributions over 21 local sessions. Positive points close the initial spread, negative points widen it.",
    )
    label(f, 0.045, 0.762, "■   Local IV", 11.3, TEAL, "bold")
    label(f, 0.154, 0.762, "■   VIX", 11.3, ORANGE, "bold")
    label(f, 0.950, 0.762, "Halfway to the starting three-year median", 11, GREY, align="right")
    line(f, 0.607, 0.955, 0.733, GREY)
    for x, msg in [
        (0.045, "Entry"),
        (0.214, "Paths / N"),
        (0.413, "Contribution (pts)"),
        (0.651, "Hit (%)"),
        (0.757, "Sessions"),
        (0.89, "Adverse P90"),
    ]:
        label(f, x, 0.697, msg, 10.7, INK, "bold", "left" if x == 0.045 else "center")
    entries = [(k, tail) for tail in ("wide", "cheap") for k in ("NKVI", "VKOSPI", "VHSI", "INDIAVIX")]
    limit = np.nanmax(np.abs(a[["local_mean", "us_mean"]].to_numpy())) * 1.38
    for i, entry in enumerate(entries):
        row = a.loc[entry]
        y = 0.637 - i * 0.0605 - 0.035 * (i >= 4)
        if i == 4:
            line(f, 0.045, 0.955, y + 0.049)
        label(f, 0.045, y, NAMES[entry[0]] + (" high" if entry[1] == "wide" else " low"), 11.5)
        label(f, 0.214, y, f"{int(row.paths)} / {int(row.n)}", 10.8, GREY, align="center")
        line(f, 0.264, 0.562, y)
        f.add_artist(Rectangle((0.412, y - 0.025), 0.001, 0.050, color=GREY, lw=0, transform=f.transFigure))
        for h, field, c in [(0.011, "local_mean", TEAL), (-0.011, "us_mean", ORANGE)]:
            v = row[field]
            pos = 0.413 + 0.149 * v / limit
            line(f, min(0.413, pos), max(0.413, pos), y + h - 0.006, c, 0.012)
            label(
                f,
                pos + (0.004 if v >= 0 else -0.004),
                y + h,
                f"{v:+.1f}",
                9.5,
                c,
                "bold",
                "left" if v >= 0 else "right",
            )
        for x, v in [
            (0.651, row.half_hit * 100),
            (0.757, row.half_hit_median_days),
            (0.89, row.half_adverse_p90),
        ]:
            label(f, x, y, f"{v:.1f}", 11.8, INK, "bold", "center")
    finish(
        f,
        "relative",
        "High and low are spread decile entries. Time is the median among hits. Adverse is the 90th percentile widening before a hit or timeout.",
        "C43 relative.csv. Hit statistics use complete paths. Each local close is paired with the most recent earlier US date, up to five days old.",
    )


if __name__ == "__main__":
    gaps()
    paired()
    legs()
