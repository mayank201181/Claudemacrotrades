"""AUDUSD closing lows, policy and calendar returns. Requires xlrd, lxml and pyarrow."""
from io import BytesIO
import json

import numpy as np
import pandas as pd

from common import BLUE, END, NAVY, RED, TEAL, fetch, plt, save
from matplotlib.ticker import PercentFormatter

RBA = "https://www.rba.gov.au/statistics/"
RAW = "https://raw.githubusercontent.com/"
OANDA = (RAW + "bunqii/OANDA_AUDUSD_AUDUSD/50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba/"
         "D/OANDA_AUDUSD_AUDUSD_D_")
TAIL = ("https://query1.finance.yahoo.com/v8/finance/chart/AUDUSD%3DX"
        "?period1=1793577600&period2=1797379200&interval=1h")
CALENDAR = (RAW + "mayank201181/Claudemacrotrades/"
            "9c492b1e96c2f39b1d5a4889dfda5ce6fdcb38d5/countries/calendar.csv")
FORECAST = (RAW + "donchelladurai/trend-clock/"
            "9cc228063dc4a9ee04018b3997379a49fd99ccbd/data/ff_week.json")
TENORS = ["4w", "8w", "13w"]
REGIMES = [(1, "Hiking"), (0, "Holding"), (-1, "Cutting")]


def sydney():
    """RBA F11.1. The workbook Notes describe the local 16:00 mark."""
    frames = []
    for span in ("1987-1990", "1991-1994", "1995-1998", "1999-2002", "2003-2006",
                 "2007-2009", "2010-2013", "2014-2017", "2018-2022", "2023-current"):
        url = f"{RBA}tables/xls-hist/{span}.xls"
        fx = pd.read_excel(BytesIO(fetch(url)), sheet_name="Data", header=10,
                           usecols=[0, 1], index_col=0, parse_dates=[0])["FXRUSD"]
        fx = fx[~fx.isin(["CLOSED", "Closed"])]
        frames.append(pd.to_numeric(fx).dropna())
    s = pd.concat(frames).round(4).loc[:END]
    assert s.index.is_monotonic_increasing and s.index.is_unique and s.index[-1] == END
    return s


