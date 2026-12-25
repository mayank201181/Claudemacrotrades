"""D02 / 02. S&P 500 lows conditional on VIX and ICE BofA US HY OAS.

All cutoffs and leads use the cash equity trading calendar. Credit is assigned
to its observation date, even though its publication can lag the equity close.
"""
from io import BytesIO

import numpy as np
import pandas as pd

from common import END, NAVY, RED, TEAL, fetch, plt, save, treasury, yahoo
from matplotlib.ticker import PercentFormatter

# Public research snapshots, each pinned to the version available on scan day.
BASE = "https://raw.githubusercontent.com/"
HISTORY = BASE + "VolumeQuant/voo-signal/33b538740ca46485e5eac1b555f8489d2cecf204/hy_history.csv"
UPDATE = (BASE + "raylia529/market-indicators-dashboard/"
          "3e7dde0dc0868a5e038cdeb25695b6225897b4fc/data/hy_oas.csv")
CROSSCHECK = (BASE + "Shrajal333/Market_Timing/"
              "410ee02136697426aa3b6d2e36c434412ac36299/BAMLH0A0HYM2.xlsx")


def high_yield():
    """BAMLH0A0HYM2 in bp. Avoid the dashboard's conflicting 2021–23 backfill."""
    def read(url):
        reader = pd.read_excel if url.endswith(".xlsx") else pd.read_csv
        x = reader(BytesIO(fetch(url)), index_col=0, parse_dates=[0]).iloc[:, 0]
        if not x.index.is_unique or not x.index.is_monotonic_increasing:
            raise ValueError(f"Check dates in {url}")
        return pd.to_numeric(x, errors="coerce").dropna().mul(100).round().loc[:END]

    history, update, vintage = map(read, (HISTORY, UPDATE, CROSSCHECK))
    # The 2024 workbook agrees with the long archive during the disputed years.
    # These are checks on transcription, not independent market observations.
    for check in (update.loc[:"2006"], vintage, update.loc["2024":]):
        a, b = history.align(check, join="inner")
        if len(a) < 700 or not a.eq(b).all():
            raise ValueError("BAMLH0A0HYM2 archive check failed")
        print(f"HY matched {len(a)} shared observations, {a.index[0]:%F} to {a.index[-1]:%F}")
    return pd.concat([history, update.loc[update.index > history.index[-1]]])


def scan(spx, vix, hy, ust2):
    x = pd.DataFrame(index=spx.index)
    x["SPX"] = spx
    x["prior_min"] = spx.rolling(126).min().shift()
    x["VIX"] = vix
    x["HY"] = hy  # Equity sessions only, no weekend accruals or imputed closes.
    x["HY_1m_ago"] = x.HY.shift(21)
    x["dHY"] = x.HY - x.HY_1m_ago
    x["d2y"] = ust2.reindex(x.index).mul(100).round().diff(5)
    for w in (1, 4, 8):
        x[f"SPX_{w}w"] = (spx.shift(-5 * w) / spx - 1) * 100
    x["HY_4w"] = x.HY.shift(-20)
    x["dHY_4w"] = x.HY_4w - x.HY
    # The lowest close of sessions t+1 through t+40, relative to the entry close.
    x["worst_8w"] = (spx.rolling(40).min().shift(-40) / spx - 1) * 100
    lows = x.loc[(x.index.year >= 1997) & (spx < x.prior_min) & x.VIX.between(22, 30)]
    hits = lows.loc[lows.dHY >= 50].copy()
    dates = x.index.get_indexer(hits.index)
    hits["first"] = np.diff(dates, prepend=-41) > 40
    return x, lows, hits


def summary(hits):
    rows = []
    for label, z in [("All days", hits), ("2y fell", hits[hits.d2y < 0]),
                     ("2y rose", hits[hits.d2y > 0]), ("2y flat", hits[hits.d2y == 0]),
                     ("First", hits[hits["first"]])]:
        metrics = ["SPX_1w", "SPX_4w", "SPX_8w", "HY_4w", "dHY_4w"]
        rows.append({"Group": label, "n": len(z), **z[metrics].median().to_dict(),
                     "5% lower": z.worst_8w.le(-5).sum(), "Up at 8w": z.SPX_8w.gt(0).sum()})
    return pd.DataFrame(rows).set_index("Group")


