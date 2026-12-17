"""USD gold, one rapid drawdown per record. Keep the fix and futures separate."""
from io import BytesIO
import json

import pandas as pd

from common import END, INK, NAVY, RED, TEAL, fetch, plt, save
from t05_australia import new_york

# The public file labels the later spot estimates separately. Exclude them.
FIX = ("https://raw.githubusercontent.com/vaibhavgit9210/mygoldfund/"
       "c5c39f56a06daba5f96de02c5347823e697751bb/history/gold_usd.csv")
RAW = "https://raw.githubusercontent.com/"
SPOT = (RAW + "bunqii/OANDA_XAUUSD_Gold/2dd0de91a82e3e95030a96551ce24690555be0c5/"
        "D/OANDA_XAUUSD_Gold_D_")
DECEMBER = (RAW + "ckamonkoson-cloud/Global_Market_Technical_Dashboard/"
            "8864f738173e27ce7729127d64fc8f534a66c3a7/site/data/assets/XAUUSD.json")
NEAR_CLOSE = RAW + "actg338/XAU/41cc15719568159c9970802bb5e06339101d7f19/data/xauusd.json"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
RBA = "https://www.rba.gov.au/speeches/2026/sp-ag-2026-12-15.html"


def episodes(px):
    """Strict highs reset the event. Warm up from 1968 for the December 1974 peak."""
    assert px.index.is_monotonic_increasing and px.index.is_unique and px.gt(0).all()
    rows = []
    record = 0
    for date, price in px.items():
        if price > record:
            record, peak, fired = price, date, False
        if fired or price > .90 * record or date > peak + pd.DateOffset(months=3):
            continue
        fired = True
        if date.year < 1975:
            continue
        row = dict(date=date, peak=peak, drop=100 * (price / record - 1))
        for m in (1, 3, 6):
            end = date + pd.DateOffset(months=m)
            # All episodes in this edition have six complete calendar months.
            if end > px.index[-1]:
                raise ValueError(f"Unmatured {date.date()} at {m} months")
            row[f"{m}m"] = 100 * (px.asof(end) / price - 1)
        row["new_high"] = px.loc[date:end].max() > record
        rows.append(row)
    return pd.DataFrame(rows).set_index("date")


def spot_gold():
    """Use 17 NY spot history, with a separately timestamped final, near-close quote."""
    series = []
    for year in (2000, 2010, 2020):
        url = SPOT + f"{year}-01-01_to_{year+9}-12-31.parquet"
        bars = pd.read_parquet(BytesIO(fetch(url)), engine="pyarrow")
        starts = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert("America/New_York")
        assert starts.dt.strftime("%H:%M:%S").eq("17:00:00").all()
        bars.index = starts.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
        series.append(bars.loc[bars.index.dayofweek < 5, "close"])
    base = pd.concat(series)
    assert base.index[-1] == pd.Timestamp("2026-12-10")
    # The 15 Dec daily candle in this snapshot was still open. Use only prior closes.
    snapshot = json.loads(fetch(DECEMBER))
    assert snapshot["source"] == "OANDA:XAUUSD" and snapshot["asOf"].startswith("2026-12-15")
    other = pd.Series(snapshot["bars"]["c"], index=pd.to_datetime(snapshot["bars"]["t"]))
    overlap = ((base / other - 1) * 10000).abs().dropna()
    assert len(overlap) >= 990 and overlap.max() < 5
    extra = other.loc["2026-12-11":"2026-12-14"]
    assert len(extra) == 2
    last = json.loads(fetch(NEAR_CLOSE))
    time = pd.Timestamp(last["fetched_at"]).tz_convert("America/New_York")
    assert last["source"].endswith("OANDA:XAUUSD") and time.strftime("%F %H:%M") == "2026-12-15 16:55"
    print("XAUUSD overlap n / maximum absolute difference (bp)", len(overlap), overlap.max())
    full = pd.concat([base, extra, pd.Series([last["price"]], index=[END])])
    assert full.index.is_unique and full.index.is_monotonic_increasing and full.gt(0).all()
    return full


def hourly(symbol):
    # UTC Jan 1, 2025 to Dec 16, 2026 exclusive. Drop live non-hourly quote rows.
    url = f"{YAHOO}{symbol}?period1=1735689600&period2=1797379200&interval=1h"
    data = json.loads(fetch(url))["chart"]["result"][0]
    idx = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    prices = pd.Series(data["indicators"]["quote"][0]["close"], index=idx).dropna()
    return prices.loc[prices.index == prices.index.floor("h")]


def local_close(hourly_prices, zone, hour):
    series = hourly_prices.tz_convert(zone)
    series = series[series.index.hour == hour - 1].copy()  # timestamp is the bar open
    series.index = series.index.tz_localize(None).normalize()
    series = series.loc["2025-01-01":END]
    assert series.index.is_unique and series.gt(0).all()
    return series[series.index.dayofweek < 5]


