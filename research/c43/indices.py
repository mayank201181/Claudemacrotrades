"""Volatility archives, underliers and dated term structures. No continuous-future returns."""

from __future__ import annotations

import csv
import json
from io import BytesIO

import numpy as np
import openpyxl
import pandas as pd

from capture import (
    CODES,
    CUT,
    WORK,
    cash_yahoo,
    index_files,
    sha,
    vx_expiries,
    vx_files,
)
from markets import OHLC, emit, read_panel

# A conservative information cut after the cash and derivative marks. Launch and
# coverage gates are distinct from first source dates. No synthetic pre-launch IV.
CONFIG = {
    "NKVI": ("N225", "2010-11-19", "16:00 Asia/Tokyo", "BIS 4A then Nikkei Inc."),
    "VKOSPI": ("K200", "2010-01-04", "16:00 Asia/Seoul", "KRX archives, observed rows only"),
    "VHSI": ("HSI", "2011-02-21", "17:00 Asia/Hong_Kong", "HSI Volatility Index ^HSIL"),
    "INDIAVIX": ("NIFTY", "2008-04-01", "16:00 Asia/Kolkata", "India VIX ^INDIAVIX"),
    "AVIX": ("ASX200", "2013-02-28", "17:00 Australia/Sydney", "S&P/ASX 200 VIX ^AXVI"),
    "VIXTWN": ("TAIEX", "2016-11-25", "17:00 Asia/Taipei", "TAIFEX daily index via VIX"),
    "iVX": ("510050", "2017-01-01", "18:00 Asia/Shanghai", "000188.SH published history, discontinued"),
    "QVIX50": ("510050", "2018-07-06", "18:00 Asia/Shanghai", "50 ETF QVIX, separate free index"),
    "VIX": ("SPX", "2003-09-22", "17:00 America/New_York", "Cboe via MacroFXModel then Yahoo"),
    "VXN": ("NDX", "2003-09-22", "17:00 America/New_York", "Cboe via MacroFXModel then Yahoo"),
    "VSTOXX": ("SX5E", "2006-01-01", "19:00 Europe/Berlin", "STOXX V2TX via economic-dashboard"),
}
ASIA = list(CONFIG)[:8]
RELATIVE = ["NKVI", "VKOSPI", "VHSI", "INDIAVIX"]
COUP = ["VKOSPI", "VIXTWN", "NKVI", "VIX"]
CURRENCIES = {"NKVI": "USDJPY", "VKOSPI": "USDKRW", "VIXTWN": "USDTWD"}


def clean(s):
    s = s.dropna().sort_index().astype(float)
    s.index = pd.DatetimeIndex(s.index, name="date")
    if s.index.has_duplicates or s.index.hasnans or (s <= 0).any() or not np.isfinite(s).all():
        raise ValueError("Ambiguous index values")
    return s


def unique_prints(s):
    # QVIX repeats 2 November with conflicting closes in both mirrors.
    # No date guessing, averaging or prioritisation between the prints.
    return s.loc[~s.index.duplicated(keep=False)]


def series(raw, name, col, **kwargs):
    x = pd.read_csv(BytesIO(raw[name]), index_col=0, parse_dates=[0], **kwargs)
    if name in ("qvix.csv", "qvix_check.csv"):
        x = unique_prints(x)
    return clean(x[col])


def bis(raw, key, sheet, day, value, expected, r):
    wb = openpyxl.load_workbook(BytesIO(raw[key]), data_only=True, read_only=True)
    s = r.options_iv.bis_series(wb, sheet, day, value, expected)
    wb.close()
    return clean(s)


def equity_ohlc(t):
    t = t[OHLC].copy().sort_index()
    t = t.loc["2000":CUT].dropna(subset=["close"])
    if t.index.has_duplicates or t.index.hasnans or not (t.close.gt(0)).all():
        raise ValueError("Bad equity observations")
    bad = ~t.open.between(t.low, t.high) | ~t.close.between(t.low, t.high) | t.low.le(0) | t.high.le(t.low)
    t.loc[bad, ["open", "high", "low"]] = np.nan
    t.index.name = "date"
    return t


