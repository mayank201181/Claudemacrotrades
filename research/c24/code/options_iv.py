"""Source and clock checks for public implied volatility. No outcome data."""
from __future__ import annotations

import csv
from datetime import datetime
from io import BytesIO, StringIO
import json
from urllib.parse import quote

import exchange_calendars as xc
import numpy as np
import openpyxl
import pandas as pd

if __package__:
    from .options_fetch import CUTOFF, WORK
else:
    from options_fetch import CUTOFF, WORK

from scripts.scanner.scanner import us_federal_holidays

NY = "America/New_York"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
BIS = "https://www.bis.org/publications/"
CBOE = "https://cdn.cboe.com/resources/indices/governance/Volatility_Index_Methodology_"
NIKKEI = "https://indexes.nikkei.co.jp/nkave/"
FRED = ("https://raw.githubusercontent.com/dyzchina/ftei-spectral-entropy/"
        "73e63f38675cfcd13b4a2347a41c7eebea1446fa/data/raw/")
# Ticker -> market, annualisation tenor, identity text, first usable, last, basis.
# For a launch stated only as a year/month, enter in the following year/month.
INDICES = {
    "VIX": ("SPX", 30, "volatility index", "2003-09-22", CUTOFF, "SPX strip"),
    "VIX9D": ("SPX", 9, "9 day", "2013-11-01", CUTOFF, "SPX short strip"),
    "VIX1D": ("SPX", 1, "1-day", "2023-04-24", CUTOFF, "SPXW business-day strip"),
    "VXN": ("NDX", 30, "nasdaq 100", "2001-02-01", CUTOFF, "NDX strip"),
    "GVZ": ("GOLD", 30, "gold", "2009-01-01", CUTOFF, "GLD ETF proxy for gold"),
    "OVX": ("WTI", 30, "crude oil", "2009-01-01", CUTOFF, "USO ETF proxy for WTI"),
    "VVIX": ("VIX", 30, "vix volatility", "2014-02-01", CUTOFF, "VIX option forward vs spot index"),
    "VXSLV": ("SILVER", 30, "silver", "2025-06-16", CUTOFF, "SLV ETF proxy for silver"),
    "VXUNG": ("NATGAS", 30, "natural gas", "2025-06-16", "2026-12-04", "UNG ETF proxy for gas"),
    "INDIAVIX": ("NIFTY", 30, "india vix", "2008-04-01", CUTOFF, "NIFTY options"),
}
# The minute at which the selected hourly bar *starts* is its cut less
# this duration. WCB and NSE truncate their terminal buckets at cash close.
CASH_LENGTH = {
    "VIX": 60, "VIX1D": 30, "VIX9D": 30, "VXN": 30, "INDIAVIX": 15,
    "GVZ": 60, "OVX": 60, "VXUNG": 60, "VXSLV": 60,
}
# Minutes before 16:00 NY. A bar ending 13:30 would overrun 13:25 silver.
BEFORE_CASH = {"GVZ": 150, "OVX": 90, "VXUNG": 90, "VXSLV": 210}
BIS_BOOKS = {
    "Sep24": "statistics-qt2409a-data_1.xlsx",
    "Dec24": "statistics-qt2412a-data_0.xlsx",
    "Mar26": "statistics-qt2603a-data_1.xlsx",
}


def us_closes():
    cal = xc.get_calendar("XNYS", start="2000-01-01", end="2026-12-31")
    result = cal.schedule["close"].dt.tz_convert(NY).loc[:CUTOFF]
    result.index = result.index.strftime("%Y-%m-%d")
    if not set(result.dt.strftime("%H:%M")).issubset({"13:00", "16:00"}):
        raise ValueError("Unrecognised US close")
    return result


