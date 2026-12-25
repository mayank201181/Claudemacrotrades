"""USD returns from the December 17 close or preceding DXY session, 2005–25.

python t6_usd.py                       # replay the dated ledger
python t6_usd.py --fetch [--cache DIRECTORY]   # refresh the public inputs
Uses pandas, requests and matplotlib. A fresh extraction also needs pyarrow.
Writes t6_annual.csv and ../charts/t6_usd.png without publishing raw vendor bars.
FX returns use units of foreign currency per USD. Each OANDA-labelled mark in
the ledger gives the start of the last observed one-minute bar before 17:00 NY.
The 14:15 CET marks are ECB fixes. All endpoints share the same DXY calendar.
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib.colors as colors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
NY = "America/New_York"
ASSETS = "DXY EUR JPY GBP AUD CNH KRW INR IDR SGD".split()
YEARS = range(2005, 2026)
DXY = ("https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB"
       "?period1=1133395200&period2=1797483600&interval=1d")
AUD = ("https://query1.finance.yahoo.com/v8/finance/chart/AUDUSD%3DX"
       "?period1=1796068800&period2=1797458400&interval=60m")
ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.{}.EUR.SP00.A"
       "?startPeriod=2005-12-01&endPeriod=2026-01-31&format=csvdata")
# Public OANDA-labelled community archives. Commits 11–12 Dec 2026.
# A file labelled 2020–29 is a decade partition, not a request for future marks.
SHAS = {
    "EURUSD": "9cf33603df4a6c66573fca4ffbeee03e5557c64c",
    "USDJPY": "4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5",
    "GBPUSD": "8d799c3d364597a6d1c4d706ca4b9953d18ade67",
    "AUDUSD": "50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba",
    "USDCNH": "28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae",
    "USDSGD": "6242d3f83b035e8a193c9d7e7e2d137d9e5850bf",
}


def fetch(cache, name, url):
    path = cache / name
    if not path.is_file():
        response = requests.get(url, timeout=150, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status_code}")
        path.write_bytes(response.content)
    return path


def dollar_index(cache):
    result = json.loads(fetch(cache, "DXY.json", DXY).read_bytes())["chart"]["result"][0]
    assert result["meta"]["symbol"] == "DX-Y.NYB" and result["meta"]["instrumentType"] == "INDEX"
    dates = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(NY)
    s = pd.Series(result["indicators"]["quote"][0]["close"], index=dates.tz_localize(None).normalize())
    # The response can append a live observation after period2. Keep closes only.
    s = s.loc[:'2026-12-16'].dropna().round(2)
    assert s.index.is_unique and s.index.is_monotonic_increasing and s.gt(0).all()
    return s[s.index.weekday < 5]


def current_context(cache, dxy):
    result = json.loads(fetch(cache, "AUDnow", AUD).read_bytes())["chart"]["result"][0]
    assert result["meta"]["symbol"] == "AUDUSD=X"
    times = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(NY)
    bars = pd.Series(result["indicators"]["quote"][0]["close"], index=times)
    for name, s in [("AUD/USD", bars.between_time("16:00", "16:00")), ("DXY", dxy)]:
        values = s.copy()
        if name == "AUD/USD":
            # Hour starting at 16:00 NY closes at the 17:00 cut.
            values.index = values.index.tz_localize(None).normalize()
        dates = ["2026-11-30", "2026-12-15", "2026-12-16"]
        marks = values.loc[dates]
        assert marks.gt(0).all()
        print(name, dict(zip(dates, marks.round(5))), "30 Nov to 16 Dec 2026 NY",
              round((marks.iloc[-1] / marks.iloc[0] - 1) * 100, 3), "%")


def sessions(s):
    calendar = {}
    for y in YEARS:
        dec = s.loc[f"{y}-12"].index
        jan = s.loc[f"{y+1}-01"].index
        start = dec[dec.day <= 17][-1]
        assert start.day >= 15 and dec[-1].day >= 29 and 13 <= jan[9].day <= 18
        calendar[y] = (start, dec[-1], jan[9])
    return calendar


def ecb_crosses(cache):
    legs = []
    for name, symbols in [("ECB", "IDR+USD"), ("ECBK", "KRW+INR")]:
        frame = pd.read_csv(fetch(cache, name, ECB.format(symbols)), parse_dates=["TIME_PERIOD"])
        assert set(frame.CURRENCY) == set(symbols.split("+"))
        assert frame.CURRENCY_DENOM.eq("EUR").all() and frame.UNIT_MULT.eq(0).all()
        legs.append(frame.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE"))
    eur = pd.concat(legs, axis=1)
    return eur[["KRW", "INR", "IDR"]].div(eur.USD, axis=0)


def oanda(cache, symbol, dates):
    name = f"OANDA_{symbol}_{symbol}"
    root = f"https://raw.githubusercontent.com/bunqii/{name}/{SHAS[symbol]}/"

    def bars(kind, span):
        filename = f"{name}_{kind}_{span}.parquet"
        frame = pd.read_parquet(fetch(cache, filename, f"{root}{kind}/{filename}"),
                                columns=["time", "close", "volume"])
        index = pd.to_datetime(frame.time, unit="s", utc=True).dt.tz_convert(NY)
        frame = frame.set_index(index)
        assert frame.index.is_unique and frame.index.is_monotonic_increasing
        return frame.loc[frame.volume.gt(0), "close"]

    # 17:00 NY stamps correspond to the START of the FX bar. Verify every close
    # against the last minute traded by the cut, including early holiday finishes.
    decades = sorted(set((dates.year // 10) * 10))
    daily = pd.concat([bars("D", f"{a}-01-01_to_{a+9}-12-31") for a in decades])
    assert (daily.index.hour == 17).all() and (daily.index.minute == 0).all()
    daily.index = daily.index.tz_localize(None).normalize() + pd.Timedelta(days=1)
    marks = {}
    for month in dates.to_period("M").unique():
        # Only December and January. Both have 31 calendar days.
        minutes = bars("1", f"{month}-01_to_{month}-31").between_time("00:00", "16:59")
        for day in dates[dates.to_period("M") == month]:
            last = minutes.loc[day.strftime("%Y-%m-%d")]
            assert last.iloc[-1] == daily.loc[day] > 0, (symbol, day)
            marks[day] = last.index[-1].strftime("%H:%M")
    return daily.reindex(dates), pd.Series(marks)


def scan(cache):
    dxy = dollar_index(cache)
    calendar = sessions(dxy)
    dates = pd.DatetimeIndex([date for triple in calendar.values() for date in triple])
    quotes = pd.DataFrame({"DXY": dxy.reindex(dates)})
    clock = pd.DataFrame({"DXY": "daily"}, index=dates)
    sources = {"DXY": ("Yahoo ICE", "DX-Y.NYB", "NY")}
    for ccy, s in ecb_crosses(cache).items():
        quotes[ccy] = s.reindex(dates)
        clock[ccy] = "14:15"
        sources[ccy] = ("ECB reference", f"{ccy}_per_EUR / USD_per_EUR", "CET")
    for symbol in SHAS:
        ccy = symbol.replace("USD", "")
        # Offshore CNH archive begins in February 2011, after the 2010 season.
        applicable = dates[dates >= "2011-12-01"] if ccy == "CNH" else dates
        price, clock[ccy] = oanda(cache, symbol, applicable)
        quotes[ccy] = 1 / price if symbol.endswith("USD") else price
        sources[ccy] = ("OANDA-labelled", "1/" + symbol if symbol.endswith("USD") else symbol, "NY")

    rows = []
    for y, triple in calendar.items():
        for ccy in ASSETS:
            start, end, jan = quotes.loc[list(triple), ccy]
            unavailable = ccy == "CNH" and y < 2011
            if unavailable:
                assert pd.isna([start, end, jan]).all()
            else:
                assert min(start, end, jan) > 0 and np.isfinite([start, end, jan]).all()
            rows.append([
                y, ccy, *[day.date() for day in triple],
                100 * (end / start - 1), 100 * (jan / start - 1),
                *sources[ccy], *clock.loc[list(triple), ccy],
                "pre-archive" if unavailable else "observed",
            ])
    frame = pd.DataFrame(rows, columns=[
        "entry_year", "USD_vs_or_index", "entry", "dec_last", "jan_10",
        "usd_to_dec_last_pct", "usd_to_jan_10_pct", "source", "USD_quote", "timezone",
        "entry_mark", "dec_last_mark", "jan_10_mark", "status",
    ])
    assert frame.shape[0] == 210 and frame.usd_to_dec_last_pct.count() == 204
    assert frame.usd_to_jan_10_pct.count() == 204
    current_context(cache, dxy)
    return frame


def panel(frame, key):
    return frame.pivot(index="USD_vs_or_index", columns="entry_year", values=key).loc[ASSETS]


def report(table):
    return pd.DataFrame({
        "n": table.count(axis=1), "USD_down": table.lt(0).sum(axis=1),
        "median": table.median(axis=1), "mean": table.mean(axis=1),
        "median_fall": table.where(table < 0).median(axis=1),
        "median_rise": table.where(table > 0).median(axis=1),
    }).round(4)


def chart(panels):
    navy, muted = "#142E46", "#4B6375"
    teal, amber = "#00766E", "#AF520F"
    palette = colors.LinearSegmentedColormap.from_list(
        "USD", [teal, "#8CCEC1", "#F7F8F8", "#F5C78A", amber], N=501)
    norm = colors.Normalize(-2.5, 2.5, clip=True)
    fig = plt.figure(figsize=(15, 9.4), dpi=120, facecolor="white")

    def label(x, y, txt, size, color=navy, weight="normal", align="left"):
        fig.text(x, y, txt, color=color, fontsize=size, weight=weight, ha=align, va="center")

    label(.025, .961, "USD had its largest median fall against AUD in both windows", 19, weight="bold")
    label(.025, .92, "Median and annual USD returns in basis points  ·  Columns show the December entry year", 11, muted)
    label(.763, .955, "■  USD weaker", 11, teal, "bold")
    label(.894, .955, "■  Stronger", 11, amber, "bold")

    def bp(value):
        if pd.isna(value):
            return "—"
        if abs(value) < .005:
            return f"{value * 100:+.1f}".replace("-", "−")
        return f"{value * 100:+.0f}".replace("-", "−")

    for (horizon, table), top in zip(panels, [.80, .395]):
        label(.025, top+.062, f"17 Dec close (or prior DXY session)  →  {horizon}", 13, weight="bold")
        ax = fig.add_axes([.077, top-.315, .782, .315])
        ax.imshow(table, cmap=palette, norm=norm, aspect="auto", interpolation="none")
        ax.set_axis_off()
        for c, year in enumerate(YEARS):
            label(.077 + .782*(c+.5)/len(YEARS), top+.019, str(year), 9, muted, "bold", "center")
        for x, txt in [(.895, "Median"), (.958, "USD ↓")]:
            label(x, top+.019, txt, 9.5, muted, "bold", "center")
        for i, (ccy, row) in enumerate(table.iterrows()):
            yy = top - .315*(i+.5)/len(ASSETS)
            label(.025, yy, ccy + ("*" if ccy in ("KRW", "INR", "IDR") else ""), 10, weight="bold")
            for j, v in enumerate(row):
                text_color = "white" if abs(v) >= 1.90 else muted if pd.isna(v) else navy
                ax.text(j, i, bp(v), ha="center", va="center", fontsize=9, color=text_color)
            median = row.median()
            label(.895, yy, bp(median), 10, teal if median < 0 else amber, "bold", "center")
            label(.958, yy, f"{row.lt(0).sum()}/{row.count()}", 10, navy, "bold", "center")
        for x in np.arange(.5, len(YEARS), 1):
            ax.axvline(x, color="white", lw=1)
        for y in np.arange(.5, len(ASSETS), 1):
            ax.axhline(y, color="white", lw=1)
    label(.025, .048, "DXY trading dates for all rows  ·  OANDA-labelled FX closes by 17:00 New York, sometimes earlier  ·  *ECB 14:15 CET reference crosses", 10, muted)
    label(.025, .022, "ICE index via Yahoo  ·  Offshore CNH from 2011, dashes indicate unavailable data  ·  Colour saturates at ±250 bp  ·  Spot only, no carry", 10, muted)
    fig.savefig(HERE.parent / "charts" / "t6_usd.png")
    plt.close(fig)


def main(cache):
    ledger = HERE / "t6_annual.csv"
    if cache:
        cache.mkdir(exist_ok=True, parents=True)
        scan(cache).to_csv(ledger, index=False, float_format="%.6f")
    frame = pd.read_csv(ledger)
    assert len(frame) == 210 and not frame.duplicated(["entry_year", "USD_vs_or_index"]).any()
    assert frame.status.eq("observed").sum() == 204
    panels = [("final DXY close of December", panel(frame, "usd_to_dec_last_pct")),
              ("10th DXY close of the following January", panel(frame, "usd_to_jan_10_pct"))]
    for horizon, table in panels:
        print(f"17 Dec close or prior DXY session to {horizon}")
        print(report(table).to_string())
    chart(panels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Rebuild from public sources")
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    if args.fetch and not args.cache:
        with TemporaryDirectory() as scratch:
            main(Path(scratch))
    else:
        main(args.cache)
