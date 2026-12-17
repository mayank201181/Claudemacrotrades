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
UK_STAGE = "staged:UK10Y.csv"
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


class SourceHTTPError(RuntimeError):
    def __init__(self, host, status):
        self.status = int(status)
        super().__init__(f"HTTP {status} from {host}")


class Archive:
    """Acquire and validate only the direct public sources used for these charts."""

    def __init__(self, raw, cutoff, fetch):
        self.root = Path(raw) / cutoff.strftime("%Y%m%dT%H%M%SZ")
        self.fetch = fetch
        self.seen = {}

    def path(self, url):
        return self.root / "files" / sha256(url.encode()).hexdigest()

    def captured(self, url):
        return self.path(url).with_suffix(".json").is_file()

    def retain(self, url, body, fetched_utc, status=None):
        """Save the original bytes, URL and retrieval time in the new snapshot."""
        filename = self.path(url)
        sidecar = filename.with_suffix(".json")
        if sidecar.exists():
            if self.read(url) != body:
                raise ValueError("Conflicting sovereign snapshot")
            return
        filename.parent.mkdir(exist_ok=True, parents=True)
        receipt = dict(url=url, path=str(filename.relative_to(self.root.parent)),
                       fetched_utc=fetched_utc, sha256=sha256(body).hexdigest())
        if status:
            receipt["status"] = status
        filename.write_bytes(body)
        sidecar.write_text(json.dumps(receipt, sort_keys=True) + "\n")

    def read(self, url):
        filename = self.path(url)
        receipt = json.loads(filename.with_suffix(".json").read_text())
        body = filename.read_bytes()
        if (receipt["sha256"] != sha256(body).hexdigest() or receipt["url"] != url or
                receipt["path"] != str(filename.relative_to(self.root.parent))):
            raise ValueError("Sovereign source digest mismatch")
        self.seen[url] = receipt
        return body

    def get(self, url):
        host = urlsplit(url).hostname
        if host not in PUBLIC or not url.startswith("https://"):
            raise ValueError("Unexpected sovereign data host")
        if self.fetch and not self.captured(url):
            reply = requests.get(url, timeout=45, allow_redirects=False,
                                 headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                                          "AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36"})
            if reply.status_code != 200:
                raise SourceHTTPError(host, reply.status_code)
            body = reply.content
            if not body or body.lstrip().lower().startswith((b"<html", b"<!doctype")):
                raise ValueError("Invalid sovereign response")
            self.retain(url, body, datetime.now(timezone.utc).isoformat())
        return self.read(url)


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


def _uk_urls(end):
    urls = []
    for first, last in ((pd.Timestamp("1980-01-01"), pd.Timestamp("1994-12-31")),
                        (pd.Timestamp("1995-01-01"), pd.Timestamp("2009-12-31")),
                        (UK_BOUNDARY, end)):
        params = {"csv.x": "yes", "Datefrom": first.strftime("%d/%b/%Y"),
                  "Dateto": last.strftime("%d/%b/%Y"), "SeriesCodes": "IUDMNPY",
                  "CSVF": "TN", "UsingCodes": "Y"}
        urls.append(BOE + urlencode(params))
    return urls


def _uk_csv(body):
    """BoE IADB single-series export in percent. Never ingest derived bars."""
    df = pd.read_csv(BytesIO(body), na_values=[".."], encoding="utf-8-sig")
    if list(df.columns) != ["DATE", "IUDMNPY"]:
        raise ValueError("UK10Y.csv needs a BoE DATE,IUDMNPY export in percent")
    df.index = pd.to_datetime(df.pop("DATE"), format="%d %b %Y")
    if df.index.has_duplicates or df.index.hasnans:
        raise ValueError("Invalid UK10Y observation dates")
    quotes = _bp(df.IUDMNPY)
    if quotes.empty or (quotes.index.weekday >= 5).any():
        raise ValueError("Invalid UK10Y observations")
    return quotes


def _uk_snapshot(store, cutoff, record):
    """Read the selected vintage, including an unmodified legacy three-file capture."""
    vintage = pd.Timestamp(record.get("vintage_utc", cutoff)).tz_convert("UTC")
    if vintage > cutoff or record.get("cutoff_utc", cutoff.isoformat()) != cutoff.isoformat():
        raise ValueError("Invalid UK10Y source vintage")
    end = _expected("UK", vintage)
    urls = [UK_STAGE] if record.get("staged") else _uk_urls(end)
    parts = [_uk_csv(store.read(url)) for url in urls]
    if record and [store.seen[url]["sha256"] for url in urls] != record["digests"]:
        raise ValueError("UK10Y receipt mismatch")
    # Legacy requests overlap. The final IADB response wins on shared dates.
    quotes = pd.concat(parts)
    quotes = quotes[~quotes.index.duplicated(keep="last")].sort_index().loc[:end]
    if quotes.empty:
        raise ValueError("No UK10Y observations at cutoff")
    reason = record.get("error", "")
    if reason:
        # A later cutoff must never release additional rows from an old file.
        _, available, _ = _publication("UK10Y", quotes.index)
        quotes = quotes[available.isna() | (available <= vintage)]
        for url in urls:
            store.seen[url]["status"] = f"STALE UK10Y. {reason}. Archive {vintage.isoformat()}"
        detail = f"STALE UK10Y. BoE {reason}. Last verified snapshot {vintage.isoformat()}. "
    elif record.get("staged"):
        detail = "Staged BoE UK10Y.csv. "
    else:
        detail = ""
    return quotes, detail


