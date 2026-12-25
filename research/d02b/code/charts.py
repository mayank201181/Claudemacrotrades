"""Render report figures only from the published, post-score ledger."""
from pathlib import Path
import json
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
S = json.loads((HERE.parent / "results.json").read_text())
OUT = HERE / "figures"
OUT.mkdir(exist_ok=True)
NAVY, MUTED, PALE = "#152F47", "#52697A", "#E0E7EB"
TEAL, RUST, BLUE = "#007767", "#AB422F", "#2B5894"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "text.color": NAVY, "axes.edgecolor": PALE,
                     "xtick.color": MUTED, "ytick.color": MUTED})


def frame(height, title, subtitle):
    fig = plt.figure(figsize=(12, height), facecolor="white")
    fig.text(.035, .919, title, fontsize=19, weight="bold")
    fig.text(.035, .854, subtitle, fontsize=12, color=MUTED)
    return fig


def finish(fig, stem):
    fig.savefig(OUT / (stem + ".png"), dpi=150, metadata={"Software": "Matplotlib"})
    plt.close(fig)


def signed(x):
    return f"{x:+.2f}".replace("-", "−")


def effect():
    fig = frame(5.65, "The 10-session effect changes sign in the holdout",
                "USDKRW mean after a spike minus its volatility-matched mean, in percentage points")
    ax = fig.add_axes([.303, .149, .464, .59])
    ax.set(xlim=(-6, 4), ylim=(-.55, 5.55), yticks=[], xticks=[-6, -4, -2, 0, 2, 4])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=6)
    ax.grid(axis="x", color=PALE, lw=.9)
    ax.axvline(0, color=MUTED, lw=1.45)
    for xx, label, align in [(.035, "SESSIONS", "left"), (.14, "SAMPLE", "left"),
                             (.303, "← FADE", "left"), (.767, "CONTINUATION →", "right"),
                             (.965, "EXCESS   [95% CI]", "right")]:
        fig.text(xx, .766, label, ha=align, fontsize=10, color=MUTED, weight="bold")
    fy = lambda y: .149 + (y + .55) / 6.1 * .59
    fig.add_artist(Rectangle((.023, fy(1.5)), .954, fy(3.5) - fy(1.5),
                             transform=fig.transFigure, color="#EDF4F7", zorder=-1))
    ax.set_facecolor("none")
    for i, h in enumerate([5, 10, 20]):
        y = 5 - 2 * i
        fig.text(.035, fy(y - .5), str(h), va="center", weight="bold", fontsize=13)
        for k, (name, label, color, shape) in enumerate([
                ("development", "Dev", BLUE, "o"), ("holdout", "Holdout", TEAL, "D")]):
            row = S["samples"][name]["cells"][f"15_20_{h}"]["excess"]
            mean, (lo, hi) = row["mean"], row["ci95"]
            fig.text(.14, fy(y - k), f"{label}  (n={row['n']})", va="center", color=color, fontsize=11.5)
            ax.errorbar(mean, y - k, xerr=[[mean - lo], [hi - mean]], fmt=shape, capsize=4,
                        markersize=9, markeredgecolor="white", markeredgewidth=1.25,
                        color=color, ecolor=color, lw=2.7, zorder=4)
            fig.text(.965, fy(y - k), f"{signed(mean)}   [{signed(lo)}, {signed(hi)}]",
                     ha="right", va="center", color=color, weight="bold" if h == 10 else "normal",
                     fontsize=11.4)
    fig.text(.035, .032, "Primary thresholds   USDKRW ≥ +1.5%   /   KOSPI ≤ −2.0%      ·      95% intervals use 20-lag HAC errors.",
             color=MUTED, fontsize=10.5)
    finish(fig, "matched-returns")


