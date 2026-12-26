"""Dated IV inputs and source identity checks. Do not publish their price histories."""
from __future__ import annotations

import io
import json
import re
from zipfile import ZipFile

import numpy as np
import openpyxl
import pandas as pd

from factor_data import clean, lagged
from vol.cboe import parse as cboe_parse


def yahoo(raw, name, intraday_start=False):
    source = json.loads(raw[f"y_{name}.json"])["chart"]["result"][0]
    meta = source["meta"]
    if (meta["symbol"] != "^" + name or meta["instrumentType"] != "INDEX"
            or meta["exchangeTimezoneName"] != ("America/Chicago" if name == "VIX" else "America/New_York")
            or meta["dataGranularity"] != "1d"
            or (name != "MOVE" and not meta["longName"].upper().startswith("CBOE"))):
        raise ValueError(f"Unexpected Yahoo identity: {name}")
    day = (pd.to_datetime(source["timestamp"], unit="s", utc=True)
           .tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize())
    df = pd.DataFrame(source["indicators"]["quote"][0], index=day)
    if intraday_start:
        # Withhold obvious close-only backcasts before the first live index range.
        df = df.loc[df.index[df.high.gt(df.low)][0]:]
    return clean(df.close.dropna(), name)


def compare(a, b, name, source, tolerance, audit, min_n, min_share=.95):
    """Source quality only. Always compare same dates and both adjacent shifts."""
    panel = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    panel = panel.loc[panel.index.weekday < 5]
    diff = (panel.a - panel.b).abs()
    corrs = [panel.a.diff().corr(panel.b.shift(k).diff()) for k in (-1, 0, 1)]
    if (len(diff) < min_n or diff.le(tolerance).mean() < min_share
            or not np.isfinite(corrs).all() or corrs[1] <= max(.9, corrs[0], corrs[2])):
        raise ValueError(f"{name} source disagreement, inspect the input")
    audit.append(dict(series=name, reference=source, common_dates=len(diff),
                      tolerance_points=tolerance, within=int(diff.le(tolerance).sum()),
                      first=diff.index[0].date(), last=diff.index[-1].date(),
                      corr_minus_one=corrs[0], corr_same=corrs[1], corr_plus_one=corrs[2]))
    return diff[diff > tolerance].index


def cboe(raw, ticker, audit):
    """Primary is the archived Cboe CSV. Use Yahoo tails only outside its span."""
    if ticker == "EVZ":
        p = pd.read_csv(io.BytesIO(raw["evz.csv"]), index_col="observation_date",
                        parse_dates=["observation_date"], na_values=".")
        if (list(p) != ["EVZCLS"] or len(p) != 4529 or p.EVZCLS.count() != 4360
                or p.index[0] != pd.Timestamp("2007-11-01")
                or p.index[-1] != pd.Timestamp("2025-03-11")):
            raise ValueError("Unexpected discontinued FRED series")
        return clean(p.EVZCLS.dropna(), "EVZ")
    if ticker in ("VXUNG", "VXSMH"):
        return yahoo(raw, ticker, intraday_start=True)
    obs = cboe_parse(raw[ticker + ".csv"], ticker)  # existing parser returns fractions
    a = clean(pd.Series(obs) * 100, ticker)
    if ticker == "RVX":
        return a
    b = yahoo(raw, ticker)
    compare(a, b, ticker, "Cboe history vs Yahoo", .02, audit, 250)
    # Preserve the 2022–25 gap in VXSLV. Yahoo's flat-OHLC backcast cannot fill it.
    before = b.loc[b.index < a.index[0]] if ticker != "VXSLV" else b.iloc[:0]
    return clean(pd.concat([before, a, b.loc[b.index > a.index[-1]]]), ticker)


def bulletin(raw, name, x, date):
    """Contemporaneous evidence that the public index actually existed."""
    page = raw[f"cb_{date}.html"].decode("utf-8", errors="replace")
    if date == "2008-08-04":
        if name.encode() in raw["cb_2008-08-01.html"]:
            raise ValueError("Recheck option bulletin cutoff")
        tail = page.split(name + " - CBOE ", 1)[1][:1200]
        value = re.findall(r">\s*([\d.]+)\s*</td>", tail)[3]
    else:
        value = re.search(name + r" CLOSING VALUE:\s*([\d.]+)", page)[1]
    if abs(x.loc[date] - float(value)) > .011:
        raise ValueError(f"{name} first bulletin mismatch")
    return x.loc[date:]