def get_inputs(r):
    raw = index_files()
    audit = []
    compare = r.factor_iv.compare
    spots = {u: equity_ohlc(read_panel(u)) for u, *_ in CONFIG.values() if u not in {"510050", "K200"}}
    spots["KOSPI"] = equity_ohlc(read_panel("KOSPI"))
    # Check exact option underlying separately from the broader KOSPI.
    ks = pd.read_csv(BytesIO(raw["K200.csv"]), parse_dates=["date"], index_col="date")
    kr = pd.read_csv(BytesIO(raw["K200_KRX.csv"]), index_col=0, parse_dates=[0])
    for col, label in zip(OHLC, ["시가", "고가", "저가", "종가"]):
        compare(ks[col], kr[label], "K200", "KRX 2010–26 " + col, 0.011, audit, 3000)
    compare(ks.close, series(raw, "K200_check.csv", "Close"), "K200", "ailever KS200", 0.011, audit, 4000)
    spots["K200"] = equity_ohlc(ks)
    etf, doc = cash_yahoo("510050.SS")
    if "50 ETF" not in doc["meta"]["longName"]:
        raise ValueError("Wrong China ETF")
    spots["510050"] = equity_ohlc(etf)
    nse, _ = cash_yahoo("^NSEI")
    # The shared weekday panel omits exchange-designated special sessions.
    weekend = nse.loc[(nse.index.weekday >= 5) & nse.high.gt(nse.low)]
    spots["NIFTY"] = equity_ohlc(pd.concat([spots["NIFTY"], weekend[OHLC]]))
    result = {}
    n225 = bis(raw, "bis/x2409.xlsx", "Overview_Graph\xa04", 2, 6, "Nikkei", r)
    result["NKVI"] = r.factor_iv.nikkei(raw, n225, audit)
    result["VKOSPI"] = r.factor_iv.korea(raw, audit)
    compare(
        result["VKOSPI"],
        series(raw, "KRX.csv", "종가"),
        "VKOSPI",
        "KRX archive via Green-grape",
        0.011,
        audit,
        3400,
    )
    for key, tick, name in [
        ("VHSI", "^HSIL", "HSI VOLATILITY INDEX"),
        ("AVIX", "^AXVI", "S&P/ASX 200 VIX"),
        ("INDIAVIX", "^INDIAVIX", "INDIA VIX"),
    ]:
        t, data = cash_yahoo(tick)
        if name not in data["meta"]["longName"].upper():
            raise ValueError("Unexpected " + tick)
        result[key] = clean(t.close)
    compare(
        result["VHSI"].loc[CONFIG["VHSI"][1] :],
        r.factor_iv.hong_kong(raw),
        "VHSI",
        "TradingView via Asia daily archive",
        0.011,
        audit,
        3400,
    )
    if b"Daily Index" not in raw["tw_reader.txt"]:
        raise ValueError("Check the TAIFEX column")
    result["VIXTWN"] = series(raw, "tw.csv", "IVIXTWN")
    tw_ref = series(raw, "tw_official.csv", "close")
    # Preserve the original comparison including the failures. Keep the
    # prespecified tolerance. A reconstructed series cannot supply a close.
    overlap = pd.concat([result["VIXTWN"], tw_ref], axis=1, join="inner").dropna()
    a, b = overlap.iloc[:, 0], overlap.iloc[:, 1]
    delta = (a - b).abs()
    disagreement = delta.gt(0.011)
    corr = [a.diff().corr(b.shift(k).diff()) for k in (-1, 0, 1)]
    audit.append(
        dict(
            series="VIXTWN",
            reference="TAIFEX 13:45 via TaiwanStkInf before exclusions",
            common_dates=len(delta),
            tolerance_points=0.011,
            within=int((~disagreement).sum()),
            first=delta.index.min().date(),
            last=delta.index.max().date(),
            corr_minus_one=corr[0],
            corr_same=corr[1],
            corr_plus_one=corr[2],
        )
    )
    # Only a clock check. Neither independent reconstruction enters a signal.
    compare(
        a,
        series(raw, "vixtwn.csv", "vix"),
        "VIXTWN",
        "Leverage dashboard (mixed reconstruction and close), diagnostic",
        0.011,
        audit,
        80,
    )
    check = series(raw, "tw_replica.csv", "vix")
    # This independent estimator fails the strict change-correlation check.
    # Show the failure by year rather than relaxing it or substituting its levels.
    paired = pd.concat([result["VIXTWN"], check], axis=1, join="inner").dropna()
    paired = paired.loc[paired.index.weekday < 5]
    timing = []
    for period, group in [("all", paired), *paired.groupby(paired.index.year)]:
        lft, rgt = group.iloc[:, 0], group.iloc[:, 1]
        cor = [lft.diff().corr(rgt.shift(k).diff()) for k in (-1, 0, 1)]
        err = (lft - rgt).abs()
        timing.append(
            dict(
                period=period,
                n=len(err),
                first=group.index.min(),
                last=group.index.max(),
                median_abs=err.median(),
                max_abs=err.max(),
                worst=err.idxmax(),
                within_1=err.le(1).sum(),
                corr_minus_one=cor[0],
                corr_same=cor[1],
                corr_plus_one=cor[2],
                role="TXO reconstruction. Never used as IV.",
            )
        )
    emit("taiwan_timing", timing)
    omit = delta.loc[disagreement].index
    result["VIXTWN"] = result["VIXTWN"].drop(omit)
    compare(
        result["VIXTWN"],
        tw_ref,
        "VIXTWN",
        "TAIFEX 13:45 via TaiwanStkInf after contested quotes removed",
        0.011,
        audit,
        80,
    )
    notes = [
        dict(
            index="VIXTWN",
            date=d,
            reason="TAIFEX mirrors differ by more than 0.011",
            action="omit both",
            abs_difference=delta.loc[d],
        )
        for d in omit
    ]
    qraw = pd.read_csv(BytesIO(raw["qvix.csv"]), parse_dates=["date"])
    for d, block in qraw[qraw.date.duplicated(keep=False)].groupby("date"):
        notes.append(
            dict(
                index="QVIX50",
                date=d,
                reason="duplicate date in both mirrors",
                action="omit both",
                abs_difference=block.close.max() - block.close.min(),
            )
        )
    x = pd.read_csv(BytesIO(raw["SSE_pub.csv"]), encoding="gb18030", parse_dates=["日期"])
    if not x["代码"].eq("000188.SH").all():
        raise ValueError("Incorrect SSE index")
    source = clean(x.set_index("日期")["收盘价(元)"])
    # The archive pads the final published quote through July. Publication
    # stopped from the first post-Lunar session, 22 February 2018.
    stopped = source.loc["2018-02-22":]
    if (
        "2018-02-22 起由中证指数公司暂停发布" not in raw["SSE_stop.md"].decode()
        or not stopped.eq(source.loc["2018-02-14"]).all()
    ):
        raise ValueError("Recheck the last published SSE quote")
    result["iVX"] = source.loc[:"2018-02-14"]
    notes.extend(
        dict(
            index="iVX",
            date=d,
            reason="post-suspension carry in SSE archive",
            action="omit stale quote",
            abs_difference=0.0,
        )
        for d in stopped.index
    )
    emit("index_exclusions", notes)
    compare(result["iVX"], series(raw, "sse.csv", "ivix"), "iVX", "A-cyan SSE archive", 0.011, audit, 650)
    result["QVIX50"] = series(raw, "qvix.csv", "close")
    compare(
        result["QVIX50"],
        series(raw, "qvix_check.csv", "qvix_50etf"),
        "QVIX50",
        "Option Forum QVIX via second mirror",
        0.011,
        audit,
        2600,
    )
    for ticker in ["VIX", "VXN"]:
        _, doc = cash_yahoo("^" + ticker)
        raw["y_" + ticker + ".json"] = json.dumps({"chart": {"result": [doc]}}).encode()
        a = r.factor_iv.cboe(raw, ticker, audit)
        result[ticker] = r.factor_iv.bulletin(raw, ticker, a, CONFIG[ticker][1])
    euro = json.loads(raw["v2tx.json"])
    if euro["quelle"] != "STOXX V2TX":
        raise ValueError("Wrong Euro index")
    result["VSTOXX"] = clean(pd.Series(dict(euro["punkte"])))
    mirror = series(raw, "v2tx_check.csv", "Indexvalue", sep=";", date_format="%d.%m.%Y")
    compare(result["VSTOXX"], mirror, "VSTOXX", "STOXX h_v2tx archive", 0.001, audit, 6200)
    check = bis(raw, "bis/x2412.xlsx", "Gr7_Overview", 14, 17, "EURO STOXX 50", r)
    compare(result["VSTOXX"], check, "VSTOXX", "BIS Dec 2024 graph 7", 0.05, audit, 100)
    emit("index_checks", audit)
    checks, closes, times = [], {}, {}
    for key, (under, gate, cut, source) in CONFIG.items():
        original = clean(result[key]).loc[:CUT]
        a = original.loc[gate:]
        x = spots[under]
        # Match exact local session labels, never carry an IV observation.
        v = a.reindex(x.index)
        same = v.eq(v.shift()) & v.eq(v.shift(2))
        v = v.where(~same)
        good = v.dropna()
        if len(good) < 21:
            raise ValueError("Missing index " + key)
        scratch = WORK / "panel" / (key + "_paired.csv")
        x.assign(iv=v).to_csv(scratch, index_label="date", float_format="%.14g")
        checks.append(
            dict(
                index=key,
                cash=under,
                publisher=source,
                first_in_source=original.index[0],
                gate=gate,
                first=good.index[0],
                last=good.index[-1],
                n=len(good),
                last_cash=x.index[-1],
                extra_iv=len(a.index.difference(x.index)),
                no_iv_inside=v.loc[good.index[0] : good.index[-1]].isna().sum(),
                repeated=same.sum(),
                clock=cut,
                sha256=sha(scratch.read_bytes()),
            )
        )
        closes[key] = v
        times[key] = cut, len(good)
    emit("indices", checks)
    curves = {"VIX": vx_curve(), "VSTOXX": euro_curve(raw)}
    return spots, closes, times, curves, raw