def new_york():
    """OANDA 17 NY weekdays. Use the hourly bar ending at 17 NY for the tail."""
    blocks = []
    for year in (2000, 2010, 2020):
        url = OANDA + f"{year}-01-01_to_{year + 9}-12-31.parquet"
        bars = pd.read_parquet(BytesIO(fetch(url)), engine="pyarrow")
        start = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert("America/New_York")
        assert start.dt.strftime("%H:%M:%S").eq("17:00:00").all()
        bars.index = start.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
        blocks.append(bars.loc[bars.index.dayofweek < 5, "close"])
    daily = pd.concat(blocks).loc["2005":END]  # Early files contain one-tick days.
    assert daily.index[-1] == pd.Timestamp("2026-12-10")
    data = json.loads(fetch(TAIL))["chart"]["result"][0]
    assert data["meta"]["symbol"] == "AUDUSD=X" and data["meta"]["dataGranularity"] in ("1h", "60m")
    times = pd.to_datetime(data["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    recent = pd.Series(data["indicators"]["quote"][0]["close"], index=times)
    recent = recent.at_time("16:00").dropna()
    recent.index = recent.index.tz_localize(None).normalize()
    overlap = ((daily / recent - 1) * 10000).abs().dropna()
    assert len(overlap) >= 25 and overlap.max() < 10
    print("Overlap n, max absolute basis difference in bp", len(overlap), overlap.max())
    tail = recent.loc["2026-12-11":END]
    assert tail.index.equals(pd.bdate_range("2026-12-11", END))
    s = pd.concat([daily, tail])
    assert s.index.is_unique and s.index.is_monotonic_increasing
    return s


def cash_rate():
    d = pd.read_html(BytesIO(fetch(RBA + "cash-rate/")), attrs={"id": "datatable"})[0]
    dates = pd.to_datetime(d.iloc[:, 0], format="%d %b %Y", errors="coerce")
    # Midpoint for the early target range. The first qualifying low is in 1991.
    targets = d.iloc[:, 2].str.split(" to ", expand=True).apply(pd.to_numeric, errors="coerce")
    s = pd.Series(targets.mean(axis=1).to_numpy(), index=dates).dropna().sort_index().loc[:END]
    assert s.index.is_unique and s.index[0].year == 1990 and s.index[-1].year == 2026
    return s


def events(fx, cash):
    """Compute the lookback and EACH forward return within the same fixing series."""
    prior = fx.rolling("364D", closed="left", min_periods=240).min()
    lows = fx.lt(prior)
    frame = pd.DataFrame({"spot": fx, "prior": prior, "run": ~lows.shift(fill_value=False)})
    for w in (4, 8, 13):
        frame[f"{w}w"] = (fx.shift(-5 * w) / fx - 1) * 100
    frame = frame.loc[lows].copy()
    frame["d_bp"] = ((cash.reindex(frame.index, method="ffill").to_numpy()
                     - cash.reindex(frame.index - pd.DateOffset(months=3),
                                    method="ffill").to_numpy()) * 100).round()
    return frame


def first_breaks(lows):
    # Clear the clock at every new low, including repeat lows during an episode.
    gap = lows.index.to_series().diff()
    return lows.loc[gap.isna() | (gap > pd.Timedelta(weeks=13))]


def season(fx):
    """Start years name December. Weekends use the last close on or before Dec 15."""
    month = fx.resample("ME").last()
    rows = []
    for y in range(2011, 2026):
        end = month.loc[f"{y + 1}-01-31"]
        rows.append([100 * (end / anchor - 1)
                     for anchor in (month.loc[f"{y}-11-30"], fx.asof(f"{y}-12-15"))])
    return pd.DataFrame(rows, index=range(2011, 2026), columns=["Dec–Jan", "Dec 15–Jan"])


def labour():
    cal = pd.read_csv(BytesIO(fetch(CALENDAR)))
    eligible = cal.loc[(cal.country == "Australia") & (cal.indicator == "employment")
                       & (cal.release_date > str(END.date()))].sort_values("release_date")
    row = eligible.iloc[0]
    date = pd.Timestamp(f"{row.release_date} {row.release_time_local}", tz=row.tz)
    week = json.loads(fetch(FORECAST))
    print("November labour release", date, date.tz_convert("Asia/Singapore"))
    print("Calendar source and vintage", week["source"], week["fetchedAt"])
    items = [event for event in week["events"]
             if event["country"] == "AUD" and pd.Timestamp(event["date"]) == date]
    assert {item["title"] for item in items} == {"Employment Change", "Unemployment Rate"}
    for item in items:
        print(item["title"], "forecast", item["forecast"], "prior", item["previous"])


def plot(first, seasonal):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 4.0), layout="constrained")
    a.set_title("AUDUSD 8w after a first 52w low  ·  1990–2026", fontsize=12, pad=33)
    a.grid(False)
    a.grid(axis="x")
    a.axvline(0, color=NAVY, lw=1)
    labels = []
    for i, (direction, label) in enumerate(REGIMES):
        data = first.loc[np.sign(first.d_bp) == direction, "8w"].sort_values()
        labels.append(f"{label}\nn = {len(data)}")
        y = 2 - i
        offsets = y + np.resize([-.14, .14, -.24, .24], len(data))
        a.scatter(data, offsets, s=46,
                  color=BLUE, alpha=.7, linewidths=0, label="Episode" if i == 0 else None)
        if direction == -1:
            a.annotate(f"{data.index[0]:%b %Y}", (data.iloc[0], offsets[0]),
                       xytext=(0, 10), textcoords="offset points", color=NAVY,
                       ha="center", fontsize=9)
        a.scatter([data.median()], [y], marker="D", color=NAVY, s=61, zorder=3,
                  edgecolor="white", linewidth=1, label="Median" if i == 0 else None)
    a.set_yticks([2, 1, 0], labels)
    a.set_xticks(np.arange(-20, 11, 5))
    a.set_xlim(-20, 12)
    a.set_ylim(-.55, 2.55)
    a.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0,
             handletextpad=.15, columnspacing=.9)
    a.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    b.set_title("Returns to January end  ·  December start year", fontsize=12, pad=33)
    b.axhline(0, color=NAVY, lw=1)
    full, rest = seasonal.iloc[:, 0], seasonal.iloc[:, 1]
    b.bar(full.index, full, width=.67, color=np.where(full > 0, TEAL, RED),
          label=f"From Nov end  ·  {(full > 0).sum()}/{len(full)} up")
    b.scatter(rest.index, rest, s=36, edgecolor="white", facecolor=NAVY, lw=.7, zorder=4,
              label=f"From 15 Dec  ·  {(rest > 0).sum()}/{len(rest)} up")
    for yr, val in full[full.abs() < .1].items():
        b.annotate(f"{val:+.2f}%", (yr, val), xytext=(5, 8), textcoords="offset points",
                   ha="center", fontsize=9, color=RED if val < 0 else TEAL)
    b.set_xticks(full.index[::2])
    b.set_ylim(-10, 8)
    b.set_yticks(np.arange(-8, 9, 4))
    b.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    handles, labels = b.get_legend_handles_labels()
    b.legend(handles[::-1], labels[::-1], loc="lower left", bbox_to_anchor=(0, 1.0),
             ncol=2, borderaxespad=0, columnspacing=.8, handletextpad=.4, handlelength=1.3)
    save(fig, "05_australia.png")


def main():
    syd, ny, cash = sydney(), new_york(), cash_rate()
    local = events(syd, cash).loc["1990":]
    lows = pd.concat([local.loc[:"2005"], events(ny, cash).loc["2006":]])
    assert lows.d_bp.notna().all() and lows.index[-1] == END
    episodes = first_breaks(lows)
    completed = episodes.dropna(subset=TENORS)
    assert episodes[TENORS].notna().sum().eq(len(completed)).all()
    print("Episode starts\n", episodes.round(5).to_string())
    print("Current run of records\n", lows.loc[episodes.index[-1]:].to_string())
    print("Latest decisions\n", cash.tail(4))
    print("AUDUSD since first low, %", 100 * (ny.iloc[-1] / episodes.spot.iloc[-1] - 1))
    for name, z in [("All", completed),
                    *[(name, completed[np.sign(completed.d_bp) == sign])
                      for sign, name in REGIMES],
                    ("First consecutive low", lows.loc[lows.run].dropna(subset=TENORS)),
                    ("Sydney throughout", first_breaks(local).dropna(subset=TENORS))]:
        print(name, len(z), z[TENORS].median().round(4).to_dict(),
              "8w gains", (z["8w"] > 0).sum())
    seasonal = season(ny)
    print(seasonal.round(4).to_string())
    for label, z in (("NY", seasonal), ("Sydney", season(syd))):
        print(label, len(z), "seasonal medians", z.median().round(4).to_dict(),
              "gains", (z > 0).sum().to_dict())
    labour()
    plot(completed, seasonal)


if __name__ == "__main__":
    main()
