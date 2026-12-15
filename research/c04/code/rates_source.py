"""Daily US, Japanese and UK sovereign rates for descriptive charts, in basis points.

A snapshot is keyed by the UTC cutoff. Only --fetch may contact the network.
No price proxy, interpolation, forecast outcome or trading calculation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import holidays
import numpy as np
import pandas as pd
import requests

NY = "America/New_York"
ZONE = {"US": NY, "JP": "Asia/Tokyo", "UK": "Europe/London"}
H15 = ("https://www.federalreserve.gov/datadownload/Output.aspx?"
       "filetype=csv&label=include&lastObs=&layout=seriescolumn&rel=H15"
       "&series=bf17364827e38702b42a58cf8eaa3f78&type=package")
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/"
            "interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-")
MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
BOE = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
PUBLIC = {urlsplit(url).hostname for url in (H15, TREASURY, MOF, BOE)}
# Official MOF notices p220226.htm, p220623.htm, p230729.htm. See rates_notes.md.
JP_LAUNCH = pd.Timestamp("2010-03-02")
JP_ORIGINAL_START = pd.Timestamp("2002-08-01")
JP_EARLIER_ARCHIVE = pd.Timestamp("2010-06-23")
JP_NEW_TIME = pd.Timestamp("2011-08-01")
# First full calendar year after the published BoE VRP methodology.
UK_BOUNDARY = pd.Timestamp("2000-01-01")
US_ARCHIVE = pd.Timestamp("1990-01-01")
NAMES = {
    "US2Y": "Federal Reserve H.15 and US Treasury par 2Y constant maturity",
    "US10Y": "Federal Reserve H.15 and US Treasury par 10Y constant maturity",
    "US2Y10Y": "US 10Y minus 2Y par yields on common fixing dates",
    "JP10Y": "MOF 10Y JGB constant maturity",
    "UK10Y": "BoE nominal 10Y gilt par yield IUDMNPY",
}


class Archive:
    """Acquire and validate only the direct public sources used for these charts."""

    def __init__(self, raw, cutoff, fetch):
        self.root = Path(raw) / cutoff.strftime("%Y%m%dT%H%M%SZ")
        self.fetch = fetch
        self.seen = {}

    def get(self, url):
        host = urlsplit(url).hostname
        if host not in PUBLIC or not url.startswith("https://"):
            raise ValueError("Unexpected sovereign data host")
        filename = self.root / "files" / sha256(url.encode()).hexdigest()
        sidecar = filename.with_suffix(".json")
        if self.fetch and not sidecar.exists():
            filename.parent.mkdir(exist_ok=True, parents=True)
            reply = requests.get(url, timeout=45, allow_redirects=False,
                                 headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                                          "AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36"})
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


def _bp(x):
    series = pd.to_numeric(x, errors="raise").dropna().astype(float).mul(100)
    series = series.loc[series.index.notna()].sort_index()
    if not np.isfinite(series).all() or series.index.has_duplicates:
        raise ValueError("Invalid sovereign observations")
    return series


def _us(store, as_of):
    history = pd.read_csv(BytesIO(store.get(H15)), skiprows=5, index_col="Time Period",
                          parse_dates=True, na_values=["ND"])
    periods = ["1990-2023", *range(2024, as_of.year + 1)]
    tables = []
    for period in periods:
        body = store.get(f"{TREASURY}{period}.csv")
        df = pd.read_csv(BytesIO(body), encoding="utf-8-sig", na_values=["N/A", "NA"])
        df.columns = df.columns.str.lower()
        df.index = pd.to_datetime(df.pop("date"), format="%m/%d/%Y")
        tables.append(df[["2 yr", "10 yr"]])
    treasury = pd.concat(tables)
    par = {}
    for tenor in (2, 10):
        prefix = _bp(history[f"RIFLGFCY{tenor:02d}_N.B"])
        official = _bp(treasury[f"{tenor} yr"])
        overlap = (prefix - official).abs().dropna()
        if overlap.empty or overlap.median() > 1e-8 or official.index[0].year != US_ARCHIVE.year:
            raise ValueError("Inconsistent constant-maturity histories")
        par[f"US{tenor}Y"] = pd.concat([prefix[prefix.index < US_ARCHIVE], official])
    par["US2Y10Y"] = (par["US10Y"] - par["US2Y"]).dropna()
    return par


def _japan(store):
    parts = []
    for page in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        df = pd.read_csv(BytesIO(store.get(MOF + page)), skiprows=1, encoding="cp932",
                         na_values=["-"], usecols=["Date", "10Y"])
        df.index = pd.to_datetime(df.pop("Date"), format="%Y/%m/%d", errors="coerce")
        parts.append(_bp(df["10Y"]))
    quotes = pd.concat(parts)
    # Historical Saturday sessions appear on the MOF file. Keep actual marks.
    return quotes[~quotes.index.duplicated(keep="last")].sort_index()


def _uk(store, end):
    # The original archived requests overlap. Prefer the final request in
    # the overlap so that there is one current IUDMNPY quote per date.
    parts = []
    for first, last in ((pd.Timestamp("1980-01-01"), pd.Timestamp("1994-12-31")),
                        (pd.Timestamp("1995-01-01"), pd.Timestamp("2009-12-31")),
                        (UK_BOUNDARY, end)):
        params = {"csv.x": "yes", "Datefrom": first.strftime("%d/%b/%Y"),
                  "Dateto": last.strftime("%d/%b/%Y"), "SeriesCodes": "IUDMNPY",
                  "CSVF": "TN", "UsingCodes": "Y"}
        df = pd.read_csv(BytesIO(store.get(BOE + urlencode(params))), na_values=[".."])
        df.index = pd.to_datetime(df.pop("DATE"), format="%d %b %Y")
        parts.append(_bp(df.IUDMNPY))
    quotes = pd.concat(parts)
    return quotes[~quotes.index.duplicated(keep="last")].sort_index()


def _clock(dates, zone, minutes):
    return (dates + pd.to_timedelta(minutes, unit="m")).tz_localize(zone).tz_convert("UTC")


def _next_bank_day(dates, country):
    years = range(dates[0].year, dates[-1].year + 2)
    if country == "JP":
        days = set(holidays.JP(years=years))
        for year in years:
            for month, day in [(1, 2), (1, 3), (12, 31)]:
                days.add(datetime(year, month, day).date())
    else:
        days = set(holidays.UK(subdiv="England", years=years))
    cal = np.busdaycalendar(holidays=np.array(sorted(days), dtype="datetime64[D]"))
    day = dates.values.astype("datetime64[D]") + np.timedelta64(1, "D")
    return pd.DatetimeIndex(np.busday_offset(day, 0, roll="forward", busdaycal=cal))


def _publication(asset, dates):
    """Keep observation dates, disclosure dates and estimated clocks separate."""
    ccy = asset[:2]
    zone = ZONE[ccy]
    kind = np.full(len(dates), "schedule_estimate", dtype=object)
    if ccy == "US":
        kind[dates < US_ARCHIVE] = "H15_conservative_14d"
        pub = dates.where(dates >= US_ARCHIVE, dates + pd.Timedelta(days=14))
        return _clock(dates, NY, 15 * 60 + 30), _clock(pub, NY, 18 * 60), kind
    nxt = _next_bank_day(dates, ccy)
    if ccy == "JP":
        # MOF date of disclosure is known for the backfill. Bound it by local
        # end of day. The two vintages enter in reverse reference-date order.
        minutes = np.where(nxt < JP_NEW_TIME, 11 * 60 + 30, 10 * 60)
        available = _clock(nxt, zone, minutes)
        for condition, disclosed in [
            (dates < JP_ORIGINAL_START, JP_EARLIER_ARCHIVE),
            ((dates >= JP_ORIGINAL_START) & (dates < JP_LAUNCH), JP_LAUNCH),
        ]:
            kind[condition] = "MOF_backfill_date_only"
            bound = (disclosed + pd.Timedelta(hours=23, minutes=59, seconds=59)).tz_localize(zone)
            available = available.where(~condition, bound.tz_convert("UTC"))
        return _clock(dates, zone, 15 * 60), available, kind
    paused = (nxt > "2026-12-18") & (nxt < "2027-01-04")
    nxt = nxt.where(~paused, pd.Timestamp("2027-01-04"))
    available = _clock(nxt, zone, 13 * 60)
    kind[dates < UK_BOUNDARY] = "BoE_reestimated_release_unknown"
    available = available.where(dates >= UK_BOUNDARY, pd.NaT)
    return _clock(dates, zone, 16 * 60 + 30), available, kind


def _expected(ccy, cutoff):
    local = cutoff.tz_convert(ZONE[ccy])
    date = local.tz_localize(None).normalize()
    if local.hour < {"US": 18, "JP": 15, "UK": 17}[ccy]:
        date -= pd.Timedelta(days=1)
    return date - pd.Timedelta(days=max(date.weekday() - 4, 0))


def _write(asset, close, target, cutoff):
    expected = _expected(asset[:2], cutoff)
    df = close.loc[:expected].rename("close").to_frame().rename_axis("date")
    if df.empty or df.index.has_duplicates or not df.index.is_monotonic_increasing:
        raise ValueError("Invalid sovereign calendar")
    df["cut_utc"], df["available_utc"], df["availability"] = _publication(asset, df.index)
    # Unknown historical re-estimate timestamps are descriptive only.
    known = df.available_utc.notna()
    df = df[(df.cut_utc <= cutoff) & ((df.available_utc <= cutoff) | ~known)].copy()
    if df.empty or (df.available_utc < df.cut_utc).any():
        raise ValueError("Invalid sovereign information stamp")
    lag = (expected - df.index[-1]).days
    info = {
        "US": "H.15 before Treasury archive. Same-date par yields. No interpolation.",
        "JP": "MOF historical 10Y including reported Saturdays. Backfill publication dates retained.",
        "UK": "BoE IUDMNPY. Earlier re-estimates included. Their original publication date is unknown.",
    }[asset[:2]]
    if lag:
        info += f" Stale by {lag} calendar days versus last expected weekday."
    for col in ("cut_utc", "available_utc"):
        df[col] = df[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    df = df.reindex(columns=["open", "high", "low", "close", "cut_utc", "available_utc", "availability"])
    df.to_csv(target / "bars" / f"{asset}.csv", float_format="%.17g")
    return dict(asset=asset, asset_class="Rates", source=NAMES[asset], status="stale" if lag else "fresh",
                detail=info, first=df.index[0].date(), last=df.index[-1].date(), n=len(df), unit="bp",
                expected=expected.date(), bar_type="close-only", last_available_utc=df.available_utc.iloc[-1])


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    target = Path(target)
    (target / "bars").mkdir(parents=True, exist_ok=True)
    store = Archive(raw, cutoff, fetch)
    quotes = _us(store, cutoff)
    quotes["JP10Y"] = _japan(store)
    quotes["UK10Y"] = _uk(store, _expected("UK", cutoff))
    out = pd.DataFrame([_write(a, quotes[a], target, cutoff) for a in NAMES])
    out.to_csv(target / "coverage_rates.csv", index=False)
    ledger = pd.DataFrame(store.seen.values()).sort_values("path")
    ledger.to_csv(target / "sources_rates.csv", index=False)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    print(build(**vars(p.parse_args()))[["asset", "status", "first", "last", "n"]].to_string(index=False))
