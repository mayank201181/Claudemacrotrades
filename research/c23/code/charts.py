"""The three C23 plates, entirely from the published tables. No live inputs."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PAPER = "#FBFAF6"
INK = "#112E42"
MUTED = "#506672"
LIGHT = "#D8E1E0"
JADE = "#007C73"
CLAY = "#B3422B"
BLUE = "#3768A5"
OCHRE = "#CD8423"
FONT = "Noto Sans" if any(f.name == "Noto Sans" for f in matplotlib.font_manager.fontManager.ttflist) else "DejaVu Sans"
plt.rcParams.update({"font.family": FONT, "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": LIGHT,
                     "font.size": 12, "axes.facecolor": PAPER, "figure.facecolor": PAPER,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "xtick.major.size": 0, "ytick.major.size": 0, "axes.unicode_minus": True})


def label(fig, x, y, txt, size=12, *, color=INK, weight="normal", align="left", **kwargs):
    fig.text(x, y, txt, fontsize=size, weight=weight, color=color,
             ha=align, va="center", **kwargs)


def line(fig, y, start=.045, stop=.955, color=LIGHT, width=1):
    fig.add_artist(Line2D([start, stop], [y, y], transform=fig.transFigure, lw=width, color=color))


def sheet(number, section, title, subtitle):
    fig = plt.figure(figsize=(15.6, 9.25), dpi=110)
    label(fig, .045, .949, f"C23     /     {number:02}     {section.upper()}", 12, weight="bold", color=JADE)
    label(fig, .955, .949, "CLOSE   24 DEC 2026", 11, weight="bold", color=MUTED, align="right")
    line(fig, .917, color=INK, width=1.55)
    label(fig, .045, .858, title, 26, weight="bold")
    label(fig, .045, .798, subtitle, 14, color=MUTED)
    return fig


def finish(fig, name, one, two):
    line(fig, .117, color=INK)
    label(fig, .045, .081, one, 11, color=MUTED)
    label(fig, .045, .043, two, 11, color=MUTED)
    fig.savefig(ROOT/name, dpi=138, metadata={"Software": "C23 / matplotlib"})
    plt.close(fig)


def silver():
    d = pd.read_csv(ROOT/"stays.csv", usecols=["market", "side", "L", "end", "age", "start"])
    d = d[(d.side == "low") & (d.L == 252) & d.end.notna()]
    cards = {r["market"]: r for r in json.loads((ROOT/"today.json").read_text())["markets"]}
    fig = sheet(1, "Duration", "Silver’s stay is unusual in futures and spot",
                "Each dot is one completed stay near a one-year low. The red line marks today’s age under the half-ATR exit.")
    specs = [
        ("SILVER_FUT", "Silver futures", "1975  ·  LBMA / Yahoo"),
        ("XAGUSD", "Spot silver", "2014  ·  Dukascopy"),
        ("GOLD_FUT", "Gold futures", "1975  ·  LBMA / Yahoo"),
        ("XAUUSD", "Spot gold", "2003  ·  Dukascopy"),
    ]
    loc = [.045, .238, .700, .830, .952]
    for x, txt, align in zip(loc, ["MARKET  /  START", "LENGTH IN SESSIONS", "SHORTER", "SINCE 2000", "1 ATR AGE"],
                             ["left", "left", "right", "right", "right"]):
        label(fig, x, .715, txt, 11, weight="bold", align=align, color=MUTED)
    line(fig, .683)
    for i, (market, name, source) in enumerate(specs):
        row = cards[market]
        center = .615-i*.128
        x = d.loc[d.market == market, "age"].to_numpy()
        now = row["age"]
        assert len(x) == row["groups"]["completed"]
        label(fig, .045, center+.018, name, 15, weight="bold")
        label(fig, .045, center-.022, source, 11.4, color=MUTED)
        ax = fig.add_axes([.238, center-.039, .345, .087])
        ax.set(xlim=(-2, 130), ylim=(-.4, 10.6))
        ax.set_xticks([1, 20, 40, 60, 80, 100, 120])
        ax.set_yticks([])
        ax.spines.bottom.set_visible(False)
        ax.tick_params(labelbottom=i == 3, labelsize=10.3)
        ax.grid(axis="x", color=LIGHT, lw=.9)
        # Stack exact durations, staggering neighboring x values into alternate rows.
        previous = [[] for _ in range(120)]
        y = []
        x.sort()
        for age in x:
            j = next(level for level, stack in enumerate(previous) if not stack or stack[-1] + 2 <= age)
            previous[j].append(age)
            y.append(j)
        ax.set_ylim(-1.1, max(10.5, max(y)+1.7))
        ax.scatter(x, y, c=np.where(x < now, "#7897A3", JADE), s=min(26, (52/(max(y)+1.7))**2), linewidths=0, zorder=3)
        ax.axvline(now, lw=1.8, color=CLAY, zorder=2)
        ax.text(now+2.1, .86, f"Day {now}  ·  {row['closes_outside']} outside", transform=ax.get_xaxis_transform(), ha="left",
                va="center", color=CLAY, weight="bold", fontsize=11.5,
                bbox=dict(facecolor=PAPER, edgecolor="none", pad=.3))
        for col, group in zip(loc[2:4], [row["groups"], row["since_2000"]["groups"]]):
            dagger = "†" if group["using_proxy"] else ""
            label(fig, col, center+.012,
                  f'{group["ended_before"]["n"]} / {group["completed"]}{dagger}', 15, weight="bold", align="right")
            label(fig, col, center-.026, f'{group["ended_before"]["share"]:.1%}', 11.5,
                  color=MUTED, align="right")
        check = row["one_margin"]
        label(fig, loc[4], center+.012, f'{check["age"]} days', 15, align="right", weight="bold")
        label(fig, loc[4], center-.026, f'{check["closes_outside"]} outside', 11.5, color=MUTED, align="right")
        if i < 3:
            line(fig, center-.063)
    finish(fig, "01_metals.png",
           "Green dots reached today’s age. Blue dots ended sooner and drop out of the forward comparison. Outside counts closes back beyond the outer tenth.",
           "Sources above. London fixings switch to futures on 30 Aug 2000. † Some daily ranges are estimated. Spot history starts after 2000.")


def paths():
    data = pd.read_csv(ROOT/"bounce.csv.gz")
    df = data.loc[(data.period == "all") & (data.population == "All")
                  & (data.h == 10) & (data["sample"] == "stays")]
    fig = sheet(2, "What came next", "Another extreme was more common than an exit",
                "In the next ten sessions a stay can set a new record, end or do both. A bounce means the tenth close moved away from the extreme.")
    fields = [
        ("new", "New extreme", CLAY, "o", "-"),
        ("bounce", "Bounce", JADE, "o", "-"),
        ("end", "Last inside", BLUE, "s", "-"),
        ("confirmed", "Confirmed end", INK, "s", (0, (3, 2))),
    ]
    for i, side in enumerate(("low", "high")):
        left = .078 + i*.472
        ax = fig.add_axes([left, .345, .307, .32])
        source = df[df.side == side].sort_values("k")
        x = np.arange(len(source))
        label(fig, left, .72, ("From lows", "From highs")[i], 17, weight="bold")
        ax.set(xlim=(-.27, 4.28), ylim=(0, .90), yticks=np.arange(0, .90, .2))
        ax.set_xticks(x, [str(k) for k in source.k])
        ax.tick_params(axis="both", labelsize=11.5, pad=6)
        ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
        ax.grid(axis="y", color=LIGHT, linewidth=.9)
        ax.set_axisbelow(True)
        for key, text, color, marker, style in fields:
            y = source[key].to_numpy()
            ax.plot(x, y, lw=2.3, ls=style, color=color, marker=marker, ms=7, markeredgecolor=PAPER, mew=.8)
            yy = y[-1]+{"new": .070 if i == 0 else .035, "bounce": .0, "end": .024, "confirmed": -.016}[key]
            ax.text(4.18, yy, f"{y[-1]:.1%}", color=color, va="center", ha="left", fontsize=12, weight="bold")
            ax.text(4.18, yy-.053, text, color=color, va="center", ha="left", fontsize=10.5)
        for j, n in enumerate(source.n):
            ax.text(j, -.17, f"{int(n):,}", transform=ax.get_xaxis_transform(), color=MUTED,
                    va="center", ha="center", fontsize=10.8)
        ax.text(-.30, -.17, "n", color=MUTED, fontsize=11, ha="right", va="center", transform=ax.get_xaxis_transform())
        ax.text(-.30, -.06, "Day", color=MUTED, fontsize=11, ha="right", va="center", transform=ax.get_xaxis_transform())
        t = source.iloc[-1]
        label(fig, left, .216, f"Day 45     {t.bounce_mean_s:+.2f}σ on bounces     {t.continue_mean_s:+.2f}σ on continuations",
              size=12.6, weight="bold")
        label(fig, left, .168, f"Mean across all cases  {t.mean_s:+.3f}σ      ·      Worst tenth  {t.worst_tenth_mean_s:.2f}σ",
              size=11.7, color=MUTED)
    finish(fig, "02_paths.png",
           "Panel from 1975 · Yahoo, Dukascopy, Fed, ECB, LBMA, EIA and official yields. One case per stay and age. Counts use complete ten-session moves.",
           "Outer tenth of 252 closes. Half-ATR margin, estimated where needed. Last inside requires hindsight and excludes up to five unresolved cases. Positive means a bounce.")


def currency():
    def read(folder):
        df = pd.read_csv(folder/"fx_clock.csv.gz")
        return df[(df.population == "USD_pairs") & (df.weighting == "one_per_month") &
                  (df.k == 45) & (df.h == 10)]
    cases = pd.concat([read(ROOT), read(ROOT / "one_atr")])
    lookup = cases.set_index(["clock", "period", "margin", "side"])
    fig = sheet(3, "Dollar pairs", "The 60% reversal rate depends on the sample",
                "Day 45 to ten sessions later. Dollar pairs that reached day 45 in the same month share one vote, separately at each end.")
    levels = [
        ("all", "all", .5, "All sources", "1975–2026"),
        ("all", "since_2000", .5, "All sources", "2000–2026"),
        ("NY17", "all", .5, "New York close", "2003–2026"),
        ("NY17", "through_2015", .5, "Through 2015", "2003–2015"),
        ("NY17", "2016_2026", .5, "From 2016", "2016–2026"),
        ("NY17", "all", 1., "New York, 1 ATR", "2003–2026"),
    ]
    centers = [.630, .553, .46, .383, .306, .205]
    for y in [.685, .507, .256]:
        line(fig, y)
    for i, (mode, window, m, name, dates) in enumerate(levels):
        color = JADE if i == 2 else INK
        label(fig, .045, centers[i]+.011, name, 13, weight="bold", color=color)
        label(fig, .045, centers[i]-.018, dates, 11, color=MUTED)
    label(fig, .045, .72, "SAMPLE", 11, weight="bold", color=MUTED)
    for side, left, ink, name in (("low", .242, JADE, "From lows"), ("high", .617, BLUE, "From highs")):
        label(fig, left, .725, name, 16, weight="bold")
        label(fig, left+.329, .72, "MONTHS", 11, weight="bold", color=MUTED, align="right")
        ax = fig.add_axes([left, .16, .248, .514])
        ax.set(xlim=(.39, .805), ylim=(.16, .674), xticks=[.4, .5, .6, .7, .8])
        ax.set_yticks([])
        ax.tick_params(labelsize=10.7, pad=4)
        ax.xaxis.set_major_formatter(PercentFormatter(1, 0))
        ax.grid(axis="x", color=LIGHT, lw=1)
        ax.axvline(.6, color=MUTED, lw=1.3, ls=(0, (2, 3)))
        ax.set_axisbelow(True)
        for (mode, window, m, _, _), y in zip(levels, centers):
            r = lookup.loc[mode, window, m, side]
            ax.plot([r["match"], r.bounce], [y, y], lw=2.2, color=ink, zorder=2)
            ax.scatter([r["match"]], [y], s=61, color=PAPER, edgecolor=MUTED, lw=1.6, zorder=3)
            ax.scatter([r.bounce], [y], s=82, color=ink, edgecolor=PAPER, lw=.8, zorder=4)
            ax.text(r.bounce+.014, y, f"{r.bounce:.1%}", fontsize=12.4, va="center", ha="left",
                    color=ink, weight="bold", clip_on=False)
            label(fig, left+.327, y, f"{int(r.months)}", 13, weight="bold", color=INK, align="right")
    finish(fig, "03_dollar_pairs.png",
           "Filled dot = bounce share. Open dot = matched days. A month is one observation, regardless of its number of pairs. Half ATR unless marked. Proxies included.",
           "New York uses Dukascopy and Yahoo at 17:00. All sources add Fed noon and ECB fixings. Composition and dates change with the clock. Descriptive only.")


if __name__ == "__main__":
    silver()
    paths()
    currency()
