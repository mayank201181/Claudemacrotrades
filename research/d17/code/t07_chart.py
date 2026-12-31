"""Display the six long-history observations and both legs of each move."""

import os
from pathlib import Path

import pandas as pd

D = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(D / ".cache/t07_mpl"))


def pct(v):
    return f"{v:+.2f}%".replace("-", "−")


def chart():
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    df = pd.read_csv(D / "cases/t07_matched.csv")
    df = df[df.event.str.match("serial_[A-Z]+_12_") & (df.asset == "own") & (df.h == "21")]
    df = df.sort_values("start")
    assert len(df) == 6 and df.ret_pct.count() == 6
    controls = pd.read_csv(D / "cases/t07_splits.csv")
    controls = controls.query(
        "panel == 'serial' and k == 12 and asset == 'own' and h == '21' and rule == 'first_15_end'"
    )
    total = controls.query("split == 'all'").iloc[0]
    first, second = controls[controls.split.eq("turn")].itertuples()
    assert (df.ret_pct > 0).sum() == total.up == 5
    assert total.base_n == first.base_n == second.base_n
    ink, dim, grid = "#152d40", "#4e6473", "#d6e1e5"
    teal, rust = "#007963", "#b65128"
    names = {"AL": "Aluminium", "CU": "Copper", "NI": "Nickel", "I": "Iron ore"}
    fig = plt.figure(figsize=(13.5, 7.4), dpi=145, facecolor="white")
    text = fig.text
    text(
        0.031,
        0.925,
        "China metals    •    Five gains in six Decembers, two different legs",
        size=18,
        color=ink,
        weight="bold",
    )
    text(
        0.031,
        0.868,
        "First new 12-month closing low on 15–31 Dec   ·   same close to +21 sessions   ·   CNY futures, gross   ·   THIN",
        size=11.5,
        color=dim,
    )
    top, bottom = 0.777, 0.304
    for x, label, align in [
        (0.031, "METAL", "left"),
        (0.145, "ENTRY → EXIT", "left"),
        (0.444, "ENTRY → YEAR-END", "center"),
        (0.697, "YEAR-END → EXIT", "center"),
        (0.911, "TOTAL", "center"),
    ]:
        text(x, top + 0.025, label, color=dim, size=10, weight="bold", ha=align)
    n = len(df)
    for i, row in enumerate(df.itertuples()):
        y = top - (top - bottom) * (i + 0.5) / n
        start = pd.Timestamp(row.start).strftime("%d %b %y")
        end = pd.Timestamp(row.end).strftime("%d %b %y")
        text(0.031, y, names[row.event.split("_")[1]], color=ink, size=10.7, va="center")
        text(0.145, y, f"{start} → {end}", color=dim, size=10.3, va="center")
        text(
            0.911,
            y,
            pct(row.ret_pct),
            color=teal if row.ret_pct > 0 else rust,
            size=11.4,
            ha="center",
            va="center",
            weight="bold",
        )
    for x, series in [(0.325, df.pre_pct), (0.578, df.post_pct)]:
        ax = fig.add_axes([x, bottom, 0.235, top - bottom])
        ax.set_xlim(-15, 26)
        ax.set_ylim(n - 0.5, -0.5)
        ax.axvline(0, color="#8097a5", lw=0.9)
        ax.spines[:].set_visible(False)
        ax.set_yticks([])
        ax.set_xticks([])
        for i, v in enumerate(series):
            col = teal if v > 0 else rust
            ax.barh(i, v, height=0.34, color=col)
            ax.text(
                v + (0.7 if v > 0 else -0.7),
                i,
                pct(v),
                color=col,
                fontsize=10,
                va="center",
                ha="left" if v > 0 else "right",
                weight="bold",
            )
    fig.add_artist(
        plt.Line2D([0.03, 0.966], [0.298, 0.298], lw=1.2, color=grid, transform=fig.transFigure)
    )
    for y, title, tag in [
        (0.257, f"Dec median, n = {int(total.n)}", ""),
        (0.204, f"Jan–Nov median, n = {int(total.base_n)}", "base_"),
    ]:
        text(0.031, y, title, color=ink, weight="bold", size=10.8, va="center")
        for x, row in [(0.444, first), (0.697, second), (0.911, total)]:
            text(
                x,
                y,
                pct(getattr(row, tag + "median_pct")),
                color=ink,
                size=10.8,
                weight="bold",
                ha="center",
                va="center",
            )
    text(
        0.031,
        0.132,
        f"Positive at +21 sessions    {int(total.up)} / {int(total.n)} December lows     ·     "
        f"{int(total.base_up)} / {int(total.base_n)} first lows from the 15th to month-end in other months",
        size=11.1,
        color=ink,
        weight="bold",
    )
    text(
        0.031,
        0.080,
        "Each cut uses the last available trading close on or before 31 Dec, or the control month-end. Legs compound. Medians need not.",
        size=9.8,
        color=dim,
    )
    text(
        0.031,
        0.036,
        "SHFE and DCE individual contract histories via mutoucun, 1995–28 Aug 2026. Main-contract observations in Dec 2026 are separate.",
        size=9.8,
        color=dim,
    )
    fig.savefig(D / "charts/t07_turn.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    chart()