def chart(z):
    fig, ax = plt.subplots(figsize=(10, 4.6), layout="constrained")
    row = np.arange(len(z))
    ax.grid(False)
    ax.grid(axis="x")
    ax.axvline(0, lw=1, color=NAVY)
    ax.axvline(-5, lw=1.2, color=RED, linestyle="--")
    ax.hlines(row, z.worst_8w, z.SPX_8w, color="#A4B9CA", lw=2.2)
    ax.scatter(z.worst_8w, row, s=85, facecolors="white", edgecolors=RED, lw=1.8,
               label="Lowest close in weeks 1–8", zorder=3)
    ax.scatter(z.SPX_8w, row, s=36, color=TEAL, label="Week 8 close", zorder=4)
    for y, (low, end) in enumerate(zip(z.worst_8w, z.SPX_8w)):
        for value, color, dx, align in [(low, RED, -9, "right"), (end, TEAL, 8, "left")]:
            ax.annotate(f"{value:+.1f}", (value, y), xytext=(dx, 0), textcoords="offset points",
                        ha=align, va="center", fontsize=9, color=color,
                        bbox=dict(facecolor='white', edgecolor='none', pad=0.6))
    ax.set_yticks(row, z.index.strftime("%d %b %Y"))
    ax.set_ylim(len(z) - 0.4, -0.75)
    ax.set_xlim(-26, 13)
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.set_title(f"S&P 500 returns after the first qualifying low  ·  1997–2026  ·  n = {len(z)}",
                 pad=34)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0,
              handletextpad=0.3)
    save(fig, "02_credit.png")


def main():
    spx, vix = (yahoo(t).round(2) for t in ("^GSPC", "^VIX"))
    hy, ust2 = high_yield(), treasury(2)
    x, lows, hits = scan(spx, vix, hy, ust2)
    # Do not quote a single n for horizons or a rate split if coverage changes.
    if (x.index[-1] != END or x.loc["1997":, "VIX"].isna().any()
            or lows.loc[lows.index < END, "dHY"].isna().any() or hits.isna().any().any()):
        raise ValueError("Recheck historical coverage and denominators")
    print(x.loc[[x.index[-22], x.index[-6], hy.index[-1], END]].round(2).to_string())
    print("OAS required on last day (bp)", x.HY_1m_ago.iloc[-1] + 50)
    print("Minimum historical entry OAS (bp)", hits.HY.min())
    print("First lows, median worst close by 8w (%)", hits.loc[hits["first"], "worst_8w"].median())
    for column in ("VIX", "HY"):
        sample = x.loc["1997":, column].dropna()
        print(column, "as of", sample.index[-1].date(), "n", len(sample),
              "percentile", (sample <= sample.iloc[-1]).mean() * 100)
    # At the cutoff USD HY was published through t−1 only. This comparison
    # shifts the full 21-session change, leaving the requested screen untouched.
    prior_change = x.dHY.shift().reindex(lows.index)
    assert prior_change.notna().all()
    lag = lows.loc[prior_change.ge(50) & (lows.index < END)]
    assert lag.worst_8w.notna().all()
    print("Last available OAS change (bp)", prior_change.iloc[-1],
          "prior-session screen: days, 5% undercuts, minimum prior OAS (bp)",
          len(lag), lag.worst_8w.le(-5).sum(), x.HY.shift().reindex(lag.index).min())
    print("Undercuts by year", hits[hits.worst_8w <= -5].index.year.value_counts().to_dict())
    print(hits.round(3).to_string())
    print(summary(hits).round(2).to_string())
    chart(hits[hits["first"]])


if __name__ == "__main__":
    main()
