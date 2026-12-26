"""C23's public CFTC input. Run this module once before the study.

Only the receipt is published. The external cache holds the downloaded reports.
Calendar exceptions come from the notices below and the desk's scanner. This is
a publication-lagged replay of the archive, not an archive of every first print.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import os
from pathlib import Path
import sys
from functools import lru_cache

import numpy as np
import pandas as pd

if __package__:
    from .cot_clock import read_clock
else:
    from cot_clock import read_clock

OUT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("C23_WORK", "/workspace/scratch/c23")).resolve()
if WORK.is_relative_to(OUT.parents[1]):
    raise ValueError("Use an external cache for unpublished raw reports")
CACHE = WORK / "cftc" / "legacy.csv"
ASOF = "2026-12-24"
ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.csv"
COT = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/"
SCHEDULE = COT + "ReleaseSchedule/index.htm"
NOTICES = COT + "HistoricalSpecialAnnouncements/index.htm"
SHUTDOWN = "https://www.cftc.gov/PressRoom/PressReleases/7864-19"
CODE, DATE = "cftc_contract_market_code", "report_date_as_yyyy_mm_dd"
LONG, SHORT = "noncomm_positions_long_all", "noncomm_positions_short_all"
NAME = "market_and_exchange_names"
# Closest outright futures. A plus suffix is the CFTC's consolidated series.
# ETF and spot mappings are underlying proxies. Brent is NYMEX last day, not ICE.
# Minus means the future's direction is opposite to the market's quotation.
SYMBOLS = {
    "EURUSD": "099741", "GBPUSD": "096742", "AUDUSD": "232741",
    "NZDUSD": "112741", "DXY": "098662", "EURGBP": "299741", "EURJPY": "399741",
    "USDJPY": "-097741", "USDCAD": "-090741", "USDCHF": "-092741",
    "USDMXN": "-095741", "USDBRL": "-102741", "USDZAR": "-122741",
    "USDCNH": "082744", "US2Y": "-042601", "US5Y": "-044601",
    "US10Y": "-043602", "US30Y": "-020604", "TLT": "020604",
    "SPX": "13874+", "NDX": "20974+", "RTY": "239742", "IWM": "239742",
    "N225": "240743", "VIX": "1170E1", "EEM": "244042", "EFA": "244041",
    "WTI": "067651", "USO": "067651", "BRENT": "06765T", "NATGAS": "023651",
    "GOLD_FUT": "088691", "XAUUSD": "088691", "GLD": "088691",
    "SILVER_FUT": "084691", "XAGUSD": "084691", "COPPER": "085692",
    "CPER": "085692", "XLP": "138748", "XLE": "138749", "XLF": "13874C",
    "XLV": "13874E", "XLI": "13874F", "XLB": "13874H", "XLK": "13874I",
    "XLU": "13874J", "XLC": "13874P", "XLRE": "13874R", "XLY": "138747",
}
US_CASH = set("SPX NDX RTY IWM VIX EEM EFA TLT USO GLD CPER XLP XLE XLF XLV XLI XLB XLK XLU XLC XLRE XLY".split())
# Use the next local date for early settlements, fixings and ambiguous timestamps.
FX = set("EURUSD GBPUSD AUDUSD NZDUSD EURGBP EURJPY USDJPY USDCAD USDCHF USDMXN USDBRL USDZAR USDCNH XAGUSD XAUUSD".split())
# Daily CFTC files originally stamped after the NY cash close cannot enter a
# same-day equity signal. Ignore files re-dated by the older site migration.
CLOCK = read_clock()
CODES = sorted({v.lstrip("-") for v in SYMBOLS.values()})
# Overrides: late holidays, corrected releases and backlog. Where an exact
# return to schedule is uncertain (2013), omit the scanner's delay window.
# For Dec 2025 take the later archive dates if they disagree with the tentative
# timetable. CFTC announcement 7864-19 pins the Dec 2018–Mar 2019 catch-up.
SPECIAL = {
    "2012-11-27": "2012-12-05", "2014-12-23": "2014-12-30",
    "2017-03-28": "2017-04-04", "2018-12-04": "2018-12-10",
    "2018-12-18": "2018-12-21", "2018-12-24": "2019-02-01",
    "2018-12-31": "2019-02-05", "2019-01-08": "2019-02-08",
    "2019-01-15": "2019-02-12", "2019-01-22": "2019-02-15",
    "2019-01-29": "2019-02-19", "2019-02-05": "2019-02-22",
    "2019-02-12": "2019-02-26", "2019-02-19": "2019-03-01",
    "2019-02-26": "2019-03-05", "2019-03-05": "2019-03-08",
    "2019-03-12": "2019-03-15", "2019-03-26": "2019-04-03",
    "2020-12-21": "2020-12-28",
    "2023-01-31": "2023-02-24", "2023-02-07": "2023-03-03",
    "2023-02-14": "2023-03-08", "2023-02-21": "2023-03-10",
    "2023-02-28": "2023-03-14", "2023-03-07": "2023-03-16",
    "2023-03-14": "2023-03-21", "2023-03-21": "2023-03-24",
    "2025-01-07": "2025-01-13", "2025-09-23": "2025-09-26",
    "2025-09-30": "2025-11-19", "2025-10-07": "2025-11-21",
    "2025-10-14": "2025-11-25", "2025-10-21": "2025-12-02",
    "2025-10-28": "2025-12-05", "2025-11-04": "2025-12-09",
    "2025-11-10": "2025-12-10", "2025-11-18": "2025-12-12",
    "2025-11-25": "2025-12-15", "2025-12-02": "2025-12-17",
    "2025-12-09": "2025-12-19", "2025-12-16": "2025-12-26",
    "2025-12-23": "2025-12-31", "2025-12-30": "2026-01-05",
    "2026-01-06": "2026-01-09", "2026-01-13": "2026-01-16",
    "2026-01-20": "2026-01-23", "2026-01-27": "2026-01-30",
}


def parse(raw):
    data = pd.read_csv(io.BytesIO(raw), dtype={CODE: str, DATE: str})
    data[DATE] = pd.to_datetime(data[DATE]).dt.strftime("%Y-%m-%d")
    if (set(data[CODE]) != set(CODES) or len(data) >= 50000 or
            data.duplicated([CODE, DATE]).any() or data[DATE].max() > ASOF or
            data[[LONG, SHORT]].isna().any().any() or (data[[LONG, SHORT]] < 0).any().any()):
        raise ValueError("Invalid or incomplete Legacy report")
    return data


def fetch():
    import requests
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not CACHE.exists():
        where = (f"{CODE} in({','.join(map(repr, CODES))}) AND "
                 f"{DATE} between '2000-01-01T00:00:00.000' and '{ASOF}T00:00:00.000'")
        params = {"$select": ",".join((CODE, NAME, DATE, LONG, SHORT)),
                  "$where": where, "$order": f"{DATE},{CODE}", "$limit": 50000}
        response = requests.get(ENDPOINT, params=params, timeout=100, allow_redirects=False)
        response.raise_for_status()
        parse(response.content)
        CACHE.write_bytes(response.content)
    for label, url in [("history", NOTICES), ("schedule", SCHEDULE), ("2019", SHUTDOWN)]:
        path = CACHE.with_name(label + ".html")
        if not path.exists():
            response = requests.get(url, timeout=60, allow_redirects=False)
            response.raise_for_status()
            path.write_bytes(response.content)


@lru_cache(maxsize=None)
def release_date(day):
    """NY date of the 15:30 publication. Special schedules override holidays."""
    if day in SPECIAL:
        # Delay to the later corroborated time on discrepant records.
        stamp = CLOCK.get(day)
        return max(SPECIAL[day], stamp.date().isoformat() if stamp else "")
    if day in CLOCK:
        return CLOCK[day].date().isoformat()
    if str(OUT.parents[1]) not in sys.path:
        sys.path.insert(0, str(OUT.parents[1]))
    from scripts.scanner.scanner import cftc_release
    release = cftc_release(day)
    return release.isoformat() if release else None


@lru_cache(maxsize=1)
def half_days():
    import exchange_calendars as xc
    calendar = xc.get_calendar("XNYS", start="2000-01-01", end=ASOF)
    return set(calendar.early_closes.strftime("%Y-%m-%d"))


def ranks(data):
    """Rank the new release against the prior 155 weekly slots plus itself.

    Annual windows span 156 calendar weeks, with at least 125 valid observations
    and three years of elapsed source history. A second release within the
    week replaces the first for future weeks only. Missing contracts remain NaN.
    """
    # A handful of historical Friday snapshots are not regular releases.
    # Never publish one on its own position date or let it displace Tuesday.
    data = data[pd.to_datetime(data[DATE]).dt.weekday <= 2]
    net = (data.assign(net=data[LONG]-data[SHORT])
           .pivot(index=DATE, columns=CODE, values="net").sort_index())
    weeks = pd.DatetimeIndex(net.index).to_period("W").asi8
    observed = net.to_numpy(dtype=float)
    history = np.full((int(weeks[-1]-weeks[0])+1, len(net.columns)), np.nan)
    first = np.argmax(np.isfinite(observed), axis=0)
    result = np.full_like(observed, np.nan)
    count = np.zeros_like(observed, dtype=int)
    for i, week in enumerate(weeks):
        w = week-weeks[0]
        history[w] = row = observed[i]
        window = history[max(0, w-155):w+1]
        count[i] = n = np.isfinite(window).sum(axis=0)
        valid = (n >= 125) & np.isfinite(row) & (week-weeks[first] >= 155)
        rank = (window < row).sum(axis=0) + ((window == row).sum(axis=0)-1) / 2
        result[i, valid] = 100 * rank[valid] / (n[valid]-1)
    dates = pd.Series([release_date(day) for day in net.index], index=net.index)
    ok = dates.notna() & (dates <= ASOF)
    dates = dates.loc[ok]
    if not dates.is_monotonic_increasing or (dates.values <= dates.index.values).any():
        raise ValueError("CFTC release before observation or out of order")
    out = {}
    methods = ["calendar override" if d in SPECIAL else "archive clock" if d in CLOCK
               else "estimated schedule" for d in dates.index]
    for j, code in enumerate(net.columns):
        frame = pd.DataFrame(dict(position=dates.index, release=dates.values,
                                  timing=methods, rank=result[ok, j], n=count[ok, j]))
        # Exclude known revised entries until first public correction. The
        # corrected values can enter the rank base from the next report.
        if code == "1170E1":
            frame.loc[frame.position.between("2009-11-17", "2009-12-01"), "rank"] = np.nan
        if code == "244042":
            frame.loc[frame.position == "2011-11-01", "rank"] = np.nan
        if code in {"067651", "023651"}:
            frame.loc[frame.position.between("2007-07-03", "2008-07-15"), "rank"] = np.nan
        out[code] = frame
    return out


@lru_cache(maxsize=1)
def reports():
    return ranks(parse(CACHE.read_bytes()))


def positions(market, dates, clocks=None):
    """Return only derived CFTC fields aligned to the supplied market closes."""
    key = SYMBOLS.get(market, "")
    code = key.lstrip("-")
    size = len(dates)
    out = dict(cftc_contract=[code or None]*size, cftc_position_date=[None]*size,
               cftc_release=[None]*size, cftc_rank=np.full(size, np.nan),
               cftc_weeks=np.full(size, np.nan), cftc_timing=[None]*size)
    if not key or not size:
        return out
    frame = reports()[code]
    days = np.asarray(dates, "datetime64[D]")
    public = frame.release.to_numpy("datetime64[D]")
    same_day = np.zeros(size, dtype=bool)
    if market in US_CASH:
        late = {tick.date().isoformat() for tick in CLOCK.values()
                if tick.time() >= dt.time(16)}
        same_day = ~np.isin(days, np.array(sorted(half_days() | late), "datetime64[D]"))
    elif market in FX and clocks is not None:
        same_day = np.asarray(clocks) == "FX"
    cut = days - (~same_day).astype("timedelta64[D]")
    row = np.searchsorted(public, cut, side="right")-1
    fresh = (row >= 0) & ((days-public[row]) < np.timedelta64(10, "D"))
    # No retrievable publication clock for the 2013 shutdown.
    fresh &= ~((days >= np.datetime64("2013-10-01")) & (days <= np.datetime64("2013-11-05")))
    used = frame.iloc[row]
    valid = fresh & used["rank"].notna().to_numpy()
    pct = used["rank"].to_numpy()
    out["cftc_rank"][valid] = (100-pct if key.startswith("-") else pct)[valid]
    out["cftc_weeks"][valid] = used.n.to_numpy()[valid]
    for label, name in [("position", "cftc_position_date"), ("release", "cftc_release"),
                        ("timing", "cftc_timing")]:
        out[name] = np.where(valid, used[label].to_numpy(), None)
    return out


def receipt():
    raw = CACHE.read_bytes()
    data = parse(raw)
    rows = []
    for market, key in sorted(SYMBOLS.items()):
        code = key.lstrip("-")
        contract = data[data[CODE] == code]
        usable = reports()[code].dropna(subset=["rank"])
        rows.append(dict(
            market=market, contract=code, label=contract[NAME].iloc[-1],
            sign=-1 if key.startswith("-") else 1,
            available=("US cash close except half days" if market in US_CASH else
                       "NY close if verified else next local date" if market in FX else
                       "next local date"),
            first_position=contract[DATE].min(), last_position=contract[DATE].max(),
            observations=len(contract), rankable=len(usable),
            first_release=usable.release.min() if len(usable) else "",
            last_release=usable.release.max() if len(usable) else "",
            fetched=dt.datetime.fromtimestamp(CACHE.stat().st_mtime, dt.timezone.utc).date(),
            endpoint=ENDPOINT, sha256=hashlib.sha256(raw).hexdigest()))
    pd.DataFrame(rows).to_csv(OUT / "cftc_sources.csv", index=False)


if __name__ == "__main__":
    fetch()
    receipt()