def monthly_contract(data, expiry):
    """An expiration is not a roll-adjusted time series. Exclude final settlement."""
    lines = data.decode("utf-8-sig", errors="replace").splitlines()
    start = next(i for i, s in enumerate(lines) if s.startswith("Trade Date,"))
    # Some archived CFE records have a single trailing empty field.
    header, *rows = csv.reader(lines[start:])
    width = len(header)
    if any(row and (len(row) < width or row[width:] not in ([], [""])) for row in rows):
        raise ValueError(f"Ambiguous VX file {expiry}")
    d = pd.DataFrame([row[:width] for row in rows if row], columns=header, dtype=str)
    day = pd.to_datetime(d["Trade Date"].str.strip(), format="mixed", errors="coerce")
    price = pd.to_numeric(d.Settle, errors="coerce").astype(float)
    valid = day.notna() & price.gt(0) & day.lt(pd.Timestamp(expiry))
    code = d.Futures.str.strip().str[:1]
    if not code[valid].eq(CODES[expiry.month - 1]).all():
        raise ValueError(f"Wrong contract {expiry}")
    scaled = price.where(day.ge("2007-03-26"), price / 10)
    out = pd.DataFrame({"day": day, "expiry": pd.Timestamp(expiry), "value": scaled})
    return out.loc[valid & day.le(CUT)]


