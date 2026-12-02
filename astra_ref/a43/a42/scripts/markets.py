"""Keyless cash-market data adapters for A42. All close files use native quotation units."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from gold_spot import fetch_gold

START = date(2003, 1, 1)
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
EQUITIES = {
    "SPX": ("S&P 500", "^GSPC"), "NDX": ("Nasdaq-100", "^NDX"),
    "RTY": ("Russell 2000", "^RUT"), "N225": ("Nikkei 225", "^N225"),
    "HSI": ("Hang Seng", "^HSI"), "KOSPI": ("KOSPI Composite", "^KS11"),
    "NIFTY": ("NIFTY 50", "^NSEI"), "TAIEX": ("Taiwan Capitalization Weighted", "^TWII"),
    "ASX200": ("S&P/ASX 200", "^AXJO"), "SX5E": ("EURO STOXX 50", "^STOXX50E"),
    "FTSE": ("FTSE 100", "^FTSE"),
}
VOLATILITY = {
    "VIX": ("Cboe Volatility Index", "^VIX", "VIXCLS"),
    "VXN": ("Cboe Nasdaq-100 Volatility Index", "^VXN", "VXNCLS"),
    "OVX": ("Cboe Crude Oil ETF Volatility Index", "^OVX", "OVXCLS"),
}
ENERGY = {
    "WTI": ("WTI Cushing spot", "DCOILWTICO", "EIA daily spot assessment, USD/barrel"),
    "BRENT": ("Europe Brent spot FOB", "DCOILBRENTEU", "EIA daily spot assessment, USD/barrel"),
    "NATGAS": ("Henry Hub natural gas spot", "DHHNGSP", "EIA daily spot assessment, USD/MMBtu"),
}
TREASURY = {f"US{n}Y": (f"US Treasury constant maturity {n}Y", f"DGS{n}") for n in (2, 5, 10, 30)}
MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
ECB = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?format=csvdata&startPeriod=2003-01-01"
SYMBOLS = tuple(EQUITIES) + tuple(VOLATILITY) + tuple(ENERGY) + tuple(TREASURY) + ("EU10Y", "JP10Y", "XAUUSD")
FIELDS = "symbol name asset_class unit provider provider_symbol url session first_date last_date rows sha256 status error".split()


def get(url):
    for retry in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": UA}), timeout=23) as response:
                return response.read()
        except OSError:
            if retry == 2:
                raise
            time.sleep(0.5 * (retry + 1))


def yahoo_url(ticker, first, last):
    def midnight(day):
        return int(datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc).timestamp())
    # Pad one day on each side, then clip to exchange session dates after converting timestamps.
    return (f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker, safe='')}"
            f"?period1={midnight(first-timedelta(days=1))}&period2={midnight(last+timedelta(days=2))}&interval=1d")


def yahoo_series(ticker, as_of):
    url = yahoo_url(ticker, START, as_of)
    blob = json.loads(get(url))["chart"]["result"][0]
    exchange = ZoneInfo(blob["meta"]["exchangeTimezoneName"])
    if blob["meta"].get("symbol", "").casefold() != ticker.casefold():
        raise ValueError(f"Yahoo ticker mismatch for {ticker}")
    timestamps = blob["timestamp"]
    closes = blob["indicators"]["quote"][0]["close"]
    if len(closes) != len(timestamps):
        raise ValueError(f"Yahoo timestamp/close length mismatch for {ticker}")
    rows = {datetime.fromtimestamp(ts, exchange).date().isoformat(): value
            for ts, value in zip(timestamps, closes) if value is not None}
    return rows, url, f"Unadjusted cash index close on exchange-local date ({exchange.key})"


def fred_series(code):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}"
    table = csv.DictReader(io.StringIO(get(url).decode("utf-8-sig")))
    if code not in table.fieldnames:
        raise ValueError(f"FRED column missing for {code}")
    dates = table.fieldnames[0]
    rows = {r[dates]: float(r[code]) for r in table if r.get(code, "") not in ("", ".", "NA")}
    return rows, url


def eia_henry_hub():
    import xlrd
    url = "https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls"
    workbook = xlrd.open_workbook(file_contents=get(url))
    data = workbook.sheet_by_name("Data 1")
    if "Henry Hub" not in str(data.cell_value(2, 1)):
        raise ValueError("Unexpected EIA series header")
    rows = {}
    for day, value in zip(data.col(0), data.col(1)):
        if day.ctype == xlrd.XL_CELL_DATE and value.ctype == xlrd.XL_CELL_NUMBER:
            value_date = xlrd.xldate_as_datetime(day.value, workbook.datemode).date()
            rows[value_date.isoformat()] = float(value.value)
    return rows, url


def mof_series():
    urls = [MOF + "historical/jgbcme_all.csv", MOF + "jgbcme.csv"]
    rows = {}
    for url in urls:
        lines = get(url).decode("cp932", errors="replace").splitlines()
        table = csv.DictReader(lines[1:])
        if "10Y" not in table.fieldnames:
            raise ValueError("Japan MoF historical/current 10Y column missing")
        for record in table:
            if record["Date"][:1].isdigit() and record["10Y"] not in ("", "-"):
                day = datetime.strptime(record["Date"], "%Y/%m/%d").date().isoformat()
                rows[day] = float(record["10Y"])
    return rows, " | ".join(urls)


def fetch(symbol, as_of):
    unit, cls = "pct", "commodity"
    if symbol in EQUITIES or symbol in VOLATILITY:
        equity = symbol in EQUITIES
        name, ticker = (EQUITIES if equity else VOLATILITY)[symbol][:2]
        cls, provider = ("equity" if equity else "vol"), "Yahoo Finance"
        try:
            rows, url, session = yahoo_series(ticker, as_of)
            if len(rows) < 500:
                raise ValueError("incomplete cash index history")
        except (OSError, KeyError, IndexError, ValueError, TypeError):
            if equity:
                raise
            ticker, provider = VOLATILITY[symbol][2], "Cboe via FRED"
            rows, url = fred_series(ticker)
            session = "Daily Cboe spot implied-volatility index close; index points"
    elif symbol in ENERGY:
        name, ticker, session = ENERGY[symbol]
        if symbol == "NATGAS":
            provider, ticker = "US Energy Information Administration", "RNGWHHD"
            rows, url = eia_henry_hub()
        else:
            provider = "EIA via FRED"
            rows, url = fred_series(ticker)
    elif symbol in TREASURY:
        name, ticker = TREASURY[symbol]
        cls, unit, provider = "yield", "bp", "US Treasury via FRED"
        session = "Daily US Treasury constant-maturity par curve yield, percent per annum"
        rows, url = fred_series(ticker)
        if symbol == "US30Y":
            # Treasury discontinued publication during this interval.
            rows = {d: v for d, v in rows.items() if not ("2002-02-18" <= d < "2006-02-09")}
    elif symbol == "JP10Y":
        name, ticker, cls, unit, provider = "JGB 10Y constant maturity", "10Y", "yield", "bp", "Japan Ministry of Finance"
        session = "Japanese daily government bond curve observation; percent per annum"
        rows, url = mof_series()
    elif symbol == "EU10Y":
        name, ticker, cls, unit = "Euro area AAA 10Y spot yield", "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y", "yield", "bp"
        provider, url = "European Central Bank", ECB
        session = "ECB estimated AAA government zero-coupon yield, continuously compounded, percent per annum"
        table = csv.DictReader(io.StringIO(get(url).decode("utf-8-sig")))
        rows = {r["TIME_PERIOD"]: float(r["OBS_VALUE"]) for r in table if r["OBS_VALUE"]}
    elif symbol == "XAUUSD":
        name, ticker, provider = "Gold spot in US dollars per troy ounce", "68", "Investing.com"
        session = "OTC spot vendor daily close; clock time unverified; publisher session label"
        rows, urls = fetch_gold(as_of)
        url = " | ".join(urls)
    else:
        raise KeyError(symbol)
    return rows, dict(symbol=symbol, name=name, asset_class=cls, unit=unit, provider=provider,
                      provider_symbol=ticker, url=url, session=session)


def atomic_csv(path, names, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(names)
        writer.writerows(rows)
        tmp = handle.name
    os.replace(tmp, path)


def store_series(symbol, out, as_of):
    values, meta = fetch(symbol, as_of)
    rows = sorted((d, v) for d, v in values.items()
                  if START.isoformat() <= d <= as_of.isoformat() and math.isfinite(v))
    if not rows or len(rows) < 500:
        raise ValueError(f"{symbol} has only {len(rows)} eligible observations")
    # HTML, a partial response or a temporarily truncated vendor history must never replace a longer input.
    target = out / (symbol + ".csv")
    if target.exists():
        with target.open() as old:
            previous = list(csv.DictReader(old))
        if previous and (rows[-1][0] < previous[-1]["date"] <= as_of.isoformat()
                         or rows[0][0] > previous[0]["date"]):
            raise ValueError("new history truncated relative to the stored close file")
    atomic_csv(target, ("date", "close"), rows)
    meta.update(first_date=rows[0][0], last_date=rows[-1][0], rows=len(rows),
                sha256=hashlib.sha256(target.read_bytes()).hexdigest(), status="ok", error="")
    return meta


def build(out, sources, as_of):
    # A conservative global cut excludes all partial bars on the current UTC day.
    as_of = min(as_of, datetime.now(timezone.utc).date()-timedelta(days=1))
    def safe_run(symbol):
        try:
            return store_series(symbol, out, as_of)
        except Exception as e:
            return dict(symbol=symbol, status="failed", error=f"{type(e).__name__}: {e}")
    with ThreadPoolExecutor(max_workers=6) as workers:
        results = list(workers.map(safe_run, SYMBOLS))
    atomic_csv(sources, FIELDS, ([r.get(k, "") for k in FIELDS] for r in results))
    failures = [r for r in results if r["status"] == "failed"]
    if failures:
        raise RuntimeError(f"Source failures: {failures}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(timezone.utc).date()-timedelta(days=1))
    args = parser.parse_args()
    print(f"Wrote {len(build(args.out, args.sources, args.as_of))} market sources.")
