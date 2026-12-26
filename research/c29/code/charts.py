"""Three prespecified cross-sections. Read only the published test table."""

from __future__ import annotations
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

from providers import OUT
from panel import CORE
from scaling import LABELS

INK = "#132B40"
THIN = "#546A7C"
BG = "#FAFAF7"
LIGHT = "#E9EBEB"
TEAL = "#007367"
GOLD = "#B05D16"
RUST = "#AB4523"
GRAY = "#8595A0"
BASE = "#314D6A"
CM = LinearSegmentedColormap.from_list("pressure", [RUST, "#E9B486", "#F6F5F0", "#8DCEC1", TEAL])
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "text.color": INK,
        "xtick.color": THIN,
        "ytick.color": INK,
        "font.size": 10,
        "axes.facecolor": BG,
        "figure.facecolor": BG,
        "axes.labelcolor": THIN,
        "axes.unicode_minus": True,
    }
)
SPLITS = [("fit_", "2000 – 2018"), ("hold_", "2019 – 24 Dec 2026")]


def masthead(f, n, title, subtitle):
    f.text(0.054, 0.963, "C29    /    KNOWN DATES", color=TEAL, fontweight="bold", fontsize=10)
    f.text(
        0.946,
        0.963,
        "PUBLIC DATA      •      26 DEC 2026             " + n + " / 03",
        ha="right",
        color=THIN,
        fontsize=9,
    )
    f.text(0.052, 0.904, title, fontsize=22, fontweight="bold")
    f.text(0.054, 0.865, subtitle, color=THIN, fontsize=11)
    f.add_artist(plt.Line2D([0.054, 0.946], [0.943, 0.943], color=INK, lw=0.85, transform=f.transFigure))


def footer(f, line1, line2):
    f.add_artist(plt.Line2D([0.054, 0.946], [0.087, 0.087], color=GRAY, lw=0.6, transform=f.transFigure))
    f.text(0.054, 0.058, line1, color=THIN, fontsize=9)
    f.text(0.054, 0.031, line2, color=THIN, fontsize=9)


def output(f, name):
    f.savefig(OUT / (name + ".png"), dpi=175, metadata={"Software": "C29 • Matplotlib"})
    plt.close(f)


def view(t, scope, flow, lens, market="*", condition="all", asset=None):
    x = t[
        (t.scope == scope)
        & (t.flow == flow)
        & (t.lens == lens)
        & (t.market == market)
        & (t.condition == condition)
        & (t.measure == "direction")
    ]
    if asset:
        x = x[x.asset_class == asset]
    assert x.window.is_unique, (scope, flow, lens)
    return x.set_index("window")