def vx_curve():
    # In early 2013 the newer feed reports zero settlements. Prefer the old
    # archive through Dec 2013 for the *same* contract on overlapping days.
    blocks = []
    for expiry, raw, kind in vx_files():
        x = monthly_contract(raw, expiry)
        blocks.append(x.assign(priority=int(kind == "archive")))
    d = pd.concat(blocks, ignore_index=True)
    key = ["day", "expiry"]
    d = d.sort_values(key + ["priority"], ascending=[True, True, False])
    # Inconsistent duplicates from the same publisher/edition cannot be averaged.
    bad = d.groupby(key + ["priority"]).value.transform("nunique").gt(1)
    d = d.loc[~bad].drop_duplicates(key)
    expiries = pd.DatetimeIndex(vx_expiries())
    a = d.pivot(index="day", columns="expiry", values="value").reindex(columns=expiries)
    front = expiries.searchsorted(a.index, side="right")
    return two_legs(a, front, "VX")


def two_legs(a, front, tag):
    ok = front + 1 < len(a.columns)
    a, front = a.loc[ok], front[ok]
    k = np.arange(len(a))
    df = pd.DataFrame(
        {
            "near": a.columns[front],
            "far": a.columns[front + 1],
            "m1": a.to_numpy()[k, front],
            "m2": a.to_numpy()[k, front + 1],
        },
        index=a.index,
    )
    return df.dropna().assign(venue=tag)


def euro_curve(raw):
    x = pd.read_csv(BytesIO(raw["v2x_curve.csv"]), parse_dates=["DATETIME"])
    # The 23:00 rows are daily marks in this archive. Use only the first two
    # named adjacent serials on the same row. No substitution from another hour.
    x = x.loc[x.DATETIME.dt.hour.eq(23)].set_index("DATETIME")
    x.index = x.index.normalize()
    x = x.dropna(subset=["CARRY", "PRICE", "CARRY_CONTRACT", "PRICE_CONTRACT"])
    a = pd.to_datetime(x.CARRY_CONTRACT.astype(int).astype(str).str[:6], format="%Y%m")
    b = pd.to_datetime(x.PRICE_CONTRACT.astype(int).astype(str).str[:6], format="%Y%m")
    ok = b.eq(a + pd.offsets.MonthBegin()) & x.CARRY.gt(0) & x.PRICE.gt(0)
    ok &= a.gt(x.index)
    d = pd.DataFrame(dict(near=a, far=b, m1=x.CARRY, m2=x.PRICE), index=x.index)
    if d.index.has_duplicates:
        raise ValueError("Duplicate V2X dates")
    return d.loc[ok].assign(venue="FVS")


def roll_audit(curves):
    links = []
    for name, d in curves.items():
        changed = d.near.ne(d.near.shift())
        for day, row in d[changed].iterrows():
            links.append(
                dict(
                    index=name,
                    day=day,
                    near=row.near,
                    far=row.far,
                    venue=row.venue,
                    method="new serials, same-session slope only",
                )
            )
    emit("vol_rolls", links)
