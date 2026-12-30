"""Three static figures. All time paths are rebased changes. Never persist raw levels."""

from __future__ import annotations

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from .design import DAYS, OUT, WINDOWS, idx, last
from .inference import cluster, matched
from .sweden import lookup, weekly_sales

INK, GREY, EDGE = "#102c3c", "#4b636e", "#d6e1e5"
TEAL, BLUE, AMBER, PALE = "#007c75", "#3665af", "#bc4a19", "#e5f5f1"
COLORS = {"early": BLUE, "late": TEAL}
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "text.color": INK,
        "axes.labelcolor": GREY,
        "axes.edgecolor": EDGE,
        "xtick.color": GREY,
        "ytick.color": GREY,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "font.size": 10,
        "axes.axisbelow": True,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "savefig.facecolor": "white",
    }
)


def setup(number, title, subtitle, height=7.7):
    f = plt.figure(figsize=(12.6, height))
    f.text(0.055, 0.954, f"OFFICIAL FX    /    {number:02d}", color=TEAL, weight="bold", size=10)
    f.text(0.945, 0.954, "27 DEC 2026", color=GREY, ha="right", size=9)
    f.text(0.053, 0.889, title, size=21, weight="bold")
    f.text(0.055, 0.84, subtitle, size=11, color=GREY)
    return f


def save(f, name, note, source):
    f.text(0.055, 0.066, note, color=GREY, size=9.4)
    f.text(0.055, 0.032, source, color=GREY, size=8.6)
    f.savefig(OUT / (name + ".png"), dpi=170, metadata={"Software": "C51"})
    plt.close(f)


def stages(events, tests):
    f = setup(
        1,
        "No stage clears the 10% false-discovery cut",
        "Main pair, signed with the programme. Each circle represents one date. Diamonds show median gross moves.",
    )
    axes = f.subplots(4, 1, sharex=True)
    f.subplots_adjust(left=0.208, right=0.80, top=0.735, bottom=0.205, hspace=0.18)
    f.text(0.055, 0.765, "WINDOW", size=8, weight="bold", color=GREY)
    f.text(0.862, 0.765, "RIGHT / N", size=8, weight="bold", color=GREY, ha="center")
    f.text(0.947, 0.765, "NET BP", size=8, weight="bold", color=GREY, ha="right")
    series = ["News day", "Wait to start", "First 20¹", "Remainder"]
    for s, ax, name in zip(WINDOWS, axes, series):
        key = "main." + s
        data = [r for r in events if r["test"] == key]
        row = tests[(tests.test == key) & (tests.period == "all")].iloc[0]
        ax.set_ylim(-0.63, 0.63)
        ax.set_facecolor("#f4f8f9")
        ax.axvline(0, color=INK, lw=1.1)
        ax.grid(axis="x", color=EDGE, lw=0.75)
        for n, period in enumerate(COLORS):
            sub = list(cluster([x for x in data if x["period"] == period], lambda r: r["z"]).values())
            y = np.linspace(-0.13, 0.13, len(sub)) if len(sub) > 1 else np.zeros(len(sub))
            ax.scatter(
                sub,
                y + (0.23 if n == 0 else -0.23),
                s=45,
                color=COLORS[period],
                alpha=0.83,
                edgecolor="white",
                lw=0.6,
                zorder=3,
            )
        if data:
            ax.scatter(row.median_z, 0, s=95, marker="D", color=INK, edgecolor="white", zorder=4)
        ax.set_yticks([])
        ax.text(-0.23, 0.5, name, transform=ax.transAxes, va="center", size=12, weight="bold")
        ax.text(
            1.105,
            0.5,
            f"{int(row.right)} / {int(row.n)}",
            transform=ax.transAxes,
            va="center",
            ha="center",
            size=11,
            weight="bold",
        )
        val = f"{row.mean_net_bp:+.0f}" if data else "—"
        ax.text(
            1.25,
            0.5,
            val,
            transform=ax.transAxes,
            va="center",
            ha="right",
            size=12,
            weight="bold",
            color=TEAL if row.mean_net_bp > 0 else AMBER,
        )
    axes[0].legend(
        handles=[
            Line2D([], [], marker="o", lw=0, label=t, color=c)
            for t, c in zip(("Through 2018", "2019–26"), (BLUE, TEAL))
        ],
        bbox_to_anchor=(0.5, 1.02),
        loc="lower center",
        frameon=False,
        ncol=2,
    )
    axes[-1].set_xlabel("Cumulative move ÷ one normal day at entry", labelpad=8)
    axes[-1].xaxis.set_major_locator(MaxNLocator(9))
    save(
        f,
        "stages",
        "¹ Stops at the announced end if sooner. Right counts gross gains. Net bp is the mean after one round trip per case.",
        "Sources   Dated schedules in programmes.csv  /  17:00 New York FX, retrievals.csv  /  n varies with timing and coverage.",
    )


