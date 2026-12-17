"""CGB minus UST. Daily records and first breaks after three record-free months.

Requires pyarrow for the public FX archive. Snapshot links below are pinned to
the versions available before this scan. No onshore FX or ETF substitution.
"""
from io import BytesIO
import json

import numpy as np
import pandas as pd

from common import END, NAVY, TEAL, RED, BLUE, fetch, plt, save, treasury

RAW = "https://raw.githubusercontent.com/"
# Source notes: docs/DATA.md in the first project and 说明书.md in the second.
HISTORY = RAW + "Alkaizar/cn-index-valuation/ab04884fae8093519204498e8c91f9380672921a/data/"
CURVE = (RAW + "roll820724-crypto/bond-yield-curve/"
         "eef7d490997dcaeeec4104f2b3a163e845f6eca4/data_gov_ytm.json")
INDEX = (RAW + "angelky7/investment-lab/afacc53f471298a9a3deec3e1a4291189f1f5880/"
         "data/history/index_000300.json")
OFFSHORE = (RAW + "bunqii/OANDA_USDCNH_USDCNH/28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae/"
            "D/OANDA_USDCNH_USDCNH_D_2020-01-01_to_2029-12-31.parquet")
HOURS = ("https://query1.finance.yahoo.com/v8/finance/chart/CNH%3DX"
         "?period1=1793577600&period2=1797379200&interval=1h")


def dated(values):
    series = pd.Series(values, dtype=float)
    series.index = pd.to_datetime(series.index)
    return series.sort_index().loc[:END]


def china():
    """Cross-check the two separately maintained archives on every shared date."""
    early = dated(json.loads(fetch(HISTORY + "yield10y_history.json")))
    curve = json.loads(fetch(CURVE))
    ytm = pd.DataFrame(curve["rows"], columns=curve["terms"],
                       index=pd.to_datetime(curve["dates"]))["10Y"].loc[:END]
    diff_bp = ((early - ytm) * 100).abs().dropna()
    assert len(diff_bp) >= 4600 and diff_bp.max() < 1
    print("CGB overlap n / maximum absolute bp difference", len(diff_bp), diff_bp.max())
    cgb = pd.concat([early.loc["2006":"2007"], ytm]).rename("CGB")
    quote = json.loads(fetch(INDEX))
    assert quote["symbol"] == "000300" and quote["type"] == "index"
    csi = pd.Series(quote["prices"], index=pd.to_datetime(quote["dates"]), name="CSI300").loc[:END]
    check = dated(json.loads(fetch(HISTORY + "close_history.json"))["000300.SH"])
    diff = (csi - check).abs().dropna()
    assert len(diff) >= 2900 and diff.max() < 0.011
    print("CSI overlap n / maximum absolute point difference", len(diff), diff.max())
    return cgb, csi