def race():
    fig = frame(5.8, "USDKRW hit the upper barrier first in one of five holdout races",
                "First close through ±1.4% over 20 sessions, including paths that reached neither barrier")
    ax = fig.add_axes([.304, .123, .654, .586])
    ax.set(xlim=(0, 1), ylim=(-.62, 6.62))
    ax.axis("off")
    for pos, lab, c in [(.303, "Up first", RUST), (.530, "Down first", TEAL), (.794, "Neither", "#D9E3EC")]:
        fig.add_artist(Rectangle((pos, .76), .018, .03, transform=fig.transFigure, facecolor=c))
        fig.text(pos + .026, .775, lab, va="center", fontsize=11.5, weight="bold")
    fy = lambda y: .123 + (y + .62) / 7.24 * .586
    for i, (key, group, period) in enumerate([("development", "Development", "2003–16"),
                                              ("holdout", "Holdout", "2017–26")]):
        y = 6 - 4 * i
        r = S["samples"][key]["races"]["15_20"]["mixed"]
        fig.text(.035, fy(y - .67), group, fontsize=12.5, weight="bold", va="center")
        fig.text(.035, fy(y - 1.34), period, fontsize=11, color=MUTED, va="center")
        for j, base in enumerate(["signal", "expected_matched", "all_days"]):
            label = ["Signal", "Matched", "All days"][j]
            if j == 0:
                label += f'  ({r["signal"]["n"]})'
            fig.text(.286, fy(y - j), label, ha="right", va="center",
                     weight="bold" if j == 0 else "normal", fontsize=11.5)
            left = 0
            for side, color in [("up", RUST), ("down", TEAL), ("neither", "#D9E3EC")]:
                w = r[base][side] if j == 1 else r[base][side]["share"]
                if w:
                    ax.barh(y - j, w, height=.76, left=left, color=color, edgecolor="white", linewidth=1)
                    ax.text(left + w / 2, y - j, f"{w:.1%}", va="center", ha="center",
                            fontsize=10 if w < .115 else 11.5, weight="bold" if j == 0 else "normal",
                            color=NAVY if side == "neither" else "white")
                left += w
    fig.text(.035, .047, "Matched shares average all eligible draws. Up-first 95% Wilson intervals are 24.6–66.3% in development and 3.6–62.4% in holdout.",
             color=MUTED, fontsize=10)
    finish(fig, "barrier-race")


def events():
    rows = [r for r in S["events"] if "15_20" in r["pairs"] and r["returns_pct"]["10"] is not None]
    fig = frame(5.55, "USDKRW fell in 14 of 23 cases, yet averaged a 0.26% gain",
                "Ten-session spot returns after each qualifying spike, in event order. Calendar spacing varies.")
    ax = fig.add_axes([.078, .235, .891, .544])
    ax.set(xlim=(-.65, len(rows) - .35), ylim=(-8.6, 14.8), yticks=[-8, -4, 0, 4, 8, 12])
    ax.set_yticklabels(["−8%", "−4%", "0%", "4%", "8%", "12%"])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=5, labelsize=10)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=PALE, linewidth=.8)
    ax.axhline(0, lw=1.3, color=MUTED)
    for a, b, title, c in [(2008, 2009, "2008–09  ·  13 signals", "#F8F1EB"),
                            (2017, 2026, "Holdout  ·  5", "#E7F3F1")]:
        sel = [j for j, r in enumerate(rows) if a <= int(r["date"][:4]) <= b]
        ax.axvspan(min(sel) - .5, max(sel) + .5, color=c, zorder=-2)
        ax.text((min(sel) + max(sel)) / 2, 1.025, title, ha="center", fontsize=11, color=MUTED,
                transform=ax.get_xaxis_transform(), weight="bold")
    vals = [r["returns_pct"]["10"] for r in rows]
    ax.bar(range(len(rows)), vals, width=.69, color=[TEAL if x < 0 else RUST for x in vals])
    ax.set_xticks(range(len(rows)), [date.fromisoformat(r["date"]).strftime("%d %b %y")
                                   for r in rows], rotation=55, ha="right", rotation_mode="anchor")
    fig.text(.035, .031, "Seven of the ten cases outside 2008–09 faded. The mean USDKRW return across all ten was −0.04%.",
             fontsize=10.5, color=MUTED)
    finish(fig, "event-returns")


if __name__ == "__main__":
    effect()
    events()
    race()