def bis(raw):
    """Read dates by panel. The time axes vary even within a worksheet."""
    book = openpyxl.load_workbook(io.BytesIO(raw["bis/x2409.xlsx"]), read_only=True, data_only=True)
    try:
        tabs = {re.sub(r"\s+", " ", s.title): s for s in book}

        def read(tab, title, col_date, col_data, first_row):
            if tab.cell(7, col_data).value != title:
                raise ValueError("Unexpected BIS graph series")
            obs = [(row[col_date-1], row[col_data-1])
                   for row in tab.iter_rows(min_row=first_row, max_col=col_data, values_only=True)
                   if row[col_data-1] is not None]
            return clean(pd.Series([q[1] for q in obs], index=[q[0] for q in obs]), title)

        g4 = tabs["Overview_Graph 4"]
        g7 = tabs["Overview_Graph 7"]
        return (read(g4, "MOVE", 13, 15, 10), read(g4, "Nikkei volatility index", 2, 6, 10),
                read(g7, "USD/CNH one-month option-implied volatility", 14, 15, 11))
    finally:
        book.close()


def move_checks(raw, move, ref, audit):
    """Validate both a long history and more recent MOVE dates in separate issues."""
    bad = compare(move, ref, "MOVE", "Yahoo vs BIS 2024-09 Graph 4C", .10, audit, 4500, .98)
    for issue, tab, col, fmt, label in [
        ("2412", "Gr4_Overview", 3, None, "2024-12 Graph 4A"),
        ("2603", "Overview Graph\xa05", 9, "%d.%m.%Y", "2026-03 Graph 5B"),
    ]:
        book = openpyxl.load_workbook(io.BytesIO(raw[f"bis/x{issue}.xlsx"]),
                                      read_only=True, data_only=True)
        try:
            t = book[tab]
            if t.cell(7, col).value != "MOVE index":
                raise ValueError("Unexpected BIS index")
            obs = [(d, v) for d, v in t.iter_rows(min_row=10, min_col=col-1, max_col=col,
                                                   values_only=True) if v is not None]
            dates = pd.to_datetime([d for d, v in obs], format=fmt)
            x = clean(pd.Series([v for d, v in obs], index=dates), "MOVE")
            bad = bad.union(compare(move, x, "MOVE", f"Yahoo vs BIS {label}", .10,
                                    audit, 250, .98))
        finally:
            book.close()
    return move.drop(bad)


def boe_chart(raw, issue, section, tab):
    with ZipFile(io.BytesIO(raw[f"pub/{issue}_charts.zip"])) as z:
        fn, = [n for n in z.namelist() if section in n and n.endswith(".xlsx")]
        book = openpyxl.load_workbook(io.BytesIO(z.read(fn)), read_only=True, data_only=True)
    try:
        return list(book[tab].iter_rows(max_col=4, values_only=True))
    finally:
        book.close()


def boe(raw, audit):
    """Tenors remain separate. Read the IV column, never the adjacent risk reversal."""
    def series(rows, start, col, label):
        items = [(r[0], r[col]) for r in rows[start:] if r[0] is not None and r[col] is not None]
        return clean(pd.Series([x[1] for x in items], index=[x[0] for x in items]), label)

    six = boe_chart(raw, "boe_2019_february", "Section 1 -", "Chart 1.10")
    check = boe_chart(raw, "fsr_2018_november", "UK external financing", "E.5")
    three = boe_chart(raw, "boe_2019_november", "Section 2 -", "Chart 2.9")
    if ("Six-month sterling-US dollar" not in six[2][0] or six[4][2] != "Implied volatility"
            or "Six-month sterling-US dollar" not in check[3][0]
            or check[7][1] != "Implied volatility (right-hand scale)"
            or "Three-month implied volatilities" not in three[2][0]
            or three[4] != ("Date", "Sterling-US dollar", "Sterling-euro", "US dollar-euro")):
        raise ValueError("BoE chart identity changed")
    gbp = series(six, 5, 2, "GBPUSD 6m")
    compare(gbp, series(check, 8, 1, "GBPUSD 6m"), "GBPUSD", "BoE 2019-02 vs 2018-11 FSR",
            .011, audit, 700)
    return {"GBPUSD": gbp, "GBPUSD3M": series(three, 5, 1, "GBPUSD 3m"),
            "EURGBP": series(three, 5, 2, "EURGBP 3m"),
            "EURUSD3M": series(three, 5, 3, "EURUSD 3m")}