def offshore():
    """OANDA D bars start at 17 NY on the previous calendar day, including Sundays."""
    bars = pd.read_parquet(BytesIO(fetch(OFFSHORE)), engine="pyarrow")
    opens = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert("America/New_York")
    assert opens.dt.strftime("%H:%M:%S").eq("17:00:00").all()
    bars.index = opens.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    assert (bars.index.dayofweek < 5).all() and bars.close.between(bars.low, bars.high).all()
    daily = bars.close.loc[:END]
    assert daily.index.max() == pd.Timestamp("2026-12-10")

    # Extend the archive with the final completed hourly bar to 17:00 New York.
    # Ignore all bars starting at or after the close and any overnight live snapshot.
    h = json.loads(fetch(HOURS))["chart"]["result"][0]
    assert h["meta"]["symbol"] == "CNH=X" and h["meta"]["dataGranularity"] in ("1h", "60m")
    times = pd.to_datetime(h["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    quotes = pd.Series(h["indicators"]["quote"][0]["close"], index=times).dropna()
    tail = quotes[quotes.index.strftime("%H:%M:%S") == "16:00:00"]
    tail.index = tail.index.tz_localize(None).normalize()
    tail = tail.loc[:END]
    assert tail.index[-1] == END
    gaps = ((daily / tail - 1) * 10000).abs().dropna()
    assert len(gaps) >= 20 and gaps.max() < 10
    print("CNH overlap n / maximum absolute bp difference", len(gaps), gaps.max())
    return pd.concat([daily, tail[tail.index > daily.index[-1]]]).rename("USDCNH")


def outcomes(prices, dates, next_close=False):
    """Exact-date base, first close on/after each calendar anniversary. No fill at cutoff."""
    entry = prices.reindex(dates)
    if next_close:
        # The same-day CSI close precedes the US yield observation. Keep end dates fixed.
        entry = prices.shift(-1).reindex(dates)
    out = {}
    for months in (1, 3):
        targets = dates + pd.DateOffset(months=months)
        end = prices.reindex(targets, method="bfill", tolerance=pd.Timedelta(days=10))
        end.index = dates
        out[f"{prices.name}_{months}m"] = (end / entry - 1) * 100
    return pd.DataFrame(out)


def plot(spread, later):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.8), width_ratios=[1.5, 1],
                               layout="constrained")
    a.set_title("10Y CGB minus UST  ·  bp")
    a.plot(spread.index, spread, color=NAVY, lw=1)
    a.axhline(0, color="#8EA1B2", lw=0.8)
    a.scatter(later.index, later.spread, color=RED, edgecolor="white", lw=.8,
              s=52, zorder=4, label=f"First breaks after 2006  ·  n = {len(later)}")
    ticks = pd.date_range("2006-01-01", "2026-01-01", freq="4YS")
    a.set_xticks(ticks, ticks.year)
    a.set_ylim(-410, 340)
    a.set_yticks(np.arange(-400, 301, 100))
    a.legend(loc="upper left", borderaxespad=.05, handletextpad=.25)
    a.annotate(f"15 Dec 2026   {spread.iloc[-1]:.1f} bp", (END, spread.iloc[-1]),
               xytext=(-96, 2), textcoords="offset points", ha="right",
               va="center", weight="bold", color=NAVY, size=10,
               arrowprops=dict(arrowstyle="-", color=NAVY, lw=.9))
    b.set_title("Three months after each break  ·  %")
    b.grid(False, axis="y")
    b.grid(True, axis="x")
    b.axvline(0, color=NAVY, lw=1)
    y = np.arange(len(later))
    for key, color, off in [("CSI300", BLUE, -.16), ("USDCNH", TEAL, .16)]:
        val = later[key + "_3m"]
        b.barh(y + off, val, .27, label=key, color=color)
        for j, v in enumerate(val):
            b.text(v - .25 if v < -3 else .55, j + off, f"{v:+.1f}",
                   va="center", ha="right" if v < -3 else "left", size=9, color=color)
    b.set_yticks(y, later.index.strftime("%b %Y"))
    b.set_ylim(len(later) - .45, -1.05)
    b.set_xlim(-16, 4)
    b.set_xticks([-15, -10, -5, 0])
    b.legend(ncols=2, loc="upper left", borderaxespad=.05, handlelength=1.3)
    save(fig, "06_china.png")


def main():
    cgb, csi = china()
    cnh = offshore()
    ust = treasury(10)
    for s in (cgb, ust, csi, cnh):
        assert s.index.is_unique and s.index.is_monotonic_increasing
        print(s.name, s.index[0].date(), s.index[-1].date(), s.iloc[-1])
    spread = ((cgb - ust) * 100).round(2).dropna().rename("spread")
    assert spread.index[-1] == END
    rank = spread.le(spread.iloc[-1]).sum()
    print("Spread / rank / n / percentile", spread.iloc[-1], rank, len(spread),
          100 * rank / len(spread))
    print("Trough / date / distance bp", spread.min(), spread.idxmin(), spread.iloc[-1] - spread.min())
    print("CGB sample low", cgb.min(), cgb.idxmin())
    lows = spread[spread < spread.cummin().shift()]
    dates = lows.index
    table = pd.concat([lows, outcomes(cnh, dates), outcomes(csi, dates)], axis=1)
    # Reset the clock at every record. Retain the mechanically seeded first run separately.
    previous = dates.to_series().shift()
    starts = table[previous.isna() | (dates > previous + pd.DateOffset(months=3))]
    later = starts.iloc[1:]
    print("Episode starts\n", starts.round(4).to_string())
    for label, rows in [("All days", table), ("After 2006", table.loc["2007":]),
                        ("All starts", starts), ("After initial run", later)]:
        print(label, len(rows), pd.DataFrame(dict(n=rows.count(), median=rows.median(),
                                                negative=(rows < 0).sum())).round(4))
    print("Next Shanghai close to original endpoints\n",
          outcomes(csi, later.index, next_close=True).median().round(4))
    plot(spread, later)


if __name__ == "__main__":
    main()
