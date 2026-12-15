"""US corporate OAS and separately identified Moody's yield gaps, in bp.

Only the --fetch entry point may contact the official publishers. A snapshot
records both successful source bytes and any unsuccessful direct CSV request.
Private archives must never be added to the public source tree.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
TABLE = "https://fred.stlouisfed.org/data/"
H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
NY = "America/New_York"
OAS = {"USIG": "BAMLC0A0CM", "USHY": "BAMLH0A0HYM2"}
YIELDS = ("DBAA", "DAAA", "BAA", "AAA")
SERIES = (*OAS.values(), *YIELDS)
FED_CODES = {
    "DAAA": "RIMLPAAAR_N.B", "DBAA": "RIMLPBAAR_N.B",
    "AAA": "RIMLPAAAR_N.M", "BAA": "RIMLPBAAR_N.M",
    "DGS10": "RIFLGFCY10_N.B", "DGS20": "RIFLGFCY20_N.B",
    "GS10": "RIFLGFCY10_N.M", "GS20": "RIFLGFCY20_N.M",
}
GAPS = {
    "BAA10Y": ("DBAA", "DGS10"), "BAA20Y": ("DBAA", "DGS20"),
    "BAA_AAA": ("DBAA", "DAAA"), "BAA10Y_M": ("BAA", "GS10"),
    "BAA20Y_M": ("BAA", "GS20"), "BAA_AAA_M": ("BAA", "AAA"),
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _collect(raw, root):
    stage = Path(os.environ.get("C04_STAGED_HISTORY", raw.parent.parent / "staged" / "history"))
    rows = []
    files = root / "files"
    files.mkdir(parents=True, exist_ok=True)

    def record(name, kind, url, body, fetched, status=200, part=0):
        path = files / f"{name}_{kind}_{part}"
        path.write_bytes(body)
        rows.append(dict(path=path.relative_to(raw).as_posix(), url=url, sha256=sha256(body).hexdigest(),
                         fetched_utc=fetched, series=name, kind=kind, status=status, part=part))

    def direct(name, url):
        existing = raw / "probe" / name
        if existing.is_file():
            import json
            info = json.loads(existing.with_suffix(".json").read_text())
            cached = pd.Timestamp(info["fetched_utc"]).tz_convert(NY).strftime("%Y%m%d")
            actual = pd.to_datetime(root.name, format="%Y%m%dT%H%M%SZ", utc=True).tz_convert(NY)
            if cached == actual.strftime("%Y%m%d"):
                body = existing.read_bytes()
                if info["url"] != url or sha256(body).hexdigest() != info["sha256"]:
                    raise ValueError("Credit probe integrity failure")
                record(name, "direct", url, body, info["fetched_utc"], info["status"])
                return info["status"]
        try:
            response = requests.get(url, timeout=60, allow_redirects=False)
            body, status = response.content, response.status_code
        except requests.RequestException:
            body, status = b"", 0
        record(name, "direct", url, body, _now(), status)
        return status

    direct("h15", H15)
    for code in SERIES:
        # Only an original publisher CSV, with a matching header, is eligible.
        supplied = sorted(f for f in stage.rglob("*.csv") if f.stem.upper() == code)
        if len(supplied) > 1:
            raise ValueError("Ambiguous staged CSV for "+code)
        if supplied:
            record(code, "staged", CSV+code, supplied[0].read_bytes(), "")
            continue
        status = direct(code, CSV+code)
        if status == 200 or status in (401, 403, 429, 451):
            continue
        # Previously indexed public FRED table text, if independently archived.
        # Preserve the provider's own history limits. No alternate HTTP route.
        for page in sorted((raw / "index").glob(code+"_*.txt")):
            part = int(page.stem.split("_")[-1])
            when = datetime.fromtimestamp(page.stat().st_mtime, tz=timezone.utc).isoformat()
            record(code, "index", TABLE+code, page.read_bytes(), when, part=part)
    pd.DataFrame(rows).sort_values(["series","part","kind"]).to_csv(root/"sources.csv", index=False)


def _archive(raw, cutoff, fetch):
    root = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    if fetch and not (root/"sources.csv").exists():
        _collect(raw, root)
    ledger = pd.read_csv(root/"sources.csv", keep_default_na=False)
    if ledger.path.duplicated().any() or set(ledger.series) != set(SERIES) | {"h15"}:
        raise ValueError("Invalid credit ledger")
    for r in ledger.itertuples():
        path = raw / r.path
        expected = H15 if r.series == "h15" else (TABLE if r.kind == "index" else CSV)+r.series
        if path.parent != root/"files" or expected != r.url or sha256(path.read_bytes()).hexdigest() != r.sha256:
            raise ValueError("Credit data receipt mismatch")
    return ledger


def _clean(series, monthly=False):
    series = pd.to_numeric(series.replace(".", np.nan), errors="raise").dropna().sort_index()
    if monthly:
        series.index = series.index.to_period("M").to_timestamp("M")
    if not series.index.is_unique or not np.isfinite(series).all() or series.empty:
        raise ValueError("Invalid dates or levels")
    return (series.astype(float) * 100).round(8)


def _indexed(pages, code):
    first = pages[0]
    if not all(TABLE + code in page for page in pages):
        raise ValueError("Unexpected indexed table URL")
    if f"| Series ID | {code} |" not in first or "| Units | Percent |" not in first:
        raise ValueError("Unexpected FRED series or units")
    bounds = re.search(r"\| Date Range \| (\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)",first)
    first_date, last_date = map(pd.Timestamp, bounds.groups())
    # Pages overlap by at least one complete row. Verify every duplicated date.
    observations = {}
    for i, page in enumerate(pages):
        rows = re.findall(r"(?m)^\| (\d{4}-\d\d-\d\d) \| ([-0-9.]+) \|", page)
        if not rows or (i and not any(day in observations for day, _ in rows)):
            raise ValueError("Incomplete indexed table "+code)
        for day, value in rows:
            if observations.setdefault(day, value) != value:
                raise ValueError("Inconsistent continuation "+code)
    result = pd.Series(list(observations.values()), index=pd.DatetimeIndex(observations))
    grid = pd.date_range(first_date, last_date, freq="MS" if code in ("AAA","BAA") else "B")
    if (result.index.min() != first_date or result.index.max() != last_date
            or len(grid.difference(result.index))):
        raise ValueError("FRED index has incomplete row coverage "+code)
    released = re.search(r"\| Last Updated \| ([^|]+) \|", first)[1]
    local = datetime.strptime(released.rsplit(" ",1)[0],"%Y-%m-%d %I:%M %p")
    issued = pd.Timestamp(local).tz_localize("America/Chicago").tz_convert("UTC")
    return _clean(result, code in ("AAA","BAA")), issued


def _fred(raw, ledger, code):
    files = ledger[(ledger.series == code) & (ledger.status == 200)].sort_values("part")
    if files.empty:
        return None, None, "unavailable"
    if (files.kind == "index").all():
        values, issued = _indexed([(raw/f).read_text() for f in files.path], code)
        return values, issued, "indexed FRED"
    if len(files) != 1:
        raise ValueError("Ambiguous FRED sources")
    f = pd.read_csv(raw/files.path.iloc[0], na_values=[".", "NA"])
    if code not in f or f.columns[0].lower() not in ("observation_date","date"):
        raise ValueError("FRED CSV lacks requested ID or dates")
    values = f[code].copy()
    values.index = pd.to_datetime(f.iloc[:,0], format="%Y-%m-%d")
    return _clean(values, code in ("AAA","BAA")), None, files.kind.iloc[0]+" FRED CSV"


def _h15(raw, ledger):
    row = ledger.loc[ledger.series == "h15"].iloc[0]
    if row.status != 200:
        return {}
    series = {}
    names = {v:k for k,v in FED_CODES.items()}
    with ZipFile(raw / row.path) as z, z.open("H15_data.xml") as stream:
        for _, node in ET.iterparse(stream):
            if not node.tag.endswith("}Series"):
                continue
            key = node.get("SERIES_NAME")
            if key in names:
                pairs = [(o.get("TIME_PERIOD"), float(o.get("OBS_VALUE"))) for o in node.findall("{*}Obs")
                         if o.get("OBS_STATUS") == "A"]
                data = pd.Series([v for _,v in pairs],index=pd.DatetimeIndex([d for d,_ in pairs]))
                series[names[key]] = _clean(data, key.endswith(".M"))
            node.clear()
    if set(series) != set(FED_CODES):
        raise ValueError("H.15 historical definitions have changed")
    return series


def _ny_close(dates):
    return (dates + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")


def _expected(cutoff, monthly):
    local = cutoff.tz_convert(NY)
    day = local.tz_localize(None).normalize()
    if local.hour < 18:
        day -= pd.Timedelta(days=1)
    if monthly:
        return day if day.is_month_end else day - pd.offsets.MonthEnd(1)
    return day - pd.Timedelta(days=max(day.weekday()-4, 0))


def _write(asset, components, target, cutoff, data, updates, providers):
    monthly = asset.endswith("_M")
    expected = _expected(cutoff, monthly)
    path = target / ("monthly" if monthly else "bars") / (asset+".csv")
    source = " minus ".join(f"{k} ({providers.get(k, 'unavailable')})" for k in components)
    out = dict(asset=asset, asset_class="Credit", source=source, status="unavailable", detail="",
               first="", last="", n=0, unit="bp", expected=expected.date(),
               bar_type="monthly average" if monthly else "close-only", last_available_utc="")

    def unavailable(reason):
        # A new failed retrieval must never leave a prior run's data in use.
        if path.exists():
            path.unlink()
        out["detail"] = reason
        return out

    absent = [k for k in components if k not in data]
    if absent:
        return unavailable("Missing source for "+", ".join(absent)+". No substitution.")
    left = data[components[0]]
    if len(components) == 1:
        weekend = left.index.weekday >= 5
        if not left.index[weekend].is_month_end.all():
            raise ValueError("Unexpected weekend observation")
        close = left[~weekend]
        detail = f"ICE BofA corporate OAS. Excluded {weekend.sum()} weekend accrual adjustments."
    else:
        close = (left-data[components[1]]).dropna().round(8)
        detail = "Moody’s yield gap on common "+("months." if monthly else "dates.")
        if components[1] in ("DGS20","GS20"):
            detail += " Preserves the long gap in 20Y Treasuries."
        detail += " No option adjustment or interpolation."
    frame = close.loc[:expected].rename("close").to_frame().rename_axis("date")
    if frame.empty:
        return unavailable("No common observations within cutoff.")
    # These are retrospectively observed dates. The public tables provide one
    # last-update timestamp per series, not a vintage archive. Use it only on
    # the last observation. Record estimated release times explicitly elsewhere.
    frame["cut_utc"] = _ny_close(frame.index)
    releases = []
    known = []
    for k in components:
        if k in YIELDS or k in OAS.values():
            avail = pd.Series(_ny_close(frame.index + pd.offsets.BDay()), index=frame.index)
        else:
            # Board daily par yields are normally reported on observation day.
            # Monthly observations are not treated as ready before next weekday.
            avail = pd.Series(_ny_close(frame.index + pd.offsets.BDay() if monthly else frame.index),
                              index=frame.index)
        if updates.get(k) is not None and data[k].index[-1] == frame.index[-1]:
            avail.iloc[-1] = max(updates[k], frame.cut_utc.iloc[-1])
            known.append(k)
        releases.append(avail)
    frame["available_utc"] = pd.concat(releases, axis=1).max(axis=1)
    frame["availability"] = "estimated_descriptive"
    if known:
        frame.loc[frame.index[-1],"availability"] = ("FRED_last_update" if len(known)==len(components)
                                                     else "FRED_update_plus_estimated")
    frame = frame[(frame.available_utc<=cutoff) & (frame.cut_utc<=cutoff)].copy()
    if frame.empty:
        return unavailable("No observations released by cutoff.")
    if (frame.available_utc < frame.cut_utc).any():
        raise ValueError("Credit series timestamp inversion")
    lag = (expected-frame.index[-1]).days
    if lag:
        detail += f" Stale by {lag} calendar days against expected date, including publication lag."
    for col in ("cut_utc","available_utc"):
        frame[col] = frame[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    frame = frame.reindex(columns=["open","high","low","close","cut_utc","available_utc","availability"])
    frame.to_csv(path, float_format="%.12g")
    out.update(status="stale" if lag else "fresh", detail=detail, first=frame.index[0].date(),
               last=frame.index[-1].date(), n=len(frame), last_available_utc=frame.available_utc.iloc[-1])
    return out


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Fetch once per UTC cutoff, or replay a hash-verified local snapshot."""
    raw, target = Path(raw), Path(target)
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    for sub in ("bars","monthly"):
        (target/sub).mkdir(parents=True, exist_ok=True)
    ledger = _archive(raw, cutoff, fetch)
    h15 = _h15(raw, ledger)
    data = dict(h15)
    providers = {k:"Federal Reserve H.15" for k in h15}
    updates, overlaps = {}, []
    for code in SERIES:
        values, stamp, kind = _fred(raw, ledger, code)
        if values is None:
            continue
        if code in h15:
            common = values.index.intersection(h15[code].index)
            deviations = (values.loc[common]-h15[code].loc[common]).abs()
            overlaps.append(dict(series=code, common_n=len(common), changed_n=int(deviations.gt(1e-8).sum()),
                                 h15_first=h15[code].index[0].date(), h15_last=h15[code].index[-1].date()))
        # Keep one source for each entire series. Historical Moody's data
        # from H.15 are an explicitly stale fallback if FRED is unavailable.
        data[code], updates[code], providers[code] = values, stamp, kind
    assets = {**{k:(v,) for k,v in OAS.items()}, **GAPS}
    out = pd.DataFrame([_write(asset, keys, target, cutoff, data, updates, providers)
                        for asset,keys in assets.items()])
    out.to_csv(target/"coverage_credit.csv", index=False)
    pd.DataFrame(overlaps, columns=["series","common_n","changed_n","h15_first","h15_last"]).to_csv(
        target/"credit_overlap.csv", index=False)
    ledger.to_csv(target/"sources_credit.csv", index=False)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff", type=pd.Timestamp)
    parser.add_argument("--fetch", action="store_true")
    print(build(**vars(parser.parse_args()))[["asset","status","first","last","n"]].to_string(index=False))
