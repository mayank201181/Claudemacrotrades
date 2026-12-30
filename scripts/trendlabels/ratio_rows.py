"""Dated, level-free cross-market rows for the scheduled Trend labels build.

Use add_ratios() with the private TL1 document and the same normalized frames
as the desk summary. No raw response, unfiltered exception or absolute series
belongs on the public branch. The stand-alone TL1 reader remains stdlib-only.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, time
from http.client import HTTPException
import json
from math import isclose, isfinite
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from history import europe_benchmarks
from scripts.freshness import is_session, lag, prior_close
from technicals.data import exchange_calendar

from . import trendlabels as tl


@dataclass(frozen=True)
class Spec:
    left: str
    right: str
    kind: str
    calendar: str
    ny_hour: int
    source: str
    up: str


UST = "US Treasury daily par yields"
MOF = "Japan MOF 15:00 JST JGB curve"
METALS = "Yahoo unadjusted COMEX front futures, rolls included"
CASH = "Yahoo local cash closes on the same date"
SPECS = {
    "US2Y10Y": Spec("UST10Y", "UST2Y", "spread", "XSIF", 17, UST,
                    "10Y minus 2Y widens in bp (steeper)"),
    "US5Y30Y": Spec("UST30Y", "UST5Y", "spread", "XSIF", 17, UST,
                    "30Y minus 5Y widens in bp (steeper)"),
    "US_DE_10Y": Spec("UST10Y", "BUND10Y", "spread", "XSIF+DE", 17,
                      UST + " and Bundesbank BBSSY current Bund, Frankfurt midday",
                      "US minus German 10Y widens in bp"),
    "US_JP_2Y": Spec("UST2Y", "JGB2Y", "spread", "XSIF+JPY", 17, UST + " and " + MOF,
                     "US minus Japanese 2Y widens in bp"),
    "US_JP_10Y": Spec("UST10Y", "JGB10Y", "spread", "XSIF+JPY", 17, UST + " and " + MOF,
                      "US minus Japanese 10Y widens in bp"),
    "COPPER_GOLD": Spec("COPPER", "GOLD", "ratio", "XCME", 17, METALS + " (HG=F / GC=F)",
                        "copper outperforms gold"),
    "GOLD_SILVER": Spec("GOLD", "SILVER", "ratio", "XCME", 17, METALS + " (GC=F / SI=F)",
                        "gold outperforms silver"),
    "NDX_SPX": Spec("NDX", "SPX", "ratio", "XNYS", 16, CASH + " (^NDX / ^GSPC)",
                    "Nasdaq 100 outperforms S&P 500"),
    "HSI_SPX": Spec("HSI", "SPX", "ratio", "XNYS+XHKG", 16, CASH + " (^HSI / ^GSPC, HK closes first)",
                    "Hang Seng outperforms S&P 500 in local terms"),
    "KOSPI_SPX": Spec("KOSPI", "SPX", "ratio", "XNYS+XKRX", 16, CASH + " (^KS11 / ^GSPC, Korea closes first)",
                      "KOSPI outperforms S&P 500 in local terms"),
    "SPX_UTEN": Spec("SP500TR", "UTEN_TR", "ratio", "XNYS", 16,
                     "Yahoo ^SP500TR / UTEN 10Y Treasury note ETF, distributions reinvested (ETF proxy)",
                     "equity total return exceeds the 10Y note ETF total return"),
    "VIX": Spec("VIX", "", "percentile", "XNYS", 17, "Cboe VIX via Yahoo ^VIX",
                "cash implied volatility rises"),
}

# Additional inputs stay local. Use the existing Bundesbank parser to verify
# issue, unit and flags. A euro-area AAA curve cannot stand in for Germany.
MOF_ROOT = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
YAHOO_ROOT = "https://query1.finance.yahoo.com/v8/finance/chart/"
TOKYO = ZoneInfo("Asia/Tokyo")


class InvalidObservation(ValueError):
    """A fixed, level-free explanation safe for the public error field."""


def _download(url):
    with urlopen(Request(url, headers=tl.UA), timeout=15) as response:
        return response.read()


def _series(values):
    s = pd.Series(values, dtype=float).sort_index()
    s.index = pd.to_datetime(s.index)
    return s


def _bund(read):
    spec = europe_benchmarks.route("DE10Y")
    key = spec["symbol"]
    values = europe_benchmarks._bund(read(spec["source_url"]), key)[key]
    return _series(values) * 100  # percent to bp


def _mof2(read):
    values = {}
    for path in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        lines = read(MOF_ROOT + path).decode("cp932", errors="replace").splitlines()
        if not lines or "(Unit : %)" not in lines[0]:
            raise InvalidObservation("MOF unit")
        rows = csv.DictReader(lines[1:])
        if not {"Date", "2Y", "10Y"} <= set(rows.fieldnames or []):
            raise InvalidObservation("MOF maturity")
        part = {}
        for row in rows:
            key = (row.get("Date") or "").strip()
            value = (row.get("2Y") or "").strip()
            if key[:1].isdigit() and value not in {"", "-"}:
                d = datetime.strptime(key, "%Y/%m/%d").date()
                if d in part or not isfinite(float(value)):
                    raise InvalidObservation("MOF invalid observation")
                part[d] = float(value) * 100
        if not part:
            raise InvalidObservation("MOF empty")
        values.update(part)
    return _series(values)


def _yahoo_total(read, symbol, due):
    """Same-day total returns. Do not put a yield or ex-distribution jump in the denominator."""
    suffix = "?range=5y&interval=1d" + ("&events=div%2Csplits" if symbol == "UTEN" else "")
    raw = json.loads(read(YAHOO_ROOT + quote(symbol, safe="") + suffix))
    packet, = raw["chart"]["result"]
    m = packet["meta"]
    kind = "ETF" if symbol == "UTEN" else "INDEX"
    if (m["symbol"], m["currency"], m["instrumentType"], m["exchangeTimezoneName"]) != (
            symbol, "USD", kind, "America/New_York"):
        raise InvalidObservation("Unexpected Yahoo series")
    ts = pd.to_datetime(packet["timestamp"], unit="s", utc=True).tz_convert(tl.NY)
    bars = pd.DataFrame(packet["indicators"]["quote"][0], index=ts.normalize().tz_localize(None))
    bars["adj"] = packet["indicators"]["adjclose"][0]["adjclose"]
    bars = bars.loc[bars.index <= pd.Timestamp(due)]
    # During the final minute the daily candle can already be cached with
    # today's date. Require a closing quote for the latest same-day bar.
    final = datetime.fromtimestamp(m["regularMarketTime"], tl.NY)
    if final < _cash_close(due):
        bars = bars.loc[bars.index < pd.Timestamp(due)]
    # Yahoo blanks the latest close for hours at a time. The row then ends a session earlier and says so. A gap
    # anywhere else still rejects the series.
    if len(bars) and bars[["close", "adj"]].iloc[-1].isna().any():
        bars = bars.iloc[:-1]
    if (bars.empty or bars.index.has_duplicates or not bars.index.is_monotonic_increasing
            or not np.isfinite(bars[["close", "adj"]]).all().all()
            or not bars[["close", "adj"]].gt(0).all().all()):
        raise InvalidObservation("Incomplete cash series")
    if symbol == "^SP500TR":
        return bars.close
    events = packet.get("events") or {}
    if events.get("splits") or not bars.volume.gt(0).all():
        raise InvalidObservation("ETF split or inactive close")
    cash = pd.Series(0.0, index=bars.index)
    for event in (events.get("dividends") or {}).values():
        d = datetime.fromtimestamp(event["date"], tl.NY).date()
        if d > bars.index[-1].date() or d < bars.index[0].date():
            continue
        amount = float(event["amount"])
        if pd.Timestamp(d) not in cash.index or not (isfinite(amount) and amount > 0):
            raise InvalidObservation("Unmatched distribution")
        cash.at[pd.Timestamp(d)] += amount
    # Reinvest on ex-date. Vendor adjustments are only a check on event
    # coverage. A later distribution cannot rescale the historical input.
    gross = (bars.close + cash) / bars.close.shift()
    if not cash.gt(0).any() or (gross - bars.adj / bars.adj.shift()).abs().max() > 2e-4:
        raise InvalidObservation("Distribution coverage")
    gross.iloc[0] = 1.0
    return gross.cumprod()


def _last_mof_date(now):
    """Publication is expected at 08:30 JST on the following Japanese business day."""
    local = now.astimezone(TOKYO)
    release = local.date()
    if local.time() < time(8, 30) or not is_session("JPY", release):
        release = prior_close(release, "JPY", "daily")
    return prior_close(release, "JPY", "daily")


def _cash_close(day):
    return exchange_calendar("XNYS", day.year).session_close(day).to_pydatetime()


def _due(spec, now):
    local = now.astimezone(tl.NY)
    day = local.date()
    if not is_session(spec.calendar, day):
        return prior_close(day, spec.calendar, "daily")
    if spec.ny_hour == 16:  # including US half-days
        closed = now >= _cash_close(day)
    else:
        closed = local.hour >= spec.ny_hour
    return day if closed else prior_close(day, spec.calendar, "daily")


def _clean(s, due, calendar):
    if (not isinstance(s.index, pd.DatetimeIndex) or s.index.tz is not None or s.index.has_duplicates
            or s.index.hasnans or not s.index.equals(s.index.normalize()) or not s.index.is_monotonic_increasing):
        raise InvalidObservation("Invalid session dates")
    s = s.loc[:pd.Timestamp(due)].astype(float).dropna()
    if not np.isfinite(s).all():
        raise InvalidObservation("Invalid observation")
    return s[[is_session(calendar, d.date()) for d in s.index]]


def _verified_rate(symbol, frames, labels):
    # The same tenor can also exist as a different Technicals instrument.
    # Require the official TL1 fixing and bp scale for the normalized frame.
    row = labels[symbol]
    tenor = symbol[3:-1]
    name = f"US Treasury par curve {tenor} Yr" if symbol.startswith("UST") else f"MOF JGB curve {tenor}Y"
    if row["source"] != name or not row["close_only"]:
        raise InvalidObservation("Unofficial rate")
    s = frames[symbol].close
    stamp = pd.Timestamp(row["last_date"])
    if stamp not in s.index or not isclose(float(s.loc[stamp]), row["level"] * 100, abs_tol=1e-7):
        raise InvalidObservation("Rate fixing or unit mismatch")
    return s.loc[:stamp]


def _synthetic(asset, frames, labels, now, read):
    spec = SPECS[asset]
    due = _due(spec, now)

    def close(symbol):
        if symbol == "JGB2Y":
            s = _mof2(read)
        elif symbol == "BUND10Y":
            s = _bund(read)
        elif symbol in {"SP500TR", "UTEN_TR"}:
            s = _yahoo_total(read, "^SP500TR" if symbol == "SP500TR" else "UTEN", due)
        elif spec.kind == "spread":
            s = _verified_rate(symbol, frames, labels)
        else:
            s = frames[symbol].close
        cutoff = min(due, _last_mof_date(now)) if symbol.startswith("JGB") else due
        s = _clean(s, cutoff, spec.calendar)
        if spec.kind != "spread" and s.le(0).any():
            raise InvalidObservation("Nonpositive close")
        return s

    if asset == "VIX":
        # Keep genuine OHLC for TL1 and Technicals. The displayed VIX statistic
        # is only a percentile and the raw close never leaves the private build.
        s = close(asset)
        x = frames[asset].loc[s.index, ["open", "high", "low", "close"]].astype(float)
        observed = x.high.notna() & x.low.notna()
        valid = np.isfinite(x.high) & np.isfinite(x.low) & x.high.ge(s) & s.ge(x.low) & x.low.gt(0)
        if (observed & ~valid).any():
            raise InvalidObservation("Invalid VIX range")
        x.loc[~observed, ["high", "low"]] = np.nan
        return x, due

    # Technicals already carries same-date, official US par slopes. Keep its
    # longer history and compare every shared date to the independent TL1 legs.
    base = None
    if asset in {"US2Y10Y", "US5Y30Y"} and asset in frames:
        base = _clean(frames[asset].close, due, spec.calendar)
    if base is not None and (spec.left not in labels or spec.right not in labels):
        s = base
    else:
        a, b = close(spec.left).align(close(spec.right), join="inner")
        s = a - b if spec.kind == "spread" else a / b
        if base is not None and not base.empty:
            difference = (base - s).dropna()
            if difference.empty or difference.abs().max() > 1e-6:
                raise InvalidObservation("Conflicting par slopes")
            s = s.combine_first(base)
    if not np.isfinite(s).all():
        raise InvalidObservation("Invalid synthetic close")
    if spec.kind == "spread":
        s = s.round(6)  # remove binary subtraction noise at zero or equal fixings
    # Leg extrema were observed at different times. Synthetic highs/lows would
    # bias both ATR and momentum. TL1's close-only path uses absolute changes.
    return s.rename("close").to_frame().reindex(columns=["open", "high", "low", "close"]), due


def _row(asset, frame, due, now, meta):
    from .ta_metrics import rank, tl_bars

    bars = tl_bars(frame)
    spec = SPECS[asset]
    note = "Close only, same-date observations, no forward fills" if spec.right else "Percentile of VIX closes"
    if spec.right.startswith("JGB"):
        note += ". MOF normally releases on the next Japanese business day"
    a = dict(id=asset, cls="ratio", dp=2, up=spec.up)
    behind = lag(spec.calendar, bars[-1][0], due)
    r = tl.make_row(a, bars, spec.source, note, now, expected=due, behind=behind)
    meta.update(last_bar_date=bars[-1][0].isoformat(), sessions_behind=behind,
                status="stale" if behind else "fresh")
    if asset == "VIX":
        pct, n = rank(frame.close)
        meta.update(close_pct_5y=pct, close_pct_n=n)
        r.update(close_pct_5y=pct, close_pct_n=n, spread_atr=None, er60=None, er60_median=None)
    r.update(as_of=meta["as_of"], last_bar_date=meta["last_bar_date"])
    return r


def add_ratios(doc, frames, classes, as_of, *, read=_download):
    """Append TL1 rows, extend private summary inputs, and return level-free provenance by ID.

    The internal doc must precede tl.public_view(). Frames use naive session
    dates, TL1 identifiers for native assets and basis points for all rates.
    Missing or suspect inputs are isolated by row and reported without values.
    """
    now = pd.Timestamp(as_of)
    if now.tzinfo is None:
        raise ValueError("A zoned as-of time is required")
    now = now.tz_convert("UTC").to_pydatetime()
    labels = {r["asset"]: r for r in doc["rows"]}
    if doc.get("public") or labels.keys() & SPECS.keys():
        raise ValueError("Expected a private base TL1 build")
    manifest = {}
    for asset, spec in SPECS.items():
        meta = dict(kind=spec.kind, source=spec.source, up_means=spec.up, as_of=now.isoformat(),
                    last_bar_date=None, sessions_behind=None)
        manifest[asset] = meta
        try:
            frame, due = _synthetic(asset, frames, labels, now, read)
            if len(frame) < 140:
                raise InvalidObservation("Insufficient joint sessions")
        except (OSError, HTTPException) as exc:
            meta.update(status="source_blocked", reason=type(exc).__name__)
        except InvalidObservation as exc:
            meta.update(status="unavailable", reason=str(exc))
        except (KeyError, ValueError, TypeError, OverflowError, IndexError, csv.Error) as exc:
            meta.update(status="unavailable", reason="Missing or malformed leg (" + type(exc).__name__ + ")")
        else:
            row = _row(asset, frame, due, now, meta)
            doc["rows"].append(row)
            frames[asset], classes[asset] = frame, "ratio"
            continue
        doc["errors"][asset] = f"{meta['status']} ({meta['reason']})"
    doc["n_assets"] += len(SPECS)
    doc["n_rows"] = len(doc["rows"])
    doc["n_stale"] = sum(r["stale"] for r in doc["rows"])
    doc["reversals"] = tl.reversals(doc["rows"])
    return manifest