def heat(t):
    rows = [
        ("Non-quarter month-end", "hedge_month", "usd"),
        ("Quarter-end", "hedge_quarter", "usd"),
        ("Japan fiscal close", "japan_fye", "usd"),
        ("US estimated tax", "us_tax", "usd"),
        ("Lunar New Year", "lunar", "usd"),
        ("Christmas", "christmas", "usd"),
        ("Dividends", "dividend", "usd"),
        ("Dividends · official marks", "dividend", "reference"),
        ("Equity reviews · official marks", "index_equity", "reference"),
        ("Foreign coupon hypothesis", "official_coupon", "usd"),
        ("Government auctions", "bond_auction", "local"),
        ("Auction settlements", "bond_settlement", "local"),
        ("Duration extension", "index_extension", "local"),
        ("Index entrants / exits", "index_constituent", "local"),
        ("Buyback window ends", "buyback_end", "local"),
        ("Lock-up ends", "lock_end", "local"),
        ("GSCI · outright", "gsci_roll", "local"),
        ("GSCI · near less next", "gsci_roll", "spread"),
    ]
    f = plt.figure(figsize=(14.6, 10.8))
    masthead(
        f,
        "01",
        "When does the price move in the proposed direction?",
        "Mean signed move in units of one prior normal day, before costs. Each column uses only dates known before entry.",
    )
    norm = Normalize(vmin=-0.8, vmax=0.8, clip=True)
    for j, (period, label) in enumerate(SPLITS):
        left = 0.265 + 0.355 * j
        ax = f.add_axes([left, 0.208, 0.321, 0.56], frameon=False)
        ax.set_xlim(0, 8.15)
        ax.set_ylim(len(rows), 0)
        ax.set_xticks([])
        ax.set_yticks([])
        f.text(left, 0.815, label, fontsize=13, fontweight="bold")
        for col, name in enumerate(["−10", "−5", "−2", "T", " +2", " +5", " +10", "n at T"]):
            ax.text(
                col + 0.5,
                -0.4,
                name,
                ha="center",
                color=TEAL if col == 3 else THIN,
                fontweight="bold",
                fontsize=9,
            )
        for r, (name, kind, lens) in enumerate(rows):
            z = view(t, "type", kind, lens).reindex(CORE)
            if not j:
                ax.text(-0.29, r + 0.5, name, ha="right", va="center", fontsize=10)
            for i, k in enumerate(CORE):
                val = z.at[k, period + "mean_z"]
                n = z.at[k, period + "n"]
                good = np.isfinite(n) and n >= 3 and np.isfinite(val)
                color = CM(norm(val)) if good else LIGHT
                text = f"{val:+.2f}".replace("-", "−") if good else "·"
                if good and abs(val) < 0.005:
                    text = "0.00"
                if good and n < 10:
                    text += "*"
                ax.add_patch(Rectangle((i + 0.01, r + 0.022), 0.98, 0.955, facecolor=color, linewidth=0))
                ax.text(
                    i + 0.5,
                    r + 0.5,
                    text,
                    ha="center",
                    va="center",
                    fontsize=8.6,
                    color="white" if good and abs(val) > 0.58 else INK if good else GRAY,
                )
            n = z.at["day", period + "n"]
            ax.text(
                7.51,
                r + 0.5,
                f"{int(n):,}" if np.isfinite(n) else "·",
                ha="center",
                va="center",
                fontsize=9,
                color=THIN,
            )
        for v in (10, 13, 16):
            ax.axhline(v, color=INK, lw=1, clip_on=False)
        ax.add_patch(
            Rectangle((3, 0), 1, len(rows), edgecolor=INK, facecolor="none", lw=1.0, clip_on=False)
        )
    for pos, txt in [(0.754, "FX"), (0.442, "RATES"), (0.349, "STOCKS"), (0.255, "ENERGY")]:
        f.text(0.054, pos, txt, fontsize=7.6, fontweight="bold", color=TEAL, va="center")
    a = f.add_axes([0.40, 0.145, 0.21, 0.014])
    a.imshow(np.linspace(-0.8, 0.8, 512)[None, :], cmap=CM, aspect="auto")
    a.set_axis_off()
    f.text(0.389, 0.146, "≤ −0.8   against", ha="right", fontsize=9, color=RUST)
    f.text(0.622, 0.146, "with   ≥ +0.8", fontsize=9, color=TEAL)
    footer(
        f,
        "−10 / −5 / −2 end at T−1. Positive windows start at the T close. Dots mark fewer than three dates or missing data. * marks 3–9 dates.",
        "FX uses 17:00 New York versus USD unless labelled official. Duration gains mean falling yields. Longer windows can accumulate more risk. Source  •  tests.csv",
    )
    output(f, "01_windows")