def _uk(store, cutoff, prior=None):
    """A refusal ends live acquisition. Reuse only verified original IUDMNPY bytes.

    New work may supply staged/history/UK10Y.csv as a complete BoE export.
    A replay needs only the new raw snapshot, never --prior or the staged CSV.
    """
    recipe = store.root / "uk10y.json"
    urls = _uk_urls(_expected("UK", cutoff))
    if recipe.exists():
        return _uk_snapshot(store, cutoff, json.loads(recipe.read_text()))
    if not store.fetch or all(store.captured(u) for u in urls):
        return _uk_snapshot(store, cutoff, {})

    def freeze(selected, vintage, error=""):
        record = dict(cutoff_utc=cutoff.isoformat(), vintage_utc=vintage.isoformat(),
                      staged=selected == [UK_STAGE], error=error,
                      digests=[sha256(store.path(url).read_bytes()).hexdigest() for url in selected])
        result = _uk_snapshot(store, cutoff, record)
        recipe.write_text(json.dumps(record, sort_keys=True) + "\n")
        return result

    def remember(error):
        if not refused.exists():
            store.root.mkdir(exist_ok=True, parents=True)
            refused.write_text(json.dumps(dict(error=error, cutoff_utc=cutoff.isoformat()),
                                          sort_keys=True) + "\n")

    refused = store.root / "uk10y_refusal.json"
    previous = None
    if prior is not None and (Path(prior) / "raw/rates").is_dir():
        raw = Path(prior) / "raw"
        stamp = pd.Timestamp((raw / "as_of.txt").read_text().strip()).tz_convert("UTC")
        if stamp >= cutoff:
            raise ValueError("UK10Y --prior must predate the new snapshot")
        previous = Archive(raw / "rates", stamp, False)
        old_refusal = previous.root / "uk10y_refusal.json"
        if old_refusal.exists():
            # Keep the host guard even if a new staged file supersedes old prices.
            remember(json.loads(old_refusal.read_text())["error"])

    staged = store.root.parents[2] / "staged/history/UK10Y.csv"
    if staged.is_file():
        body = staged.read_bytes()
        _uk_csv(body)
        store.retain(UK_STAGE, body, "", "Staged BoE IUDMNPY")
        return freeze([UK_STAGE], cutoff)

    old = None
    error = ""
    if previous is not None:
        old_recipe = previous.root / "uk10y.json"
        record = json.loads(old_recipe.read_text()) if old_recipe.exists() else {}
        if record or all(previous.captured(u) for u in _uk_urls(_expected("UK", stamp))):
            _uk_snapshot(previous, stamp, record)
            old = previous
            vintage = pd.Timestamp(record.get("vintage_utc", stamp))
            error = record.get("error", "")
        # A partial workspace may contain only the two closed requests. Reuse
        # these but never label an incomplete archive as a current history.
        for url in urls[:-1]:
            if previous.captured(url) and not record.get("staged"):
                store.retain(url, previous.read(url), previous.seen[url]["fetched_utc"],
                             "Reused closed IUDMNPY period")

    if refused.exists():
        error = json.loads(refused.read_text())["error"]
    if not error:
        try:
            for url in urls:
                store.get(url)
            return _uk_snapshot(store, cutoff, {})
        except SourceHTTPError as exc:
            error = f"HTTP {exc.status}"
        except requests.RequestException as exc:
            error = type(exc).__name__
    remember(error)
    if old is None:
        raise RuntimeError(f"BoE UK10Y {error}. Supply a full BoE DATE,IUDMNPY export as "
                           "staged/history/UK10Y.csv or --prior with verified rates archives.")
    for url in urls:
        store.seen.pop(url, None)
    for url in old.seen:
        store.retain(url, old.read(url), old.seen[url]["fetched_utc"])
    return freeze(list(old.seen), vintage, error)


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


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool, prior: Path | None = None):
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    target = Path(target)
    (target / "bars").mkdir(parents=True, exist_ok=True)
    store = Archive(raw, cutoff, fetch)
    quotes = _us(store, cutoff)
    quotes["JP10Y"] = _japan(store)
    quotes["UK10Y"], uk_detail = _uk(store, cutoff, prior)
    out = pd.DataFrame([_write(a, quotes[a], target, cutoff) for a in NAMES])
    if uk_detail:
        uk = out.asset == "UK10Y"
        out.loc[uk, "detail"] = uk_detail + out.loc[uk, "detail"]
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
    p.add_argument("--prior", type=Path, help="Private workspace with earlier UK10Y response receipts")
    print(build(**vars(p.parse_args()))[["asset", "status", "first", "last", "n"]].to_string(index=False))
