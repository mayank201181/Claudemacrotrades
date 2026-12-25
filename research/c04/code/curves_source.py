"""Broader daily curves. All tenors in bp, spreads use matched dates only."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import os
import re
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from zipfile import ZipFile

import numpy as np
import openpyxl
import pandas as pd
import requests
import xlrd

if __package__:
    from . import rates_source as base
else:
    import rates_source as base

BOE_BOOKS = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/"
UK_HISTORY = BOE_BOOKS + "glcnominalddata.zip"
UK_CURRENT = BOE_BOOKS + "latest-yield-curve-data.zip"
AU_HISTORY = "https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls"
AU_CURRENT = "https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"
DE_KEYS = {2:"A610.000000WT0202", 5:"A620.000000WT0505", 10:"A630.000000WT1010", 30:"A640.000000WT3030"}
DE = {n:f"https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.{key}.A?format=csv"
      for n,key in DE_KEYS.items()}
TENORS = (2,5,10,30)
SLOPES = ((2,10),(5,30),(10,30))


class Archive:
    """Reuse captured agency bytes, otherwise fetch the direct official product."""

    def __init__(self, raw, cutoff, fetch):
        self.raw = Path(raw)
        self.root = self.raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
        self.fetch = fetch
        self.seen = {}

    def get(self, url):
        path = self.root / "files" / sha256(url.encode()).hexdigest()
        meta = path.with_suffix(".json")
        if self.fetch and not meta.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            first = self.raw.parent / "rates" / path.relative_to(self.raw)
            if first.exists():
                body = first.read_bytes()
                info = json.loads(first.with_suffix(".json").read_text())
            elif (url == UK_CURRENT and (self.raw.parent / "rates" / "probe" / "boe_workbook").is_file()
                  and json.loads((self.raw.parent / "rates" / "probe" / "boe_workbook.json").read_text())["tested_utc"][:10].replace("-", "") == self.root.name[:8]):
                first = self.raw.parent / "rates" / "probe" / "boe_workbook"
                body = first.read_bytes()
                info = json.loads(first.with_suffix(".json").read_text())
                info = dict(path=str(path.relative_to(self.raw)), url=info["url"],
                            fetched_utc=info["tested_utc"], sha256=info["sha256"])
            else:
                allowed = base.PUBLIC | {"www.rba.gov.au"}
                if urlsplit(url).hostname not in allowed:
                    raise RuntimeError("Source outside acquisition set")
                r = requests.get(url, timeout=65, allow_redirects=False)
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code} for {url}")
                body = r.content
                info = dict(path=str(path.relative_to(self.raw)), url=url,
                            fetched_utc=datetime.now(timezone.utc).isoformat(),
                            sha256=sha256(body).hexdigest())
            if info["url"] != url or sha256(body).hexdigest() != info["sha256"]:
                raise ValueError("Unexpected curves response")
            path.write_bytes(body)
            meta.write_text(json.dumps(info, sort_keys=True) + "\n")
        info = json.loads(meta.read_text())
        body = path.read_bytes()
        if (info["path"] != str(path.relative_to(self.raw)) or info["url"] != url
                or sha256(body).hexdigest() != info["sha256"]):
            raise ValueError("Curves receipt mismatch")
        self.seen[url] = info
        return body

    def staged(self, url, filenames):
        """Consume an unmodified official file if staged. Never request a blocked host."""
        path = self.root / "files" / sha256(url.encode()).hexdigest()
        meta = path.with_suffix(".json")
        if not meta.exists() and self.fetch:
            stage = Path(os.environ.get("C04_STAGED_HISTORY", self.raw.parent.parent / "staged" / "history"))
            names = {name.casefold() for name in filenames}
            matches = sorted(f for f in stage.rglob("*") if f.is_file() and f.name.casefold() in names)
            if matches:
                if len(matches) > 1:
                    raise ValueError(f"Multiple staged sources matching {url}")
                source = matches[0]
                body = source.read_bytes()
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(body)
                info = dict(path=str(path.relative_to(self.raw)), url=url, fetched_utc="",
                            staged_name=source.name, sha256=sha256(body).hexdigest())
                meta.write_text(json.dumps(info, sort_keys=True) + "\n")
        return self.get(url) if meta.exists() else None


def _empty():
    return pd.Series(index=pd.DatetimeIndex([]), dtype=float)


def _us(store, cutoff):
    rows = base._us(store, cutoff)
    history = pd.read_csv(BytesIO(store.get(base.H15)), skiprows=5, index_col="Time Period",
                          parse_dates=True, na_values=["ND"])
    years = ["1990-2023", *range(2024, cutoff.year + 1)]
    parts = []
    for year in years:
        df = pd.read_csv(BytesIO(store.get(f"{base.TREASURY}{year}.csv")), encoding="utf-8-sig",
                         na_values=["NA", "N/A"])
        df.columns = df.columns.str.lower()
        df.index = pd.to_datetime(df.pop("date"), format="%m/%d/%Y")
        parts.append(df[["5 yr", "30 yr"]])
    treasury = pd.concat(parts)
    curve = {n: rows[f"US{n}Y"] for n in (2, 10)}
    for n in (5, 30):
        old = base._bp(history[f"RIFLGFCY{n:02d}_N.B"])
        new = base._bp(treasury[f"{n} yr"])
        overlap = (old - new).abs().dropna()
        if overlap.empty or overlap.median() > 1e-8:
            raise ValueError("US tenors disagree across issuers")
        curve[n] = pd.concat([old[old.index < base.US_ARCHIVE], new])
    return curve


def _jp(store):
    parts = []
    for name in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        frm = pd.read_csv(BytesIO(store.get(base.MOF + name)), encoding="cp932", skiprows=1,
                          na_values=["-"], usecols=["Date", *[f"{n}Y" for n in TENORS]])
        frm.index = pd.to_datetime(frm.pop("Date"), format="%Y/%m/%d", errors="coerce")
        parts.append(frm)
    curve = {}
    for n in TENORS:
        x = pd.concat([base._bp(part[f"{n}Y"]) for part in parts])
        curve[n] = x.loc[~x.index.duplicated(keep="last")].sort_index()
    return curve


def _australia(store):
    archive = xlrd.open_workbook(file_contents=store.get(AU_HISTORY))
    sheet = archive.sheet_by_name("Data")
    headers = next(i for i in range(20) if sheet.cell_value(i, 0) == "Mnemonic")
    text = store.get(AU_CURRENT).decode("utf-8-sig")
    skip = next(i for i, line in enumerate(text.splitlines()) if line.startswith("Series ID,"))
    fresh = pd.read_csv(StringIO(text), skiprows=skip)
    fresh.index = pd.to_datetime(fresh.pop("Series ID"), format="%d-%b-%Y", errors="raise")
    curve = {30: _empty()}
    for n in (2, 5, 10):
        key = f"FCMYGBAG{n}D"
        col = sheet.row_values(headers).index(key)
        values = {}
        for i in range(headers + 1, sheet.nrows):
            day, value = sheet.cell(i, 0), sheet.cell(i, col)
            if (day.ctype in (xlrd.XL_CELL_DATE, xlrd.XL_CELL_NUMBER)
                    and value.ctype == xlrd.XL_CELL_NUMBER):
                values[xlrd.xldate_as_datetime(day.value, archive.datemode)] = value.value
        prior = base._bp(pd.Series(values))
        recent = base._bp(fresh[key])
        curve[n] = pd.concat([prior[prior.index < recent.index.min()], recent])
    return curve


def _nominal_book(body):
    """Read only BoE nominal spot nodes. Rates are continuously compounded."""
    series = {n: {} for n in TENORS}
    with ZipFile(BytesIO(body)) as z:
        files = sorted(n for n in z.namelist() if n.lower().endswith(".xlsx")
                       and "nominal" in n.lower() and not Path(n).name.startswith("~"))
        if not files:
            raise ValueError("Missing BoE nominal workbooks")
        for name in files:
            book = openpyxl.load_workbook(BytesIO(z.read(name)), read_only=True, data_only=True)
            try:
                tab = next(sheet for sheet in book if sheet.title.strip().lower() == "4. spot curve")
                it = iter(tab.values)
                labels = next(row for row in it if str(row[0]).strip().lower() == "years:")
                cols = {n: labels.index(n) for n in TENORS if n in labels}
                if not cols:
                    raise ValueError("Unrecognized BoE nominal spot tenors")
                for row in it:
                    if not isinstance(row[0], datetime):
                        continue
                    for n, i in cols.items():
                        if isinstance(row[i], (float, int)) and np.isfinite(row[i]):
                            series[n][row[0]] = row[i]
            finally:
                book.close()
    return {n: base._bp(pd.Series(values)) if values else _empty() for n, values in series.items()}


def _uk_named(store, cutoff):
    """Other published IADB series, separate from the monthly spot workbooks."""
    # The IADB catalogue lists these 5Y and 10Y nodes. No IADB 2Y or
    # 30Y nominal par series was established.
    keys = ["IUDSNPY", "IUDSNZC", "IUDMNZC"]
    url = base.BOE + urlencode({"csv.x":"yes", "Datefrom":"01/Jan/1990",
                                "Dateto":base._expected("UK", cutoff).strftime("%d/%b/%Y"),
                                "SeriesCodes":",".join(keys), "CSVF":"TN", "UsingCodes":"Y"})
    content = store.staged(url, ["boe_uk_named.csv"])
    if content is None:
        return {}
    data = pd.read_csv(BytesIO(content), na_values=[".."])
    data.index = pd.to_datetime(data.pop("DATE"), format="%d %b %Y")
    return {key:base._bp(data[key]) for key in keys}


def _uk(store):
    history = store.staged(UK_HISTORY, ["glcnominalddata.zip"])
    flag=store.root / "uk_workbook_unavailable.json"
    refused=store.raw.parent / 'rates' / store.root.name / 'uk10y_refusal.json'
    if not flag.exists() and store.fetch:
        staged = store.staged(UK_CURRENT, ["latest-yield-curve-data.zip"])
        reason=None
        if staged is None and refused.is_file():
            reason="Prior BoE refusal. No further public requests to the host."
        elif staged is None:
            try:
                store.get(UK_CURRENT)
            except (requests.RequestException, RuntimeError) as exc:
                # Optional short workbook. Never let an unavailable nine-row
                # series prevent the other four countries from refreshing.
                reason=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        if reason:
            store.root.mkdir(exist_ok=True,parents=True)
            flag.write_text(json.dumps(dict(url=UK_CURRENT,reason=reason),sort_keys=True)+'\n')
    if flag.is_file():
        rec=json.loads(flag.read_text())
        if rec['url']!=UK_CURRENT:
            raise ValueError('Unexpected BoE workbook status')
        store.uk_limit=rec['reason']
        latest={n:_empty() for n in TENORS}
    else:
        latest = _nominal_book(store.get(UK_CURRENT))
    if history is None:
        return latest, False
    prior = _nominal_book(history)
    for n in TENORS:
        quotes = pd.concat([prior[n], latest[n]])
        latest[n] = quotes[~quotes.index.duplicated(keep="last")].sort_index()
    return latest, True


def _germany(store):
    curve = {}
    for n, key in DE_KEYS.items():
        code = f"BBSSY.D.REN.EUR.{key}.A"
        body = store.staged(DE[n], [code + ".csv", f"DE{n}Y.csv", f"BBSSY_DE{n}Y.csv"])
        if body is None:
            curve[n] = _empty()
            continue
        txt = body.decode("utf-8-sig")
        first = txt.splitlines()[0]
        if code not in first:
            raise ValueError("Staged Bund identifier mismatch")
        delimiter = ";" if ";" in first else ","
        data = {}
        for row in csv.reader(StringIO(txt), delimiter=delimiter):
            if len(row) < 2 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row[0]):
                continue
            if row[1].strip() in ("", ".", "-", "NA"):
                continue
            stamp = pd.Timestamp(row[0])
            if stamp in data:
                raise ValueError("Duplicate Bund date")
            data[stamp] = float(row[1].replace(",", "."))
        if not data:
            raise ValueError("Empty staged Bund source")
        curve[n] = base._bp(pd.Series(data))
    return curve


def _au_publication(dates):
    days = base.holidays.AU(subdiv="NSW", years=range(dates[0].year, dates[-1].year + 2))
    cal = np.busdaycalendar(holidays=np.array(sorted(days), dtype="datetime64[D]"))
    start = dates.values.astype("datetime64[D]") + np.timedelta64(1, "D")
    earliest = pd.DatetimeIndex(np.busday_offset(start, 1, roll="forward", busdaycal=cal))
    friday = earliest + pd.to_timedelta((4 - earliest.weekday) % 7, unit="D")
    release = np.busday_offset(friday.values.astype("datetime64[D]"), 0,
                               roll="forward", busdaycal=cal)
    return (base._clock(dates, "Australia/Sydney", 17 * 60),
            base._clock(pd.DatetimeIndex(release), "Australia/Sydney", 15 * 60),
            "weekly_schedule_estimate")


SOURCES = {
    "US": "Federal Reserve H.15 and US Treasury par constant maturities",
    "DE": "Deutsche Bundesbank BBSSY federal benchmark midday reference",
    "JP": "MOF JGB constant maturities",
    "UK": "BoE GLC nominal spot curve, continuously compounded",
    "AU": "RBA F2 Australian government nominal yields",
}
COLUMNS = ["open", "high", "low", "close", "cut_utc", "available_utc", "availability"]


def _write(asset, quotes, target, cutoff, detail):
    if asset in base.NAMES:
        return base._write(asset, quotes, target, cutoff)
    ccy = asset[:2]
    if ccy in base.ZONE:
        expected = base._expected(ccy, cutoff)
    else:
        zone = "Europe/Berlin" if ccy == "DE" else "Australia/Sydney"
        local = cutoff.tz_convert(zone)
        expected = local.tz_localize(None).normalize()
        if local.hour < (12 if ccy == "DE" else 17):
            expected -= pd.Timedelta(days=1)
        expected -= pd.Timedelta(days=max(expected.weekday() - 4, 0))
    bars = quotes.loc[:expected].rename("close").to_frame().rename_axis("date")
    if not bars.empty:
        if ccy in base.ZONE:
            clocks = base._publication(asset, bars.index)
        elif ccy == "AU":
            clocks = _au_publication(bars.index)
        else:
            clocks = (base._clock(bars.index, "Europe/Berlin", 12 * 60),
                      base._clock(bars.index, "Europe/Berlin", 23 * 60 + 59), "reference_date_only")
        bars["cut_utc"], bars["available_utc"], bars["availability"] = clocks
        bars = bars[(bars.cut_utc <= cutoff) & (bars.available_utc.isna() | (bars.available_utc <= cutoff))].copy()
        if bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
            raise ValueError(f"Bad observation dates {asset}")
        for col in ("cut_utc", "available_utc"):
            bars[col] = bars[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    bars.reindex(columns=COLUMNS).to_csv(target / "bars" / f"{asset}.csv", float_format="%.17g")
    if bars.empty:
        status = "source_blocked" if ccy in ("DE", "UK") else "unavailable"
    else:
        lag = (expected - bars.index[-1]).days
        status = "stale" if lag else "fresh"
        if lag:
            detail += f" Stale by {lag} calendar days versus last expected weekday."
    return dict(asset=asset, asset_class="Rates", source=SOURCES[ccy], status=status, detail=detail,
                first=bars.index[0].date() if len(bars) else "",
                last=bars.index[-1].date() if len(bars) else "", n=len(bars), unit="bp",
                expected=expected.date(), bar_type="close-only" if len(bars) else "unavailable",
                last_available_utc=bars.available_utc.iloc[-1] if len(bars) else "")


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Collect five national curves, leaving unavailable instruments explicit."""
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    target = Path(target)
    (target / "bars").mkdir(parents=True, exist_ok=True)
    store = Archive(raw, cutoff, fetch)
    uk, long_uk = _uk(store)
    named = _uk_named(store, cutoff)
    if named and not long_uk:
        # Use direct named zero-coupon series for those entire tenors.
        uk[5], uk[10] = named["IUDSNZC"], named["IUDMNZC"]
    groups = {"US": _us(store, cutoff), "DE": _germany(store), "JP": _jp(store),
              "UK": uk, "AU": _australia(store)}
    rows = []
    for ccy, curve in groups.items():
        names = {f"{n}Y": values for n, values in curve.items()}
        for short, long in SLOPES:
            names[f"{short}Y{long}Y"] = (curve[long] - curve[short]).dropna()
        for key, values in names.items():
            asset = ccy + key + ("_ZC" if ccy == "UK" else "")
            detail = {
                "US": "US Treasury par rate. Discontinued periods remain gaps.",
                "JP": "MOF historical government curve with dated backfill flags.",
                "DE": ("Bundesbank midday reference, no closing quote." if len(values)
                       else "Bundesbank API outside allowlist. No staged reference series."),
                "AU": ("RBA F2, weekly publication." if len(values) else
                       "No direct AU 30Y in F2. No interpolation from individual issues."),
                "UK": ("Official nominal spot nodes." if long_uk else
                       "Historical ZIP HTTP 403. Available current-month official workbook only."),
            }[ccy]
            if ccy == "UK" and named and not long_uk and key in ("5Y", "10Y"):
                detail = "BoE IADB daily nominal zero coupon."
            if ccy=="UK" and hasattr(store,'uk_limit'):
                detail=("BoE nominal spot. Latest workbook unavailable. "+store.uk_limit+
                        (" Staged observations only." if len(values) else " No eligible staged observations."))
            if key.count("Y") == 2:
                detail += " Long minus short on common observation dates."
            rows.append(_write(asset, values, target, cutoff, detail))
    if named and len(named["IUDSNPY"]):
        extra = _write("UK5Y_PAR", named["IUDSNPY"], target, cutoff,
                       "Additional par rate from the BoE database. Excluded from zero-coupon slopes.")
        extra["source"] = "BoE IADB daily nominal 5Y par yield IUDSNPY"
        rows.append(extra)
    out = pd.DataFrame(rows)
    out.to_csv(target / "coverage_curves.csv", index=False)
    pd.DataFrame(store.seen.values()).sort_values("path").to_csv(target / "sources_curves.csv", index=False)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff", type=pd.Timestamp)
    parser.add_argument("--fetch", action="store_true")
    out = build(**vars(parser.parse_args()))
    print(out[["asset", "status", "first", "last", "n"]].to_string(index=False))