def correlations(gold, aud):
    pair = pd.concat({"gold": gold, "AUDUSD": aud}, axis=1).dropna()
    ret = pair.pct_change(fill_method=None)
    return ret.gold.rolling(60).corr(ret.AUDUSD).dropna()


def chart(events):
    fig, axes = plt.subplots(1, 4, figsize=(10, 4.55), width_ratios=[1, 1, 1, .63])
    fig.subplots_adjust(left=.135, right=.982, bottom=.05, top=.765, wspace=.09)
    fig.text(.012, .945, "Gold after a 10% fall within three months of a record",
             size=14, weight="bold", color=NAVY)
    fig.text(.012, .881, f"USD return from first breach   /   London PM fixes   /   "
             f"{len(events)} episodes, 1975–2026", color=INK, size=10.5)
    fig.text(.012, .795, "First breach", size=10, weight="bold")
    for k, ax in enumerate(axes):
        ax.set_axis_off()
        ax.set_ylim(len(events) - .45, -.55)
        for i, event in enumerate(events.index):
            if not i % 2:
                ax.axhspan(i - .48, i + .48, color="#F3F7FA", linewidth=0)
            if k == 0:
                ax.text(-.035, i, event.strftime("%d %b %Y"), transform=ax.get_yaxis_transform(),
                        va="center", ha="right", size=10, weight="bold" if i == len(events)-1 else "normal")
    for ax, m in zip(axes, [1, 3, 6]):
        ax.text(.5, 1.045, f"{m} month" + ("s" if m > 1 else ""),
                transform=ax.transAxes, ha="center", size=10, weight="bold")
        ax.set_xlim(-86, 121)
        ax.axvline(0, color="#A3B4C4", lw=1)
        for i, r in enumerate(events[f"{m}m"]):
            ax.barh(i, r, height=.52, color=TEAL if r >= 0 else RED)
            ax.text(r + (3 if r >= 0 else -3), i, f"{r:+.1f}%" if r else "0.0%",
                    ha="left" if r >= 0 else "right", va="center", size=9.5)
    ax = axes[-1]
    ax.text(.5, 1.045, "New high in 6m", transform=ax.transAxes,
            ha="center", size=10, weight="bold")
    for i, hit in enumerate(events.new_high):
        ax.text(.5, i, "Yes" if hit else "No", ha="center", va="center",
                color=TEAL if hit else INK, weight="bold" if hit else "normal", size=10)
    save(fig, "04_gold.png")


def main():
    data = pd.read_csv(BytesIO(fetch(FIX)), parse_dates=["date"]).set_index("date")
    pm = data.loc[data.source.eq("lbma"), "usd_oz"].loc[:END]
    assert pm.index[-1] == pd.Timestamp("2026-09-25")
    events = episodes(pm)
    moves = events[["1m", "3m", "6m"]]
    print(events.round(3).to_string())
    print(moves.agg(["count", "median", "mean", "min", "max"]).round(3))
    print("Positive", moves.gt(0).sum().to_dict(), "new highs", events.new_high.sum())
    print("Fix peak", pm.idxmax().date(), pm.max())

    gc, fx = hourly("GC%3DF"), hourly("AUDUSD%3DX")
    ny = local_close(gc, "America/New_York", 17)
    london = local_close(gc, "Europe/London", 15)
    recent = correlations(ny, local_close(fx, "America/New_York", 17))
    assert recent.index[-1] == ny.index[-1] == END
    print("NY 17:00 GC", len(ny), ny.idxmax().date(), ny.max(), END.date(),
          ny.iloc[-1], 100 * (ny.iloc[-1] / ny.max() - 1))
    # Compare overlapping prices without treating the basis as a spot return.
    last = pm.index[-1]
    print(last.date(), "PM fix, London 15h GC, NY 17h GC", pm[last], london[last], ny[last])
    after = gc.loc["2026-09-26":].tz_convert("America/New_York")
    after = after.loc[after.index < (END + pd.Timedelta(hours=17)).tz_localize("America/New_York")]
    print("Highest GC hourly close after the fix archive", after.max())
    spot = spot_gold()
    print("Gold spot, final quote at 16:55 NY", len(spot), spot.index[0].date(), spot.iloc[-1],
          "high", spot.idxmax().date(), spot.max(), "drawdown %", 100 * (spot.iloc[-1] / spot.max() - 1))
    assert spot.loc["2026-09-26":].max() < pm.max()
    history = correlations(spot, new_york())
    assert history.index[-1] == END
    print("NY 17h GC/AUD 60d", len(recent), recent.iloc[-1], recent.median(),
          "percentile", recent.le(recent.iloc[-1]).mean() * 100)
    print("NY spot/AUD 60d", history.index[0].date(), len(history), history.iloc[-1],
          history.median(), "percentile", history.le(history.iloc[-1]).mean() * 100)
    speech = fetch(RBA, timeout=120)
    assert b"36&nbsp;tonnes" in speech and b"kept all the proceeds in foreign" in speech
    print("RBA execution disclosure after Table 3", RBA)
    chart(events)


if __name__ == "__main__":
    main()