def swedish(engine, world, yields, policy):
    r = lookup(engine, "SE2023")
    news, start, stop = idx(r["news"]), idx(r["start"]), last(r["end"])
    span = DAYS[news - 1 : stop + 1]
    f = setup(
        2,
        "SEK fell against EUR in two months of the hedge",
        "SEK strength since 20 Sep 2023. The dotted line marks the 21 Sep news. Shading covers 25 Sep 2023 to 26 Jan 2024.",
        10.4,
    )
    axes = f.subplots(3, 1, sharex=True, gridspec_kw={"height_ratios": [2.1, 1, 0.85]})
    f.subplots_adjust(left=0.109, right=0.938, top=0.767, bottom=0.15, hspace=0.34)
    a, volume, b = axes
    for ax in axes:
        ax.axvspan(DAYS[start], DAYS[stop], color=PALE, zorder=0)
        ax.axvline(DAYS[news], color=AMBER, ls=":", lw=1.4)
        ax.axhline(0, color=GREY, lw=0.8)
        ax.grid(axis="y", lw=0.7, color=EDGE)
        ax.set_xlim(span[0] - pd.Timedelta(days=2), span[-1] + pd.Timedelta(days=3))
    for code, col in [("EUR", INK), ("USD", BLUE), ("NOK", TEAL)]:
        v = engine.book("SEK", code).value[news - 1 : stop + 1]
        a.plot(span, v - v[0], color=col, lw=2.2, label="vs " + code)
    w = world.reindex(span).dropna()
    if len(w):
        a.plot(w.index, w - w.iloc[0], color=AMBER, ls="--", lw=1.8, label="ACWI in USD")
    a.legend(loc="lower left", bbox_to_anchor=(0, 1.00), frameon=False, ncol=4)
    a.set_ylabel("Log bp", labelpad=10)
    flows = weekly_sales()
    for pos, (col, name, color) in enumerate([("usd_m", "USD sold", BLUE), ("eur_m", "EUR sold", INK)]):
        offset = pd.Timedelta(days=-1.25 if pos == 0 else 1.25)
        volume.bar(flows.index + offset, flows[col], width=2.2, color=color, label=name, zorder=2)
    volume.set_ylabel("Millions per week", labelpad=10)
    volume.set_ylim(0, 1050)
    volume.legend(loc="lower left", bbox_to_anchor=(0, 1), frameon=False, ncol=2)
    volume.text(
        1,
        1.05,
        "Week ending Friday  •  own currency",
        transform=volume.transAxes,
        ha="right",
        color=GREY,
        size=9,
    )
    rates = (policy.SEK - policy.EUR) * 100
    sr = rates.loc[span[0] : span[-1]].dropna()
    if len(sr):
        b.step(
            sr.index,
            sr - sr.iloc[0],
            where="post",
            color=TEAL,
            label="Riksbank less ECB refinancing rate",
            lw=1.8,
        )
    d, m = yields
    if len(d):
        q = d.loc[span[0] : span[-1]]
        b.plot(q.index, q - q.iloc[0], lw=2, color=INK, label="10y Sweden less Germany")
    elif len(m) and "2023-09" in m.index:
        q = m.loc["2023-09":"2023-12"]
        cut = [pd.Period(month).end_time for month in q.index]
        b.scatter(
            cut,
            q - q.iloc[0],
            s=57,
            marker="s",
            color=INK,
            label="10y Sweden less Germany, monthly mean vs September",
        )
    b.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False)
    b.set_ylabel("Gap change, bp", labelpad=10)
    b.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.TH, interval=2))
    b.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    b.tick_params(axis="x", pad=8)
    save(
        f,
        "sweden",
        "The 29 Dec weekly totals are USD 6.600bn and EUR 1.212bn. The 2023 annual report states USD 6.7bn and EUR 1.2bn.",
        "Sources   Riksbank weekly sales and annual report  /  FX, ACWI and rates in retrievals.csv. Rates are context only.",
    )


