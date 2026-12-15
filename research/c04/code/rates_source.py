"""C04 sovereign rates, bp. Archive once per observation clock. No signal scoring.

The pinned C01 tree and repo root must be on PYTHONPATH. Run as a separate
process because C01 scopes the Hybrid transport to a private capture.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import json
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

import exchange_calendars as xc
import holidays
import numpy as np
import pandas as pd
import requests

from hybrid import market_sources as ms, transport
from research.c01 import yields as c01
from technicals import data, feeds

NY = "America/New_York"
ZONE = dict(US=NY, DE="Europe/Berlin", JP="Asia/Tokyo", UK="Europe/London", AU="Australia/Sydney")
H15 = ("https://www.federalreserve.gov/datadownload/Output.aspx?"
       "filetype=csv&label=include&lastObs=&layout=seriescolumn&rel=H15"
       "&series=bf17364827e38702b42a58cf8eaa3f78&type=package")
US_CURVE = {2: "US2Y", 5: "US5Y", 10: "US10Y_PAR"}
PUBLIC = c01.PERMITTED | {"www.federalreserve.gov", urlsplit(ms.YAHOO).hostname}
# Clocks and first admissible dates are checked by rates_audit.py against the
# original MOF press announcements and BoE methodology, not fitted to outcomes.
JP_LAUNCH = pd.Timestamp("2010-03-02")
JP_NEW_TIME = pd.Timestamp("2011-08-01")
UK_START = pd.Timestamp("2000-01-01")
# Archive boundary documented by Treasury, separately verified on the tape.
US_ARCHIVE = pd.Timestamp("1990-01-01")
NOT_AVAILABLE = ("No verified daily German benchmark close. ECB FM/IRS/YC: "
                 "no German daily series returned. Bundesbank noon reference "
                 "not an end-of-day fixing. No euro-area substitute.")
NAMES = {
    "US2Y": "Treasury 2Y par CMT",
    "US5Y": "Treasury 5Y par CMT",
    "US10Y_PAR": "Treasury 10Y par CMT, curve input only",
    "US2Y10Y": "Treasury 10Y minus 2Y CMT on common fixing dates",
    "US10Y": "Yahoo Finance Cboe ^TNX 10Y Treasury yield index, unadjusted",
    "JP2Y": "MOF 2Y JGB constant maturity",
    "JP5Y": "MOF 5Y JGB constant maturity",
    "JP10Y": "MOF 10Y JGB constant maturity",
    "UK10Y": "BoE nominal par yield IUDMNPY",
    "AU10Y": "RBA F2 closing assessment FCMYGBAG10D",
    **{f"DE{n}Y": "German Federal benchmark" for n in (2, 5, 10)},
}


class Archive(c01.Archive):
    """C01 integrity check with snapshot-scoped paths and two more public hosts."""

    def request(self, url, *, timeout=30, **kwargs):
        host = urlsplit(url).hostname
        if host not in PUBLIC or not url.startswith("https://"):
            raise ValueError("Unexpected sovereign data host")
        filename = self.root / "files" / sha256(url.encode()).hexdigest()
        sidecar = filename.with_suffix(".json")
        if self.mode == "fetch" and not sidecar.exists():
            filename.parent.mkdir(exist_ok=True, parents=True)
            reply = requests.get(url, timeout=max(timeout, 30), allow_redirects=False,
                                 headers={"User-Agent": transport.PLAIN_UA_HOSTS.get(host, transport.UA)})
            if reply.status_code != 200:
                raise RuntimeError(f"HTTP {reply.status_code} from {host}")
            body = reply.content
            if not body or body.lstrip().lower().startswith((b"<html", b"<!doctype")):
                raise ValueError("Invalid sovereign response")
            filename.write_bytes(body)
            receipt = {
                "url": url,
                "path": str(filename.relative_to(self.root.parent)),
                "fetched_utc": datetime.now(timezone.utc).isoformat(),
                "sha256": sha256(body).hexdigest(),
            }
            sidecar.write_text(json.dumps(receipt, sort_keys=True) + "\n")
        receipt = json.loads(sidecar.read_text())
        body = filename.read_bytes()
        if (receipt["sha256"] != sha256(body).hexdigest() or receipt["url"] != url or
                receipt["path"] != str(filename.relative_to(self.root.parent))):
            raise ValueError("Sovereign source digest mismatch")
        self.seen[url] = receipt
        return body


def _series(values):
    out = pd.Series(values, dtype=float).mul(100)
    out.index = pd.to_datetime(out.index)
    return out.loc[np.isfinite(out) & (out.index.weekday < 5)].sort_index()


def _us(store, as_of):
    """Federal Reserve H.15 before the Treasury archive. Neither offers opens."""
    old = pd.read_csv(BytesIO(store.get(H15)), skiprows=5, index_col="Time Period",
                      parse_dates=True, na_values=["ND"])
    par = {}
    for tenor, asset in US_CURVE.items():
        key = f"RIFLGFCY{tenor:02d}_N.B"
        prior = _series(old[key])
        with patch.object(transport, "get_bytes", store.get):
            rows, _ = ms._treasury(f"US{tenor}Y", US_ARCHIVE.date(), as_of.date())
        official = _series(rows)
        # Same units and fixing. A mismatch is a source integrity failure.
        overlap = (prior - official).abs().dropna()
        if overlap.empty or overlap.median() > 1e-8 or official.index[0].year != US_ARCHIVE.year:
            raise AssertionError(f"{asset}: inconsistent CMT histories")
        par[asset] = pd.concat([prior[prior.index < US_ARCHIVE], official])
    par["US2Y10Y"] = (par["US10Y_PAR"] - par["US2Y"]).dropna()
    return par


def _tnx(store, as_of, par, log):
    # Earlier than A49: use all valid history in the native ^TNX series.
    url = ms.YAHOO + "%5ETNX?" + urlencode({
        "interval": "1d", "period1": int(pd.Timestamp("1950-01-01", tz="UTC").timestamp()),
        "period2": int((as_of + pd.Timedelta(days=1)).normalize().timestamp()),
    })
    raw = json.loads(store.get(url))["chart"]["result"][0]
    meta = raw["meta"]
    zone = meta["exchangeTimezoneName"]
    if (zone != "America/Chicago" or meta["symbol"] != "^TNX" or meta["instrumentType"] != "INDEX"
            or meta.get("isCMEFuture")):
        raise AssertionError("Expected Cboe Treasury yield ^TNX")
    dates = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None).normalize()
    quotes = pd.DataFrame(raw["indicators"]["quote"][0], index=dates)[feeds.OHLC]
    fetched = pd.Timestamp(store.seen[url]["fetched_utc"])
    forming = feeds.forming_day(meta, zone, int(fetched.timestamp()))
    if forming is not None:
        quotes = quotes[quotes.index != forming]
    bars = data.clean(quotes.loc[:data.clock("US10Y", as_of)[0]].mul(100), "US10Y", log)
    diff = (bars.close - par).abs().dropna()
    early = diff[diff.index.year < 2015]
    if early.empty or early.median() > 10:
        raise AssertionError("Cboe/Treasury yield scale")
    data.record(log, "US10Y", diff.index[diff > 25], "flag", "close_vs_par_gt_25bp")
    return bars


def _japan(store):
    parts = []
    for page in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        table = pd.read_csv(BytesIO(store.get(ms.MOF + page)), skiprows=1, encoding="cp932",
                            na_values=["-"], usecols=["Date", "2Y", "5Y", "10Y"])
        table.index = pd.to_datetime(table.pop("Date"), format="%Y/%m/%d", errors="coerce")
        parts.append(table[table.index.notna()])
    quotes = pd.concat(parts)
    quotes = quotes[~quotes.index.duplicated(keep="last")].sort_index()
    quotes = quotes.loc[JP_LAUNCH:]
    return {"JP" + tenor: _series(quotes[tenor]) for tenor in quotes.columns}


def _clock(dates, zone, minutes):
    return (dates + pd.to_timedelta(minutes, unit="m")).tz_localize(zone).tz_convert("UTC")


def _working_dates(dates, ccy):
    years = range(dates[0].year, dates[-1].year + 2)
    if ccy == "JP":
        days = set(holidays.JP(years=years))
        # Japanese statutory bank closures are not all public holidays.
        for y in years:
            for month, day in [(1, 2), (1, 3), (12, 31)]:
                days.add(datetime(y, month, day).date())
    elif ccy == "UK":
        days = set(holidays.UK(subdiv="England", years=years))
    elif ccy == "AU":
        days = set(holidays.AU(subdiv="NSW", years=years))
    else:
        raise ValueError(ccy)
    return np.busdaycalendar(holidays=np.array(sorted(days), dtype="datetime64[D]"))


def _publication(asset, dates):
    ccy = asset[:2]
    zone = ZONE[ccy]
    if asset == "US10Y":
        cut = _clock(dates, NY, 15 * 60)
        nyse = xc.get_calendar("XNYS", start=dates[0], end=dates[-1]).closes.reindex(dates)
        close = pd.DatetimeIndex(nyse)
        # Earlier C01 feature cutoff, later 15:00 for other markets seeing TNX.
        return cut.where(close.isna() | (cut <= close), close), cut
    if ccy == "US":
        publication = dates.where(dates >= US_ARCHIVE, dates + pd.Timedelta(days=14))
        # Delay the first Treasury observations until the last pre-archive H.15
        # values can enter. A moving window never consumes unpublished history.
        publication = pd.DatetimeIndex(publication.to_series().cummax())
        return _clock(dates, NY, 15 * 60 + 30), _clock(publication, NY, 18 * 60)
    cal = _working_dates(dates, ccy)
    def next_open(x, n):
        day = x.values.astype("datetime64[D]") + np.timedelta64(1, "D")
        return pd.DatetimeIndex(np.busday_offset(day, n - 1, roll="forward", busdaycal=cal))
    if ccy == "JP":
        nxt = next_open(dates, 1)
        # MOF reports around 11:00, later 09:30. Add a 30-minute buffer.
        minutes = np.where(nxt < JP_NEW_TIME, 11 * 60 + 30, 10 * 60)
        return _clock(dates, zone, 15 * 60), _clock(nxt, zone, minutes)
    if ccy == "UK":
        nxt = next_open(dates, 1)
        # Official holiday pause, per the BoE's yield curve release notice.
        paused = (nxt > "2026-12-18") & (nxt < "2027-01-04")
        nxt = nxt.where(~paused, pd.Timestamp("2027-01-04"))
        return _clock(dates, zone, 16 * 60 + 30), _clock(nxt, zone, 13 * 60)
    if ccy == "AU":
        earliest = next_open(dates, 2)
        friday = earliest + pd.to_timedelta((4 - earliest.weekday) % 7, unit="D")
        release = np.busday_offset(friday.values.astype("datetime64[D]"), 0,
                                   roll="forward", busdaycal=cal)
        return _clock(dates, zone, 17 * 60), _clock(pd.DatetimeIndex(release), zone, 15 * 60)
    raise ValueError(asset)


def _write_bar(asset, frame, target, cutoff):
    status, info = "unavailable", NOT_AVAILABLE
    expected = data.clock("US10Y" if asset.startswith("US") else asset[:2] + "10Y", cutoff)[0]
    if frame is None:
        frame = pd.DataFrame(columns=[*feeds.OHLC, "cut_utc", "available_utc"],
                             index=pd.DatetimeIndex([], name="date"))
    else:
        if isinstance(frame, pd.Series):
            frame = frame.rename("close").to_frame().reindex(columns=feeds.OHLC)
        frame = frame.loc[:expected].copy().rename_axis("date")
        if frame.empty or frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
            raise ValueError("Invalid sovereign calendar")
        frame["cut_utc"], frame["available_utc"] = _publication(asset, frame.index)
        frame = frame[(frame.cut_utc <= cutoff) & (frame.available_utc <= cutoff)]
        if (frame.empty or (frame.available_utc < frame.cut_utc).any() or
                not frame.available_utc.is_monotonic_increasing):
            raise ValueError("Invalid sovereign information stamp")
        if asset != "US10Y" and frame[["open", "high", "low"]].notna().any().any():
            raise AssertionError("Range or open on official fixing")
        lag = (expected - frame.index[-1]).days
        status = "stale" if lag else "fresh"
        info = {
            "US": "H.15 before Treasury archive, 14d lag there. Treasury at 18:00 New York thereafter.",
            "JP": "MOF. Pre-launch backfill suppressed. Next bank day 11:30 then 10:00 Tokyo.",
            "UK": "BoE IUDMNPY. Post-VRP. Following bank day 13:00 London, holiday pause observed.",
            "AU": "RBA F2. Friday 15:00 Sydney through two bank days earlier. Historical methods vary.",
        }[asset[:2]] + " No open or range."
        if asset == "US10Y":
            info = "15:00 New York cutoff capped at NYSE close. Yield index, no verified executable fill."
        if lag:
            info += f" Stale by {lag} calendar days versus last expected weekday."
    for col in ("cut_utc", "available_utc"):
        if len(frame):
            frame[col] = frame[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    frame.to_csv(target / "bars" / f"{asset}.csv", float_format="%.17g")
    return dict(asset=asset, asset_class="Rates", source=NAMES[asset], status=status, detail=info,
                first=frame.index[0].date() if len(frame) else "",
                last=frame.index[-1].date() if len(frame) else "", n=len(frame), unit="bp",
                expected=expected.date(), bar_type=("ohlc" if asset == "US10Y" else
                                                   "close-only" if len(frame) else "unavailable"),
                last_available_utc=frame.available_utc.iloc[-1] if len(frame) else "")


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    raw, target = Path(raw), Path(target)
    (target / "bars").mkdir(parents=True, exist_ok=True)
    store = Archive(raw / cutoff.strftime("%Y%m%dT%H%M%SZ"), "fetch" if fetch else "replay")
    quotes = _us(store, cutoff)
    log = []
    quotes["US10Y"] = _tnx(store, cutoff, quotes["US10Y_PAR"], log)
    quotes.update(_japan(store))
    with patch.object(transport, "get_bytes", store.get):
        uk, _ = ms._boe(UK_START.date(), data.clock("UK10Y", cutoff)[0].date())
        au, _ = ms._rba(pd.Timestamp("1950-01-01").date(), data.clock("AU10Y", cutoff)[0].date())
    if store.errors:
        raise ValueError("Incomplete rates archive")
    quotes.update(UK10Y=_series(uk).loc[UK_START:], AU10Y=_series(au))
    rows = [_write_bar(a, quotes.get(a), target, cutoff) for a in NAMES]
    pd.DataFrame(rows).to_csv(target / "coverage_rates.csv", index=False)
    pd.DataFrame(log, columns=["asset", "date", "action", "reason"]).to_csv(
        target / "cleaning_rates.csv", index=False)
    ledger = pd.DataFrame(store.seen.values()).sort_values("path")
    ledger.to_csv(target / "sources_rates.csv", index=False)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff", type=pd.Timestamp)
    parser.add_argument("--fetch", action="store_true")
    out = build(**vars(parser.parse_args()))
    print(out[["asset", "status", "first", "last", "n", "bar_type"]].to_string(index=False))