def nikkei(raw, old, audit):
    p = pd.read_csv(io.BytesIO(raw["n225vi.csv"]), encoding="cp932", engine="python",
                    skipfooter=1, index_col="データ日付", parse_dates=["データ日付"])
    a = clean(p["終値"], "Nikkei 225 VI")
    compare(a, old, "N225", "Nikkei vs BIS 2024-09 Graph 4A", .011, audit, 300)
    x = pd.concat([old.loc[old.index < a.index[0]], a])
    # The Nikkei factsheet identifies earlier history as retroactive.
    return x.loc["2010-11-19":]


def korea(raw, audit):
    a = pd.read_csv(io.BytesIO(raw["vkospi.csv"]), index_col="Date", parse_dates=["Date"])
    b = pd.read_csv(io.BytesIO(raw["vkospi_check.csv"]), index_col="date",
                    parse_dates=["date"], date_format="%Y%m%d")
    first = clean(a.Close, "KRX VKOSPI")
    other = clean(b.loc[b.src.eq("실측"), "close"], "Second VKOSPI")  # observed, no proxy rows
    compare(first, other, "KOSPI", "KRX vs independent observed VKOSPI rows", .011, audit, 2500)
    return pd.concat([first, other.loc[other.index > first.index[-1]]])


def taiwan_iv(raw, audit):
    """TXO settlement reconstruction checked against another model and the live tail."""
    def read(key, col):
        p = pd.read_csv(io.BytesIO(raw[key]), index_col="date", parse_dates=["date"])
        return clean(p[col], key)

    if ("由台指選擇權結算價重算" not in raw["vixtwn_source.txt"].decode()
            or "13:45" not in raw["tw_official_notes.txt"].decode()
            or "內插 30 天" not in raw["tw_replica_notes.txt"].decode()):
        raise ValueError("Check Taiwan settlement reconstruction")
    x = read("vixtwn.csv", "vix")
    live = read("tw_official.csv", "close")
    compare(x, live, "TAIEX", "TAIFEX 13:45 close via second mirror", .1, audit, 90)
    compare(x.loc["2026-11":], live, "TAIEX", "TAIFEX after reconstruction handoff",
            .011, audit, 35)
    # The separate monthlies-based replication is a date check, never a source of levels.
    compare(x, read("tw_replica.csv", "vix"), "TAIEX", "Independent TXO settlement estimate",
            1., audit, 2500)
    return x


def hong_kong(raw):
    x = pd.read_csv(io.BytesIO(raw["vhsi.csv"]), index_col="Date", parse_dates=["Date"])
    status = json.loads(raw["asia_status.json"])["vhsi_daily.csv"]
    if (status["last_row"] != "final" or x.index[-1] != pd.Timestamp(status["last_date"])
            or (x.High > x.Low).idxmax() != pd.Timestamp("2011-02-21")):
        raise ValueError("Verify live Hang Seng volatility history")
    return clean(x.Close.loc["2011-02-21":], "VHSI")


def implied(raw):
    """Outputs are annual decimal vols except raw MOVE points, one weekday later."""
    audit = []
    ref, nk, cnh = bis(raw)
    marks = {"USDCNH": cnh, **boe(raw, audit), "N225": nikkei(raw, nk, audit),
             "KOSPI": korea(raw, audit), "TAIEX": taiwan_iv(raw, audit), "HSI": hong_kong(raw)}
    for symbol, ticker in {"EURUSD": "EVZ", "XAUUSD": "GVZ", "WTI": "OVX",
                           "SILVER": "VXSLV", "NATGAS": "VXUNG", "SOX": "VXSMH",
                           "SPX": "VIX", "NDX": "VXN", "RUT": "RVX"}.items():
        x = cboe(raw, ticker, audit)
        if ticker in ("GVZ", "OVX", "EVZ"):
            x = bulletin(raw, ticker, x, "2008-08-04")
        if ticker in ("VIX", "VXN"):
            x = bulletin(raw, ticker, x, "2003-09-22")
        marks[symbol] = x
    outputs = {s: lagged(x / 100, 1) for s, x in marks.items()}
    # Yahoo's ^MOVE descriptor is erroneous. Check numerical identity and day alignment
    # against independent BIS publication before using either tail of Yahoo's history.
    move = yahoo(raw, "MOVE")
    outputs["MOVE"] = lagged(move_checks(raw, move, ref, audit), 1)
    return outputs, audit