def norway(events):
    f = setup(
        3,
        "Norway beat matched dates but fell short of costs",
        "Each dot marks a change in the daily amount. Above the line, the signed EURNOK move beat its earlier unchanged notices.",
        8.25,
    )
    axes = f.subplots(1, 2)
    f.subplots_adjust(left=0.099, right=0.942, top=0.692, bottom=0.245, wspace=0.275)
    for ax, key, title in zip(axes, ("NO.news", "NO.month"), ("Notice day", "Announced month")):
        all_rows = [r for r in events if r["test"] == key]
        data = [r for r in all_rows if r["matches"]]
        val = matched(data)
        ax.set_facecolor("#f5f8f9")
        ax.axhline(0, color=GREY, lw=0.9)
        ax.axvline(0, color=GREY, lw=0.9)
        ax.grid(lw=0.7, color=EDGE)
        for k, col in COLORS.items():
            sample = [r for r in data if r["period"] == k]
            if sample:
                x, y = ([r[field] for r in sample] for field in ("control_net_bp", "net_bp"))
                ax.scatter(x, y, s=34, color=col, alpha=0.78, edgecolor="white", lw=0.5, zorder=2)
        if data:
            ax.scatter(
                val["matched_net_bp"],
                val["paired_event_net_bp"],
                s=98,
                marker="D",
                color=INK,
                edgecolor="white",
                lw=1.35,
                zorder=3,
            )
        lim = ax.get_xlim(), ax.get_ylim()
        ax.axline((0, 0), slope=1, ls="--", color=AMBER, lw=1.2, zorder=1)
        ax.set(xlim=lim[0], ylim=lim[1])
        ax.set_title(title, loc="left", weight="bold", color=INK, pad=11)
        ax.set_title(f"{len(data)} / {len(all_rows)} matched", loc="right", color=GREY, pad=11, size=10)
        ax.xaxis.set_major_locator(MaxNLocator(6))
        ax.yaxis.set_major_locator(MaxNLocator(7))
        ax.set_xlabel("Mean of historical controls, net bp", labelpad=7)
        ax.set_ylabel("Event return, net bp", labelpad=6)
        note = (
            f"Event  {val['paired_event_net_bp']:+.1f}     Controls  {val['matched_net_bp']:+.1f}"
            f"     Excess  {val['excess_bp']:+.1f} bp"
            if data
            else "No eligible pairs"
        )
        ax.text(0.5, -0.235, note, ha="center", transform=ax.transAxes, size=10.3, weight="bold")
    f.legend(
        handles=[
            Line2D([], [], marker=m, lw=0, label=s, mfc=c, mec=c)
            for s, c, m in [("Through 2018", BLUE, "o"), ("2019–26", TEAL, "o"), ("Paired mean", INK, "D")]
        ],
        loc="center",
        bbox_to_anchor=(0.5, 0.786),
        frameon=False,
        ncol=3,
    )
    save(
        f,
        "norway",
        "The sign follows the change in net daily NOK purchases. The controls take the same sign and the same 10 bp round trip.",
        "Sources   Norges Bank press archive and announcement series  /  EURNOK via USD at 17:00 New York. Only paired observations shown.",
    )


def figures(engine, tests, events, se, world, yields, policy):
    stages(events, tests)
    swedish(engine, world, yields, policy)
    norway(events)