def marks(symbol, closes):
    """End of a fully observed bar at or before each underlying's close."""
    if symbol == "INDIAVIX":
        cal = xc.get_calendar("XBOM", start="2000-01-01", end="2026-12-31")
        result = cal.schedule["close"].dt.tz_convert("Asia/Kolkata").loc[:CUTOFF]
        result.index = result.index.strftime("%Y-%m-%d")
        return result.loc[(result.dt.weekday < 5) & (result.dt.strftime("%H:%M") == "15:30")]
    if symbol not in BEFORE_CASH:
        return closes
    # On XNYS short days take no commodity bar ending later than 12:30.
    # For metals take 11:30, also prior to the shortened COMEX settlement.
    early = 90 if symbol in {"GVZ", "VXSLV"} else 30
    mins = np.where(closes.dt.hour == 13, early, BEFORE_CASH[symbol])
    return closes - pd.to_timedelta(mins, unit="m")


def daily(data, symbol, interval):
    """Use a daily timestamp as a venue date only, never as the release hour."""
    info = data["meta"]
    if (info["symbol"] != "^" + symbol or info["dataGranularity"] != interval
            or info["instrumentType"] != "INDEX"):
        raise ValueError(f"Identity, type or interval mismatch for {symbol}")
    if symbol != "MOVE" and INDICES[symbol][2] not in info["longName"].lower():
        raise ValueError(f"Wrong name for {symbol}")
    stamps = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    stamps = stamps.tz_convert(info["exchangeTimezoneName"])
    idx = stamps.strftime("%Y-%m-%d") if interval == "1d" else stamps
    raw = pd.Series(data["indicators"]["quote"][0]["close"], index=idx).dropna()
    vals = raw.loc[(raw > 0) & np.isfinite(raw)]
    if vals.empty or not vals.index.is_unique or not vals.index.is_monotonic_increasing:
        raise ValueError(f"Empty, unordered or duplicated {symbol} {interval}")
    return vals


def yahoo(inputs, symbol, interval="1d"):
    params = {"1d": "period1=946684800&period2=1798156800&interval=1d",
              "1h": "interval=1h&range=729d", "5m": "interval=5m&range=59d"}
    url = YAHOO + quote("^" + symbol, safe="") + "?" + params[interval]
    purpose = {"1d": "index close", "1h": "cash-cut bar", "5m": "clock check"}[interval]
    if symbol == "MOVE":
        purpose = "overlap audit and explicitly labelled extension only"
    source = inputs.get(f"Yahoo {symbol} {interval}", url, purpose)
    data = json.loads(source)["chart"]["result"][0]
    return daily(data, symbol, interval)


def at_cash(series, symbol, closes, five=False):
    mins = 5 if five else CASH_LENGTH[symbol]
    start = pd.DatetimeIndex(closes) - pd.Timedelta(minutes=mins)
    return pd.Series(series.reindex(start).to_numpy(), index=closes.index).dropna()


def verify_cash(hourly, five, official, early_dates):
    paired = pd.DataFrame({"hour": hourly, "five": five, "daily": official}).dropna()
    if len(paired) < 20 or not np.allclose(paired.hour, paired.five, atol=1e-5, rtol=0):
        raise ValueError("Terminal hourly mark not verified at the cash cutoff")
    same = np.isclose(paired.hour, paired.daily, atol=1e-5, rtol=0)
    if same.mean() >= 0.5:
        raise ValueError("Unable to distinguish the official close from the cash mark")
    return {"qa_n": len(paired), "qa_match": len(paired),
            "same_as_later_daily": int(same.sum()),
            "qa_early": int(paired.index.isin(early_dates).sum())}


def frame(symbol, market, vals, cut, basis, tenor=30, zone=NY):
    vals = vals.dropna().sort_index().loc["2000-01-01":CUTOFF]
    if vals.empty or (vals <= 0).any() or not np.isfinite(vals).all() or not vals.index.is_unique:
        raise ValueError(f"Invalid {symbol} dates or levels")
    table = pd.DataFrame({"date": vals.index, "iv": vals.values}, index=vals.index)
    for k, v in [("index", symbol), ("market", market), ("zone", zone), ("cut", cut),
                 ("tenor", tenor), ("basis", basis)]:
        table[k] = v
    if table.isna().any().any():
        raise ValueError(f"Missing clock or source in {symbol}")
    return table[["index", "market", "date", "zone", "cut", "iv", "tenor", "basis"]].reset_index(drop=True)