def size(t):
    f = plt.figure(figsize=(13.5, 8.4))
    masthead(
        f,
        "02",
        "Does more turnover predict a larger move?",
        "Event-day response in normal days, with the same date weighting for observed events and shifted controls.",
    )
    colors = [(TEAL, "Observed, gross"), (GRAY, "Shifted dates"), (RUST, "After costs")]
    for j, (c, txt) in enumerate(colors):
        f.text(0.31 + 0.163 * j, 0.787, "●", color=c, fontsize=13)
        f.text(0.327 + 0.163 * j, 0.787, txt, color=INK, fontsize=10)
    panels = [
        ("primary", "All assets  /  NY FX"),
        ("reference_mix", "All assets  /  official FX where specified"),
    ]
    s = t[(t.asset_class == "all") & t.scope.eq("bucket") & t.window.eq("day")]
    ymin, ymax = 0.0, 0.0
    for k in ["gross", "matched", "net"]:
        vals = s[k].dropna()
        if len(vals):
            ymin = min(ymin, vals.min())
            ymax = max(ymax, vals.max())
    spread = max(ymax - ymin, 0.2)
    for j, (lens, desc) in enumerate(panels):
        x = 0.084 + 0.467 * j
        a = f.add_axes([x, 0.31, 0.383, 0.37])
        f.text(x, 0.71, desc, fontsize=12.2, fontweight="bold")
        data = s[s.lens == lens].set_index("condition").reindex(LABELS)
        a.set_xlim(-0.37, 4.37)
        a.set_ylim(ymin - 0.17 * spread, ymax + 0.13 * spread)
        a.yaxis.set_major_locator(MaxNLocator(6))
        a.grid(axis="y", lw=0.7, color="#D6DCDF")
        a.axhline(0, lw=0.9, c=INK)
        a.tick_params(length=0, pad=7, labelsize=9)
        a.set_xticks(range(5), LABELS)
        for spine in a.spines.values():
            spine.set_visible(False)
        for i, k in enumerate(["matched", "net", "gross"]):
            color = {"gross": TEAL, "net": RUST, "matched": GRAY}[k]
            a.plot(
                range(5),
                data[k],
                ls="--" if k == "matched" else "-",
                c=color,
                lw=1.9,
                marker="o",
                ms=7,
                markeredgecolor=BG,
                markeredgewidth=1.1,
            )
        for i, n in enumerate(data.n):
            a.text(
                i,
                -0.147,
                f"n {int(n):,}" if np.isfinite(n) else "n <3",
                transform=a.get_xaxis_transform(),
                ha="center",
                va="top",
                color=THIN,
                fontsize=8.7,
            )
        row = view(t, "curve", "all", lens, asset="all").reindex(["day"]).iloc[0]
        if pd.notna(row.slope):
            q = f"{row.slope_q:.3f}" if pd.notna(row.slope_q) else "unavailable"
            f.text(
                x,
                0.186,
                f"Per 10× in turnover    {row.slope:+.3f} normal days",
                fontsize=11,
                fontweight="bold",
            )
            f.text(
                x,
                0.146,
                f"Adjusted p    {q}       /       {int(row.n):,} dates with positive measured size",
                color=THIN,
                fontsize=9.5,
            )
    footer(
        f,
        "Size = advance amount / normal daily turnover. FX uses foreign amounts, programmes or published estimates. Debt and equity include principal and caps.",
        "Buckets overlap in calendar dates. The slope uses all positive sizes in log space. The right panel switches only designated FX clocks. Source  •  size.csv",
    )
    output(f, "02_size")


