"""C25 spot FX data and clock checks, public sources only.

Run with C25_CACHE pointing outside the checkout. Only --audit writes a report.
C18 acquisition pins and OANDA / MT4 / MT5 decoders, C23 hourly clock and
wick check, and C13's NY close detector are reused here. See fx_notes.md.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import time
from urllib.parse import quote, urlencode, urlparse
import xml.etree.ElementTree as ET
import zipfile

import holidays
import numpy as np
import pandas as pd
import requests
import zstandard as zstd

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))

from hybrid import duka_guard
from research.c13.technical_prices import _ny_closes
from technicals.feeds import fx_closed

WORK = Path(os.getenv("C25_CACHE", "/workspace/scratch/c25")).resolve() / "fx"
RAW = WORK / "raw"
NY = "America/New_York"
DAY = pd.Timedelta(days=1)
START, END = pd.Timestamp("2000-01-01"), pd.Timestamp("2026-12-24")
SPLIT = pd.Timestamp("2019-01-01")
C18 = "5ebdd803ee0c5f39d6aea6764f5180e471320acc"
LATAM_AFRICA = {"MXN": "bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c",
                "ZAR": "03b2ab93582b9fd395e7335fe1068962b21bf928"}
PAIRS = "EUR JPY GBP CHF AUD NZD CAD SEK NOK CNH KRW INR IDR THB SGD TWD MYR PHP BRL MXN ZAR".split()
INVERTED = {"EUR", "GBP", "AUD", "NZD"}
NY_HOURLY = {"KRW", "TWD", "BRL"}
SPARSE = {"INR", "IDR", "MYR", "PHP"}
LOCAL = dict(KRW="KR", TWD="TW", BRL="BR", INR="IN", IDR="ID", MYR="MY", PHP="PH", THB="TH")
MT4, MT5 = {"AUD", "NZD", "CAD", "GBP", "CHF"}, {"EUR", "JPY"}
C18_HOLIDAYS = pd.to_datetime(["2016-12-26", "2017-01-02", "2022-12-26"])
OHLC = ["open", "high", "low", "close"]
ECB_KEYS = "USD+IDR+MYR+KRW+INR+PHP+THB+BRL+MXN+ZAR+SGD+NOK+SEK"
ECB = (f"https://data-api.ecb.europa.eu/service/data/EXR/D.{ECB_KEYS}.EUR.SP00.A"
       "?startPeriod=1999-01-01&endPeriod=2026-12-24&format=csvdata")
DUKA = "https://freeserv.dukascopy.com/2.0/index.php?"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"


def pair(c):
    return c + "USD" if c in INVERTED else "USD" + c


def in_scope(x):
    """Filter session dates, never marks. Christmas and New Year are global FX closures."""
    ix = x.index
    return x.loc[(ix >= START) & (ix <= END) & (ix.weekday < 5) & ~fx_closed(ix)
                 & ~ix.isin(C18_HOLIDAYS)].sort_index()


def c18_pins():
    raw = subprocess.check_output(["git", "show", C18 + ":research/c18/tables/sources.csv"],
                                  cwd=REPO, text=True)
    return {r["file"]: r for r in csv.DictReader(io.StringIO(raw))}


class Receipts:
    """Cache by name, with exact query and digest verification on each replay."""
    def __init__(self, offline=False):
        self.offline = offline
        self.rows = {}
        self.pins = c18_pins()
        self.clock = {}
        self.client = requests.Session()
        self.client.headers.update({"User-Agent": "Mozilla/5.0"})

    def get(self, market, source, file, url=None, headers=None):
        if REPO == RAW or REPO in RAW.parents or Path(file).name != file:
            raise ValueError("FX cache must be external")
        pin = self.pins.get(file, {})
        url = url or pin["url"]
        domain = urlparse(url).hostname
        if not url.startswith("https://") or domain not in {
                "freeserv.dukascopy.com", "raw.githubusercontent.com", "data-api.ecb.europa.eu",
                "query1.finance.yahoo.com", "www.federalreserve.gov"}:
            raise ValueError("Unexpected data host")
        path = RAW / file
        meta = RAW / (file + ".meta")
        if not (path.exists() and meta.exists()):
            if self.offline:
                raise FileNotFoundError(file)
            RAW.mkdir(parents=True, exist_ok=True)
            for attempt in range(3):
                time.sleep(max(0, self.clock.get(domain, 0) - time.monotonic()))
                self.clock[domain] = time.monotonic() + (2.5 if domain.startswith("query") else 1.2)
                try:
                    r = self.client.get(url, headers=headers, timeout=120, allow_redirects=False)
                except (requests.Timeout, requests.ConnectionError):
                    if attempt == 2:
                        raise
                else:
                    if r.status_code == 200:
                        break
                    if r.status_code < 500 or attempt == 2:
                        raise RuntimeError(f"{domain} HTTP {r.status_code}")
                time.sleep(3 ** (attempt + 1))
            stamp = pd.Timestamp.now("UTC").isoformat()
            entry = dict(url=url, sha256=hashlib.sha256(r.content).hexdigest(), fetched_utc=stamp)
            path.write_bytes(r.content)
            meta.write_text(json.dumps(entry))
        body, entry = path.read_bytes(), json.loads(meta.read_text())
        digest = hashlib.sha256(body).hexdigest()
        if (entry["url"] != url or entry["sha256"] != digest or
                (domain == "raw.githubusercontent.com" and pin and pin["sha256"] != digest)):
            raise ValueError(f"Different URL or body for {file}")
        self.rows[file] = dict(market=market, source=source, file=file, **entry)
        return body

    def span(self, file, dates):
        d = pd.DatetimeIndex(dates).dropna()
        self.rows[file].update(first=d.min().date() if len(d) else "",
                               last=d.max().date() if len(d) else "", records=len(d))


def official(rx):
    """C23 Fed H.10 extraction and synchronous ECB references. No interpolated fixings."""
    body = rx.get("multi", "Fed H.10", "h10.zip")
    fed = {}
    with zipfile.ZipFile(io.BytesIO(body)) as z, z.open("H10_data.xml") as xml:
        for _, node in ET.iterparse(xml):
            if not node.tag.endswith("}Series"):
                continue
            name = node.get("SERIES_NAME", "")
            key = node.get("CURRENCY")
            if name.startswith(("RXI_N.B.", "RXI$US_N.B.")) and key in PAIRS:
                if name.startswith("RXI$US") != (key in INVERTED):
                    raise ValueError("Wrong H.10 quote direction")
                s = {o.get("TIME_PERIOD"): float(o.get("OBS_VALUE")) for o in node
                     if o.tag.endswith("}Obs") and o.get("OBS_STATUS") == "A"}
                fed[key] = pd.Series(s, dtype=float).rename(index=pd.Timestamp).sort_index()
            node.clear()
    h = pd.DataFrame(fed)
    rx.span("h10.zip", h.index)
    body = rx.get("multi", "ECB reference", "ecb.csv", ECB)
    raw = pd.read_csv(io.BytesIO(body), parse_dates=["TIME_PERIOD"],
                      usecols=["TIME_PERIOD", "CURRENCY", "CURRENCY_DENOM", "OBS_VALUE"])
    if not raw.CURRENCY_DENOM.eq("EUR").all():
        raise ValueError("ECB denominator changed")
    e = raw.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    rx.span("ecb.csv", e.index)
    return in_scope(h), in_scope(e.div(e.USD, axis=0))


def valid(x, *, active=False):
    ok = (np.isfinite(x[OHLC]).all(axis=1) & (x.low > 0) & x.open.between(x.low, x.high)
          & x.close.between(x.low, x.high))
    return ok & x.high.gt(x.low) if active else ok


def ny_daily(a):
    """OANDA parquets are stamped by candle start, even on Sunday or across DST."""
    t = pd.to_datetime(a.time, unit="s", utc=True).dt.tz_convert(NY)
    if not ((t.dt.hour == 17) & (t.dt.minute == 0) & (t.dt.second == 0)).all():
        raise ValueError("OANDA row not stamped at NY 17:00")
    x = a.copy()
    x.index = t.dt.tz_localize(None).dt.normalize() + DAY
    if x.index.has_duplicates:
        raise ValueError("Duplicate OANDA sessions")
    return x.sort_index()


def oanda(rx, c):
    """C18 broker archive. Suppress pre-2005 collapsed ranges, including nonzero volume flats."""
    p = pair(c)
    parts = []
    for y in ([2010, 2020] if c == "CNH" else [2000, 2010, 2020]):
        f = f"OANDA_{p}_{p}_D_{y}-01-01_to_{y+9}-12-31.parquet"
        url = None
        if c in LATAM_AFRICA:
            url = f"https://raw.githubusercontent.com/bunqii/OANDA_{p}_{p}/{LATAM_AFRICA[c]}/D/{f}"
            f = "x_" + f
        data = rx.get(c, "OANDA NY17", f, url)
        a = ny_daily(pd.read_parquet(io.BytesIO(data), engine="pyarrow"))
        rx.span(f, a.index)
        parts.append(a)
    x = in_scope(pd.concat(parts))
    if x.index.has_duplicates:
        raise ValueError("Overlapping OANDA files")
    return x.loc[valid(x, active=True) & x.volume.gt(0), OHLC].loc["2005-01-01":"2026-11-30"]


def minute_sessions(t, a):
    """C18 minute windows. Use actual opens and require first and terminal hours for bounds."""
    if t.tz is not None or not t.is_monotonic_increasing or t.has_duplicates:
        raise ValueError("Need ordered unique New York wall minutes")
    x = pd.DataFrame(a, columns=OHLC, index=t)
    x = x[valid(x)]
    return bucket(x, minute=True)


def mt5(rx, c):
    parts = []
    for y in range(2000, 2005):
        file = f"{pair(c)}_PS_M1_{y}.csv.gz"
        raw = rx.get(c, "MT5 minute archive", file)
        x = pd.read_csv(io.BytesIO(gzip.decompress(raw)), usecols=["ts", *OHLC, "tick_volume"])
        x = x[x.tick_volume > 0]
        # Broker server wall time, UTC+2 winter / +3 summer. Midnight starts the NY day.
        t = pd.DatetimeIndex(pd.to_datetime(x.ts, unit="s")) - pd.Timedelta(hours=7)
        rx.span(file, t + pd.Timedelta(hours=7))
        parts.append(minute_sessions(t, x[OHLC].to_numpy()))
    return in_scope(pd.concat(parts))


def mt4(rx, c):
    """Numeric QHS4 records only. No downloaded code runs."""
    key = "qhs_xquotes_dictionary_candles.hpp"
    header = rx.get("multi", "MT4 compression dictionary", key).decode()
    dictionary = bytes(int(b, 16) for b in re.findall(r"0x([0-9A-Fa-f]{2})", header))
    if len(dictionary) != 102400:
        raise ValueError("Unknown QHS dictionary")
    decoder = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    file = f"qhs_{pair(c)}.qhs4"
    buf = rx.get(c, "MT4 FXCM minute archive", file)
    pos, = struct.unpack_from("<I", buf)
    n, = struct.unpack_from("<I", buf, pos)
    if pos + 8 + 10 * n != len(buf):
        raise ValueError("Unknown QHS record layout")
    t, a = [], []
    for day, size, start in struct.iter_unpack("<HII", buf[pos+4:-4]):
        if not START.value // DAY.value <= day < pd.Timestamp("2005-01-01").value // DAY.value:
            continue
        if start < 4 or start + size > pos:
            raise ValueError("Bad QHS bounds")
        block = decoder.decompress(buf[start:start+size], max_output_size=1440*16)
        data = np.frombuffer(block, dtype="<u4").reshape(1440, 4)
        slots = np.flatnonzero(data[:, 3] > 0)
        if len(slots) > 1:
            t.append(day*1440 + slots)
            a.append(data[slots])
    times = pd.to_datetime(np.concatenate(t), unit="m", utc=True).tz_convert(NY).tz_localize(None)
    rx.span(file, times)
    return in_scope(minute_sessions(times, np.concatenate(a) / 100000))


def bucket(x, *, minute=False, local=False, stale=False):
    """First and last active quote inside [17:00 NY, 17:00 NY), no carried hours."""
    x = x.sort_index().copy()
    if x.index.tz is not None or x.index.has_duplicates:
        raise ValueError("Expect unique local start stamps")
    x["date"] = (x.index + pd.Timedelta(hours=7)).normalize()
    x["slot"] = (x.index.hour + 7) % 24
    x = x[x.date.dt.weekday < 5]
    g = x.groupby("date")
    a = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
              close=("close", "last"), first_slot=("slot", "first"), last_slot=("slot", "last"),
              active_hours=("slot", "nunique"))
    a["age_hours"] = 23 - a.last_slot
    if not stale:
        a = a[a.age_hours == 0].copy()
    # A sparse proxy may have one active observation. In that case the
    # close is observed, while the open and both extrema remain absent.
    # Local business-hour panels do not trade around the clock. The reported
    # extrema use only active bars. No reconstruction from a triangulated close.
    if local:
        bounds = a.active_hours.ge(6)
        opening = a.active_hours.ge(2)
    else:
        # Early retail archives generally reopen Sunday at 18:00 NY.
        reopening = minute & (a.index.weekday == 0) & a.first_slot.eq(1)
        opening = a.first_slot.eq(0) | reopening
        bounds = a.active_hours.ge(18 if minute else 24) & opening
    if not minute:
        # C23: exclude isolated 2% hourly wicks from path observations.
        top = x[["open", "close"]].max(axis=1)
        bottom = x[["open", "close"]].min(axis=1)
        suspect = ((x.high.gt(1.02*top) & x.high.gt(1.0025*x.high.shift())) |
                   (x.low.lt(.98*bottom) & x.low.lt(.9975*x.low.shift())))
        bounds &= ~a.index.isin(x.loc[suspect, "date"])
    a.loc[~opening, "open"] = np.nan
    a.loc[~bounds | (a.high <= a.low), ["high", "low"]] = np.nan
    return in_scope(a[OHLC + ["active_hours", "age_hours"]])


def hourly(x, c, *, local=False, stale=False):
    x = x.loc[~x.index.duplicated(keep="last") & (x.index == x.index.floor("h"))].sort_index()
    # A single-price hour is evidence for an onshore *proxy* only if the
    # quote changed. Never accept a recycled flat quote as a NY close.
    x = x.loc[valid(x), OHLC]
    changed = x.close.ne(x.close.shift()) & x.close.shift().notna()
    x = x.loc[x.high.gt(x.low) | (stale & changed)]
    terminal = _ny_closes(x)
    x.index = x.index.tz_convert(NY).tz_localize(None)
    a = bucket(x, local=local, stale=stale)
    if not stale:
        a = a.loc[a.index.isin(terminal.index)]
        if not np.array_equal(a.close, terminal.reindex(a.index)):
            raise ValueError(f"NY close detector disagreement: {c}")
    return a


def duka(rx, c):
    """C23 paged BID feed, main-branch identity checks. Tail and pre-2005 use only."""
    p = pair(c)
    cursor = int((END + DAY).tz_localize("UTC").timestamp() * 1000)
    rows = []
    for i in range(20):
        options = dict(path="chart/json3", instrument=p[:3] + "/" + p[3:],
                       offer_side="BID", interval="1HOUR", time_direction="P",
                       last_update=cursor, limit=30000, splits="true", stocks="true", jsonp="a45")
        file = f"{c}_bid_{i}.json"
        body = rx.get(c, "Dukascopy hourly BID", file, DUKA + urlencode(options),
                      headers={"Referer": "https://freeserv.dukascopy.com/"}).strip()
        if not (body.startswith(b"a45(") and body.endswith(b");")):
            raise ValueError("Bad Dukascopy envelope")
        batch = [r for r in json.loads(body[4:-2]) or [] if isinstance(r, list) and len(r) == 6]
        dates = pd.to_datetime([r[0] for r in batch], unit="ms", utc=True)
        rx.span(file, dates)
        if not batch:
            break
        if dates.min().timestamp() * 1000 >= cursor:
            raise ValueError("No progress in Dukascopy history")
        rows.extend(batch)
        if c not in {"NOK", "SEK", "SGD"}:
            break
        cursor = min(r[0] for r in batch) - 1000
    with duka_guard.capture():
        clean = duka_guard.chart(p, rows)
    x = pd.DataFrame(clean, columns=["time", *OHLC, "volume"])
    x.index = pd.to_datetime(x.time, unit="ms", utc=True)
    return hourly(x, c)


def yahoo(rx, c, daily=False):
    """Keep daily Yahoo FX strictly out of every price input, including proxy data."""
    symbol = pair(c)
    query = "interval=1d&period1=946684800&period2=1798156800" if daily else "interval=1h&range=729d"
    file = c + ("_day.json" if daily else "_hour.json")
    url = YAHOO + quote(symbol+"=X", safe="") + "?" + query
    raw = rx.get(c, "Yahoo daily audit only" if daily else "Yahoo hourly", file, url)
    doc, = json.loads(raw)["chart"]["result"]
    meta = doc["meta"]
    if (meta["instrumentType"] != "CURRENCY" or meta["shortName"].replace("/", "") != symbol
            or meta["dataGranularity"] not in (("1d",) if daily else ("1h", "60m"))):
        raise ValueError("Unexpected Yahoo FX identity")
    stamp = pd.to_datetime(doc.get("timestamp", []), unit="s", utc=True)
    rx.span(file, stamp)
    x = pd.DataFrame(doc["indicators"]["quote"][0], index=stamp)
    if daily:
        local = stamp.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None)
        x.index = local.normalize()
        return in_scope(x.close[~x.index.duplicated(keep="first") & (x.close > 0)])
    return hourly(x, c, local=c in LOCAL, stale=c in SPARSE)


def mark(frame, source, quality="ny17", zone=NY, hour=17):
    x = frame.copy()
    x["source"] = source
    x["quality"] = quality
    x["close_utc"] = (x.index + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert("UTC")
    return x


def proxy(c, h, e):
    if c == "TWD":
        return mark(h[[c]].dropna().rename(columns={c: "close"}), "Fed H.10 noon", "proxy", NY, 12)
    x = e[[c]].dropna().rename(columns={c: "close"})
    if c == "BRL":
        x = x.drop(index=pd.Timestamp("2000-02-11"), errors="ignore")  # C23 ECB erratum
    if c == "MYR":
        x = x.loc["2005-07-22":]  # Exclude the fixed-rate regime.
    return mark(x, "ECB reference cross", "proxy", "Europe/Brussels", 16)


def gaps(x, c):
    """A missing active NY-roll session resets all windows. Never fill a path."""
    ix = x.index
    if not ix.is_monotonic_increasing or not ix.is_unique:
        raise ValueError(f"{c} unordered FX sessions")
    cal = pd.bdate_range(ix[0], ix[-1])
    closed = list(cal[fx_closed(cal)]) + list(C18_HOLIDAYS)
    if c in LOCAL:
        # This only excuses an absent observation. Retain prints on local holidays.
        first = ix[x.quality.eq("ny17") | x.source.eq("Yahoo within-session proxy")].min()
        if pd.notna(first):
            closed += list(holidays.country_holidays(LOCAL[c], years=range(first.year, ix[-1].year+1)))
    holiday = np.array(closed, dtype="datetime64[D]")
    d = ix.values.astype("datetime64[D]")
    missing = np.r_[False, np.busday_count(d[:-1]+1, d[1:], holidays=holiday) > 0]
    resets = x.quality.ne(x.quality.shift()) | (ix.to_series().diff() > 7*DAY)
    resets |= missing & (x.quality.eq("ny17") | x.source.eq("Yahoo within-session proxy"))
    resets |= x.source.ne(x.source.shift()) & x.quality.eq("proxy")
    return resets.astype(int)


def panel(rx, c, h, e, yahoo_hours):
    parts = []
    broker = None
    if c in NY_HOURLY | SPARSE:
        if c in SPARSE:
            current = mark(yahoo_hours, "Yahoo within-session proxy", "proxy")
        else:
            current = mark(yahoo_hours, "Yahoo NY17")
        # Only start with a full possible session, not the start of Yahoo's rolling window.
        current = current.loc["2024-03-13":]
        if current.empty or current.index[0] > pd.Timestamp("2024-03-31"):
            raise ValueError(f"{c} Yahoo rolling history has expired. Use the original cached response.")
        prior = proxy(c, h, e)
        parts.extend([prior.loc[prior.index < current.index[0]], current])
    else:
        broker = oanda(rx, c)
        tail = yahoo_hours if c == "THB" else duka(rx, c)
        if c in MT4:
            parts.append(mark(mt4(rx, c), "FXCM MT4 NY17"))
        elif c in MT5:
            parts.append(mark(mt5(rx, c), "MT5 NY17"))
        elif c != "CNH":
            start = pd.Timestamp("2005-01-01")
            if c in {"SEK", "NOK", "SGD"}:
                early = tail.loc[tail.index < start]
                parts.append(mark(early, "Dukascopy BID NY17"))
                start = early.index.min()
            prior = proxy(c, h, e)
            parts.append(prior.loc[prior.index < start])
        parts.append(mark(broker, "OANDA NY17"))
        parts.append(mark(tail.loc["2026-12-01":], "Yahoo NY17" if c == "THB" else "Dukascopy BID NY17"))
    out = pd.concat(parts).sort_index()
    out["market"] = c
    out["break_before"] = gaps(out, c)
    out["last_hour_end_utc"] = out.close_utc - pd.to_timedelta(out.age_hours, unit="h")
    out.index.name = "date"
    if not np.isfinite(out.close).all() or out.close.le(0).any():
        raise ValueError(f"{c} invalid close")
    bounded = out[out.high.notna()]
    if (not bounded.close.between(bounded.low, bounded.high).all()
            or not (bounded.open.isna() | bounded.open.between(bounded.low, bounded.high)).all()):
        raise ValueError(f"{c} invalid FX bounds")
    return out, broker


def alignment(series, reference):
    """Compare reported d with independent d-1, d, d+1 (weekdays), common dates only."""
    series, reference = series.dropna(), reference.dropna()
    cols = {}
    for label, k in [("previous", -1), ("same", 0), ("next", 1)]:
        days = series.index + pd.offsets.BDay(k)
        matched = reference.reindex(days).set_axis(series.index)
        cols[label] = 10000 * np.log(series / matched).abs()
    x = pd.DataFrame(cols).dropna()
    stat = x.median()
    return dict(first=x.index.min().date() if len(x) else "",
                last=x.index.max().date() if len(x) else "", n=len(x),
                **{f"median_abs_bp_{k}": v for k, v in stat.items()},
                closest=stat.idxmin() if len(x) >= 20 else "insufficient")


def check_dates(rx, c, hours, bars, broker, h, e):
    daily = yahoo(rx, c, daily=True)
    if broker is not None:
        ref, label = broker.close, "OANDA NY17"
    elif c in h:
        ref, label = h[c].dropna(), "Fed H.10 noon NY"
    else:
        ref, label = e[c].dropna(), "ECB synchronous reference"
    for window, lo, hi in [("through 2018", START, SPLIT-DAY), ("2019-26", SPLIT, END)]:
        origin = "Yahoo within-session proxy" if c in SPARSE else "Yahoo NY17"
        for name, s in [("Yahoo daily label", daily), (origin, hours.close)]:
            if window == "through 2018" and name != "Yahoo daily label":
                continue
            yield dict(market=c, pair=pair(c), input=name, reference=label, period=window,
                       **alignment(s.loc[lo:hi], ref.loc[lo:hi]))
    if c in MT4 | MT5 | {"SEK", "NOK", "SGD"}:
        early = bars[(bars.quality == "ny17") & (bars.index.year < 2005)]
        yield dict(market=c, pair=pair(c), input=early.source.iat[0],
                   reference="Fed H.10 noon NY", period="2000-04",
                   **alignment(early.close, h[c].loc["2000":"2004"]))


def run(*, offline=False, audit=False):
    rx = Receipts(offline)
    h, e = official(rx)
    frames, dates = [], []
    for c in PAIRS:
        hours = yahoo(rx, c)
        bars, broker = panel(rx, c, h, e, hours)
        print(c, len(bars), bars.index.min().date(), bars.index.max().date(),
              "ny17", bars.quality.eq("ny17").sum(), "open", bars.open.count(),
              "bounds", bars.high.count(), "starts", bars.break_before.sum(), flush=True)
        frames.append(bars.reset_index())
        if audit:
            dates.extend(check_dates(rx, c, hours, bars, broker, h, e))
    x = pd.concat(frames, ignore_index=True)
    for col in ("close_utc", "last_hour_end_utc"):
        x[col] = x[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    fields = ["market", "date", *OHLC, "close_utc", "source", "quality", "break_before",
              "active_hours", "age_hours", "last_hour_end_utc"]
    target = WORK / "bars.csv.gz"
    temporary = WORK / "bars.tmp.csv.gz"
    x[fields].to_csv(temporary, compression={"method": "gzip", "mtime": 0}, index=False)
    temporary.replace(target)
    receipts = pd.DataFrame(rx.rows.values()).sort_values(["market", "file"])
    receipts["records"] = receipts.records.astype("Int64")
    receipts.to_csv(WORK / "sources.csv", index=False)
    if audit:
        pd.DataFrame(dates).to_csv(OUT / "fx_dating.csv", index=False, float_format="%.4f")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline", action="store_true", help="Require cached public files")
    cli.add_argument("--audit", action="store_true", help="Run alignment checks after design freeze")
    run(**vars(cli.parse_args()))