def stale_marks(values):
    """Quarantine from the third identical print, using only past marks."""
    return values.eq(values.shift()) & values.eq(values.shift(2))


def bis_series(wb, sheet, day_col, value_col, expected, start=10, header=7):
    """Read a named BIS graph only after verifying the instrument label."""
    ws = wb[sheet]
    label = str(ws.cell(header, value_col).value).lower()
    if not expected or expected.lower() not in label:
        raise ValueError(f"Changed BIS columns at {sheet}: {label}")
    data = {}
    for row in ws.iter_rows(min_row=start, values_only=True):
        date, value = row[day_col-1], row[value_col-1]
        if value is None or value == "":
            continue
        if isinstance(date, str):
            date = datetime.strptime(date, "%d.%m.%Y")
        if not isinstance(date, datetime) or not isinstance(value, (int, float)):
            raise ValueError(f"Bad BIS observation at {sheet}")
        stamp = date.date().isoformat()
        if stamp in data:
            raise ValueError(f"Duplicate BIS date at {sheet}")
        data[stamp] = float(value)
    return pd.Series(data).sort_index()


def nikkei(inputs):
    raw = inputs.get("Nikkei VI", NIKKEI + "historical/nikkei_stock_average_vi_daily_en.csv",
                     "Nikkei 225 VI direct history")
    rows = csv.reader(StringIO(raw.decode("cp932")))
    if next(rows)[:2] != ["Date of Data", "Close"]:
        raise ValueError("Bad Nikkei header")
    by_date = {}
    for r in rows:
        if len(r) < 2:
            continue
        d = datetime.strptime(r[0], "%Y/%m/%d").date().isoformat()
        if d in by_date:
            raise ValueError("Duplicate Nikkei VI")
        if d <= CUTOFF:
            by_date[d] = float(r[1])
    return pd.Series(by_date).sort_index()


def euro(inputs, closes):
    filename = "EVZCLS.csv"
    manifest = json.loads(inputs.get("FRED archive manifest", FRED + "MANIFEST_placebo.json",
                                     "Cboe EVZ via dated FRED research archive"))
    meta, = [r for r in manifest["items"] if r["path"] == filename]
    raw = inputs.get("EVZ", FRED + filename, "Cboe EuroCurrency ETF volatility index via FRED")
    data = pd.read_csv(BytesIO(raw), dtype={"Date": str}).set_index("Date").EVZCLS
    if (meta["source"] != "fred" or meta["series_id"] != "EVZCLS" or len(data) != meta["rows"]
            or data.index.min() != meta["first_date"] or data.index.max() != meta["last_date"]
            or not data.index.is_monotonic_increasing):
        raise ValueError("EVZ archive manifest mismatch")
    return data.loc["2009-01-01":"2025-01-24"].reindex(closes.index).dropna()


