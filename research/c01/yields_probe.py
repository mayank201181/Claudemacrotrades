"""C01 public source feasibility checks. Never run for frozen replay."""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hybrid import market_sources as ms
from hybrid import transport

START = pd.Timestamp("2000-01-01", tz="UTC")
NOW = pd.Timestamp("2026-12-14T14:50:24Z")


def yahoo(ticker):
    return (
        ms.YAHOO
        + quote(ticker, safe="")
        + "?"
        + urlencode(
            {
                "interval": "1d",
                "period1": int(START.timestamp()),
                "period2": int((NOW + pd.Timedelta(days=1)).normalize().timestamp()),
            }
        )
    )


def stooq(symbol):
    return "https://stooq.com/q/d/l/?" + urlencode(
        {"s": symbol, "i": "d", "d1": START.strftime("%Y%m%d"), "d2": NOW.strftime("%Y%m%d")}
    )


SOURCES = {
    "rba_charts": "https://www.rba.gov.au/chart-pack/interest-rates.html",
    "rba_intl": "https://www.rba.gov.au/chart-pack/international-financial-markets.html",
    "boe_de_catalog": "https://www.bankofengland.co.uk/boeapps/database/FromShowColumns.asp?CategId=6&FromCategoryList=Yes&HighlightCatValueDisplay=German+government+bonds%2C+10+year&NewMeaningId=RGER10&Travel=NIxAZxI1x",
    "ecb_de_bonds": "https://data-api.ecb.europa.eu/service/data/IRS/D.DE.......?format=csvdata&lastNObservations=1",
    "ecb_de_fm": "https://data-api.ecb.europa.eu/service/data/FM/D.DE.....?format=csvdata&lastNObservations=1",
    "ecb_de_irs": "https://data-api.ecb.europa.eu/service/data/IRS/D.DE.....?format=csvdata&lastNObservations=1",
    "stooq_US10Y": stooq("10yusy.b"),
    "stooq_US2Y": stooq("2yusy.b"),
    "stooq_DE10Y": stooq("10ydey.b"),
    "stooq_JP10Y": stooq("10yjpy.b"),
    "stooq_UK10Y": stooq("10yuky.b"),
    "stooq_AU10Y": stooq("10yauy.b"),
    **{
        "treasury_" + str(y): ms.TREASURY + f"par-yield-curve-rates-{y}.csv"
        for y in ["1990-2023", *range(2024, NOW.year + 1)]
    },
    "yahoo_US10Y": yahoo("^TNX"),
    "tnx_clock": ms.YAHOO + quote("^TNX", safe="") + "?interval=60m&range=730d",
    "boe_workbook": "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip",
    "cboe_US10Y": "https://cdn.cboe.com/api/global/us_indices/daily_prices/TNX_History.csv",
    "fred_US2Y": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2",
    "mof_historical": ms.MOF + "historical/jgbcme_all.csv",
    "mof_current": ms.MOF + "jgbcme.csv",
    "rba_historical": "https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls",
    "rba_current": ms.RBA + "f2-data.csv",
    "boe_uk": "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
    + urlencode(
        {
            "csv.x": "yes",
            "Datefrom": START.strftime("%d/%b/%Y"),
            "Dateto": NOW.strftime("%d/%b/%Y"),
            "SeriesCodes": "IUDMNPY",
            "CSVF": "TN",
            "UsingCodes": "Y",
        }
    ),
}


def check(root, key, url):
    path = root / "probe" / key
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        return key, path.with_suffix(".json").read_text()
    host = urlparse(url).hostname
    try:
        r = requests.get(
            url,
            timeout=25,
            allow_redirects=False,
            headers={"User-Agent": transport.PLAIN_UA_HOSTS.get(host, transport.UA)},
        )
        meta = {
            "url": url,
            "status": r.status_code,
            "length": len(r.content),
            "sha256": hashlib.sha256(r.content).hexdigest(),
            "tested_utc": datetime.now(timezone.utc).isoformat(),
            "date": r.headers.get("Date", ""),
            "source_type": r.headers.get("Content-Type", ""),
        }
        path.write_bytes(r.content)
        path.with_suffix(".json").write_text(json.dumps(meta, sort_keys=True))
        return key, r.status_code, len(r.content)
    except requests.RequestException as e:
        return key, type(e).__name__, str(e)[:250]


def tnx_diagnostics(root):
    """Verify Yahoo's unadjusted instrument identity and presence of intraday ranges."""
    q = json.loads((root / "probe" / "yahoo_US10Y").read_bytes())["chart"]["result"][0]
    meta = q["meta"]
    print({k: meta[k] for k in ["symbol", "exchangeTimezoneName", "shortName", "instrumentType"]})
    t = (
        pd.to_datetime(q["timestamp"], utc=True, unit="s")
        .tz_convert(meta["exchangeTimezoneName"])
        .tz_localize(None)
        .normalize()
    )
    x = pd.DataFrame(q["indicators"]["quote"][0], index=t)
    x = x[x.index < NOW.normalize().tz_localize(None)]
    wick = (x.high > x[["open", "close"]].max(axis=1)) | (x.low < x[["open", "close"]].min(axis=1))
    print(
        pd.DataFrame({"all": x.close.notna(), "valid_range": x.high > x.low, "with_wick": wick})
        .groupby(x.index.year)
        .sum()
    )


def tnx_early_closes(root):
    """Compare observed intraday timestamps with recommended bond-market early closes."""
    import pandas_market_calendars as calendars

    q = json.loads((root / "probe" / "tnx_clock").read_bytes())["chart"]["result"][0]
    zone = "America/New_York"
    idx = pd.to_datetime(q["timestamp"], utc=True, unit="s").tz_convert(zone)
    valid = pd.notna(q["indicators"]["quote"][0]["close"]) & (idx.date < NOW.date())
    t = pd.Series(idx[valid], index=idx[valid].tz_localize(None).normalize())
    obs = pd.DataFrame(
        {
            "n": t.groupby(level=0).size(),
            "first": t.groupby(level=0).min().dt.strftime("%H:%M"),
            "last": t.groupby(level=0).max().dt.strftime("%H:%M"),
        }
    )
    for name in ["SIFMA_US", "CBOE_Equity_Options"]:
        spec = calendars.get_calendar(name)
        x = spec.schedule(obs.index.min(), obs.index.max())
        obs[name] = x.market_close.dt.tz_convert(zone).dt.strftime("%H:%M")
    print(obs.value_counts(dropna=False).head(35))
    print(obs.loc[obs["SIFMA_US"] != "17:30"].tail(20))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--diagnostics", action="store_true")
    p.add_argument("keys", nargs="*", help="Explicit source keys. Never needed on replay.")
    a = p.parse_args()
    for key in a.keys:
        print(*check(a.root, key, SOURCES[key]), flush=True)
    if a.diagnostics:
        tnx_diagnostics(a.root)
        tnx_early_closes(a.root)