def fixes(t):
    f = plt.figure(figsize=(13.5, 8.9))
    masthead(
        f,
        "03",
        "The hedge test at the London fix and the New York close",
        "G10 cross-section signed by the S&P 500 month-to-date return at T−1. Positive means the local currency moved as predicted.",
    )
    lines = [
        ("15–16 London", "usd", "into_fix"),
        ("16–17 London", "usd", "after_fix"),
        ("Full day vs USD", "usd", "day"),
        ("Full day vs peers", "peer", "day"),
    ]
    groups = [("hedge_month", "Month-end excluding quarters"), ("hedge_quarter", "Quarter-end")]
    points = {
        (kind, lens, win): view(t, "type", kind, lens).reindex([win]).iloc[0]
        for kind, _ in groups
        for _, lens, win in lines
    }
    maxv = max(
        [1.0]
        + [
            abs(v[key + k])
            for v in points.values()
            for key, _ in SPLITS
            for k in ("gross", "matched", "net")
            if np.isfinite(v[key + k])
        ]
    )
    for j, (prefix, label) in enumerate(SPLITS):
        x = 0.227 + j * 0.377
        a = f.add_axes([x, 0.221, 0.268, 0.54])
        f.text(x, 0.801, label, weight="bold", fontsize=12)
        a.set_xlim(-1.2 * maxv, 1.2 * maxv)
        a.set_ylim(9.6, -0.65)
        a.set_yticks([])
        a.xaxis.set_major_locator(MaxNLocator(5))
        a.tick_params(length=0, pad=6, labelsize=9)
        a.axvline(0, color=INK, lw=1)
        a.grid(axis="x", lw=0.7, color="#D8DEE1")
        for s in a.spines.values():
            s.set_visible(False)
        for block, (kind, group) in enumerate(groups):
            a.axhspan(block * 5 - 0.46, block * 5 + 0.44, color=LIGHT)
            if not j:
                a.text(
                    -0.65,
                    5 * block,
                    group,
                    transform=a.get_yaxis_transform(),
                    fontsize=10.3,
                    fontweight="bold",
                    va="center",
                    ha="left",
                )
            for z, k in [(1.055, "net bp"), (1.216, "n")]:
                a.text(
                    z,
                    5 * block,
                    k,
                    transform=a.get_yaxis_transform(),
                    fontsize=9,
                    fontweight="bold",
                    va="center",
                )
            for idx, (line, lens, win) in enumerate(lines):
                y = block * 5 + idx + 1
                if not j:
                    a.text(
                        -0.07,
                        y,
                        line,
                        ha="right",
                        va="center",
                        transform=a.get_yaxis_transform(),
                        fontsize=10.4,
                    )
                r = points[kind, lens, win]
                n = r[prefix + "n"]
                if not np.isfinite(n) or n < 3:
                    a.text(
                        1.04, y, "<3 dates", transform=a.get_yaxis_transform(), fontsize=9, va="center"
                    )
                    continue
                v, c, m = (r[prefix + k] for k in ("gross", "net", "matched"))
                a.plot([v, m], [y, y], color=GRAY, lw=1.7)
                for value, col, mark in [(m, GRAY, "|"), (v, TEAL, "o"), (c, RUST, "D")]:
                    a.plot(
                        value,
                        y,
                        marker=mark,
                        lw=0,
                        c=col,
                        ms=12 if mark == "|" else 6,
                        mew=1.4 if mark == "|" else 0.5,
                    )
                a.text(
                    1.16,
                    y,
                    f"{c:+.1f}",
                    transform=a.get_yaxis_transform(),
                    ha="right",
                    va="center",
                    fontsize=9.5,
                )
                a.text(
                    1.275,
                    y,
                    f"{int(n)}",
                    transform=a.get_yaxis_transform(),
                    ha="right",
                    va="center",
                    fontsize=9.5,
                    color=THIN,
                )
    for j, (mark, c, l) in enumerate(
        [("●", TEAL, "Gross bp"), ("◆", RUST, "Net bp"), ("│", GRAY, "Shifted gross bp")]
    ):
        f.text(0.33 + 0.13 * j, 0.128, mark, fontsize=11, color=c)
        f.text(0.347 + 0.13 * j, 0.128, l, fontsize=9)
    footer(
        f,
        "A rising US equity market implies selling dollars into the hedge. The two London hours use active Dukascopy quotes and have their own coverage.",
        "One vote per date. Peer costs include both sides. Other intraday demand can coincide with the hedge. Sources  •  tests.csv and clock_checks.csv",
    )
    output(f, "03_hedge")


if __name__ == "__main__":
    table = pd.read_csv(OUT / "tests.csv")
    for plot in (heat, size, fixes):
        plot(table)