def move(inputs, books, closes):
    source = [
        ("Sep24", "Overview_Graph\xa04", 13, 15),
        ("Dec24", "Gr4_Overview", 2, 3),
        ("Mar26", "Overview Graph\xa05", 8, 9),
    ]
    # A mislabeled metadata field is not an identification. Check against dated
    # BIS levels in separate historical windows before using a vendor extension.
    vendor = yahoo(inputs, "MOVE")
    holidays = {d.isoformat() for y in range(2000, 2027) for d in us_federal_holidays(y)}
    valid = closes.index.difference(holidays)
    data, notes, audit = pd.Series(dtype=float), pd.Series(dtype=str), []
    for edition, sheet, dcol, vcol in source:
        series = bis_series(books[edition], sheet, dcol, vcol, "MOVE")
        comp = pd.concat([series.rename("source"), vendor.rename("vendor")], axis=1).dropna()
        match = np.isclose(comp.source, comp.vendor, atol=0.051, rtol=0)
        if len(match) < 200 or match.mean() < 0.98:
            raise ValueError("Vendor history fails the BIS identity check")
        audit.append(dict(kind="identity", index="MOVE", market="UST basket", basis="BIS " + edition,
                          first=comp.index.min(), last=comp.index.max(), n=len(series),
                          qa_n=len(comp), qa_match=int(match.sum())))
        # Prefer the most recent published BIS chart if the two charts overlap.
        series = series.loc[series.index.isin(valid)]
        notes = pd.Series("BIS " + edition, index=series.index).combine_first(notes)
        data = series.combine_first(data)
    # Extend the verified interval forward, never backward. Missing days
    # inside it remain missing except the gap between separate BIS editions.
    tail = vendor.loc[vendor.index.isin(valid) & (vendor.index <= CUTOFF)
                      & (((vendor.index > "2024-12-02") & (vendor.index < "2025-01-01"))
                         | (vendor.index > data.index.max()))]
    notes = pd.concat([notes, pd.Series("Yahoo ^MOVE extension", index=tail.index)]).sort_index()
    data = pd.concat([data, tail]).sort_index()
    audit.append(dict(kind="extension", index="MOVE", market="UST basket",
                      basis="Yahoo metadata mismatch, supported by prior overlap",
                      first=tail.index.min(), last=tail.index.max(), n=len(tail)))
    return data, "UST option basket bp vol via " + notes, audit


def load_methods(inputs):
    for ticker, name in {
        "VIX": "Cboe_Volatility_Index",
        "VIX1D": "Cboe_1-Day_Volatility_Index",
        "VIX9D": "Selected_SPX_Target_Expected_Volatility_Term_Indices",
        "Cboe options": "Selected_Broad_Based_Index_Equity_and_ETF_Volatility_Indices",
    }.items():
        inputs.get(ticker + " terms", CBOE + name + ".pdf", "launch dates, terms and publication cuts")
    inputs.get("Nikkei VI terms",
               NIKKEI + "archives/file/nikkei_stock_average_volatility_index_guidebook_en.pdf",
               "Nikkei VI basis, term and launch")
    inputs.get("MOVE definition",
               "https://www.bankofengland.co.uk/financial-stability-report/2025/july-2025",
               "public note (a) on one-month basket definition only")
    for name, doc in {
        "Sep24": "carry-carry_1.pdf", "Dec24": "investor-optimism-prevails-over-uncertainty_0.pdf",
        "Mar26": "markets-recalibrate-amid-shifting-currents.pdf",
    }.items():
        inputs.get("BIS report " + name, BIS + doc, "chart identities, units and context")


def volatility(inputs):
    load_methods(inputs)
    closes = us_closes()
    final = (closes + pd.Timedelta(minutes=15)).dt.strftime("%H:%M")
    early = closes.index[closes.dt.hour == 13]
    tables, checks = [], {}
    for ticker, (market, tenor, _, first, last, basis) in INDICES.items():
        source = yahoo(inputs, ticker).loc[first:last]
        india = ticker == "INDIAVIX"
        zone = "Asia/Kolkata" if india else NY
        # Extra evening/holiday India sessions do not have the normal cash clock.
        venue_days = marks(ticker, closes).index if india else closes.index
        source = source.loc[source.index.isin(venue_days)]
        tables.append(frame(ticker, market, source, "16:00" if india else final, basis, tenor, zone))
        if ticker in CASH_LENGTH:
            cuts = marks(ticker, closes).loc[first:last]
            h = at_cash(yahoo(inputs, ticker, "1h"), ticker, cuts)
            f = at_cash(yahoo(inputs, ticker, "5m"), ticker, cuts, five=True)
            key = ticker + "_CASH"
            checks[key] = verify_cash(h, f, source, [] if india else early)
            detail = " by futures settlement" if ticker in BEFORE_CASH else " at cash close"
            tables.append(frame(key, market, h, cuts.dt.strftime("%H:%M"), basis + detail, tenor, zone))
    evz = euro(inputs, closes)
    tables.append(frame("EVZ", "EURUSD", evz, final, "EuroCurrency ETF proxy for EURUSD"))
    books = {edition: openpyxl.load_workbook(
        BytesIO(inputs.get("BIS " + edition, BIS + file, "BIS Quarterly Review charts")),
        read_only=True, data_only=True) for edition, file in BIS_BOOKS.items()}
    data, notes, audit = move(inputs, books, closes)
    for market in ["US2Y", "US5Y", "US10Y", "US30Y"]:
        tables.append(frame("MOVE", market, data, "18:00", notes))
    cn = bis_series(books["Sep24"], "Overview_Graph\xa07", 14, 15, "USD/CNH", start=11)
    tables.append(frame("CNH1M", "USDCNH", cn, "18:00", "USD/CNH one-month implied volatility"))
    sx = bis_series(books["Dec24"], "Gr7_Overview", 14, 17, "EURO STOXX 50")
    tables.append(frame("VSTOXX", "SX5E", sx, "19:00", "EURO STOXX 50 volatility index", 30,
                        "Europe/Berlin"))
    ny = nikkei(inputs)
    hist = bis_series(books["Sep24"], "Overview_Graph\xa04", 2, 6, "Nikkei")
    common = ny.index.intersection(hist.index)
    ok = np.isclose(hist.loc[common], ny.loc[common], rtol=0, atol=0.0051)
    if len(common) < 100 or ok.mean() < 0.98:
        raise ValueError("Nikkei comparison failed")
    checks["NKVI"] = {"qa_n": len(common), "qa_match": int(ok.sum())}
    nk = pd.concat([hist.loc[(hist.index >= "2010-11-19") & (hist.index < ny.index.min())], ny])
    tables.append(frame("NKVI", "N225", nk, "16:00", "Nikkei 225 VI via BIS then Nikkei", 30,
                        "Asia/Tokyo"))
    all_iv = pd.concat(tables, ignore_index=True).sort_values(["market", "index", "date"])
    if all_iv.duplicated(["market", "index", "date"]).any():
        raise ValueError("Duplicate market/index/date")
    stale = all_iv.groupby(["market", "index"]).iv.transform(stale_marks)
    omitted = all_iv.loc[stale].groupby(["market", "index"]).size()
    all_iv = all_iv.loc[~stale]
    all_iv.to_csv(WORK / "iv.csv", index=False, float_format="%.10g")
    for (market, symbol), group in all_iv.groupby(["market", "index"]):
        basis = "UST option basket in annual bp, BIS and flagged extension" if symbol == "MOVE" else group.basis.iloc[0]
        audit.append(dict(kind="IV", index=symbol, market=market, basis=basis,
                          first=group.date.min(), last=group.date.max(), n=len(group),
                          zone=group.zone.iloc[0], cuts=" / ".join(sorted(group.cut.unique())),
                          stale_omissions=omitted.get((market, symbol), 0),
                          tenor=int(group.tenor.iloc[0]), **checks.get(symbol, {})))
    # Composite JPM FX volatility indices are not individual currency prices.
    basket = {
        "glob": bis_series(books["Sep24"], "Overview_Graph\xa04", 13, 14, "Global FX"),
        "g10": bis_series(books["Dec24"], "Gr10_Overview", 18, 19, "VXY"),
        "em": bis_series(books["Dec24"], "Gr10_Overview", 18, 20, "EMEs", header=8),
    }
    pd.DataFrame(basket).sort_index().to_csv(WORK / "fx_basket_iv.csv", index_label="date")
    for key, values in basket.items():
        audit.append(dict(kind="context", index=key, market="FX composite", n=len(values),
                          first=values.index.min(), last=values.index.max(), basis="BIS chart only"))
    for book in books.values():
        book.close()
    return audit
