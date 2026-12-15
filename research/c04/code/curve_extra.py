"""Common-date relative-value curves and documentation of public source coverage."""
from __future__ import annotations

import argparse
import csv
import re
from hashlib import sha256
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import openpyxl
import pandas as pd
import requests

RBA = "https://www.rba.gov.au/"
ECB = "https://data-api.ecb.europa.eu/service/"
BIS = "https://stats.bis.org/api/v1/"
PROBES = {
    "rba_tables": RBA + "statistics/tables/",
    "rba_history": RBA + "statistics/historical-data.html",
    "rba_smp_recent": RBA + "publications/smp/2026/nov/",
    "rba_smp_prior": RBA + "publications/smp/2025/nov/",
    "rba_fsr": RBA + "publications/fsr/2026/mar/",
    "rba_smp_prior_contents": RBA + "publications/smp/2025/nov/contents.html",
    "rba_smp_recent_contents": RBA + "publications/smp/2026/nov/contents.html",
    "rba_fsr_global": RBA + "publications/fsr/2026/mar/the-global-macro-financial-environment.html",
    "rba_f2": RBA + "statistics/tables/csv/f2-data.csv",
    "rba_f16": RBA + "statistics/tables/csv/f16-data.csv",
    "rba_f17": RBA + "statistics/tables/csv/f17-yields.csv",
    "ecb_yields": ECB + "data/YC/B......?format=csvdata&lastNObservations=1",
    "ecb_rates": ECB + "data/IRS/B........?format=csvdata&lastNObservations=1",
    "ecb_fm": ECB + "data/FM/B......?format=csvdata&lastNObservations=1",
    "rba_smp_latest_graphs": RBA + "publications/smp/2026/nov/xlsx/smp-graph-data.xlsx",
    "rba_smp_prior_graphs": RBA + "publications/smp/2025/nov/xlsx/smp-graph-data.xlsx",
    "rba_fsr_contents": RBA + "publications/fsr/2026/mar/contents.html",
    "rba_fsr_graphs": RBA + "publications/fsr/2026/mar/xlsx/fsr-graph-data.xlsx",
    "bis_catalog": BIS + "dataflow/BIS",
    "ecb_catalog": ECB + "dataflow/ECB",
}


def probe(raw, fetch=False):
    """Save only public landing pages and official catalogues. Never follow redirects."""
    path = Path(raw) / "discovery"
    path.mkdir(parents=True, exist_ok=True)
    records = []
    for key, url in PROBES.items():
        assert urlsplit(url).hostname in {"www.rba.gov.au", "stats.bis.org", "data-api.ecb.europa.eu"}
        body, receipt = path / key, path / (key + ".json")
        if fetch and not receipt.exists():
            info = dict(key=key, url=url, status="", sha256="")
            try:
                response = requests.get(url, allow_redirects=False, timeout=30)
                info["status"] = str(response.status_code)
                if response.status_code == 200:
                    info["sha256"] = sha256(response.content).hexdigest()
                    body.write_bytes(response.content)
            except requests.exceptions.RequestException as e:
                info["status"] = type(e).__name__
            info["checked_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
            receipt.write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
        if receipt.exists():
            row = json.loads(receipt.read_text())
            if row["url"] != url or row["sha256"] and sha256(body.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("Source discovery receipt mismatch " + key)
            if row["sha256"]:
                row["inventory"] = inventory(key, body)
            records.append(row)
    return pd.DataFrame(records)


def inventory(key, body):
    """Report metadata only. Exclude restricted chart panels and individual issues."""
    if key in ("ecb_yields", "ecb_rates", "ecb_fm"):
        series = pd.read_csv(body, usecols=["KEY", "REF_AREA"])
        return f"{series.KEY.nunique()} keys. Areas " + ", ".join(sorted(series.REF_AREA.unique()))
    if key.endswith("_graphs"):
        book = openpyxl.load_workbook(BytesIO(body.read_bytes()), read_only=True, data_only=True)
        try:
            header = list(book.worksheets[1].iter_rows(max_row=7, values_only=True))
            return " | ".join(f"{title} ({header[6][j]})" for j, title in enumerate(header[3])
                              if re.search(r"sovereign|government bond yield", str(title), flags=re.I))
        finally:
            book.close()
    if key in ("rba_f2", "rba_f16", "rba_f17"):
        with body.open(encoding="utf-8-sig") as f:
            fields = next(r[1:] for r in csv.reader(f) if r and r[0] == "Title")
        if key == "rba_f17":
            return f"{len(fields)} tenors up to {fields[-1]}"
        return ", ".join(dict.fromkeys(fields))
    return ""


COUNTRIES = ("US", "DE", "JP", "UK", "AU")
TENORS = (2, 5, 10, 30)
PUBLISHED_PAIRS = {(2, 10), (5, 30), (10, 30)}
EXTRA_PAIRS = tuple(k for k in combinations(TENORS, 2) if k not in PUBLISHED_PAIRS)
FLIES = ((2, 5, 10), (5, 10, 30))
COLUMNS = ["open", "high", "low", "close", "cut_utc", "available_utc", "availability"]


def _asset(country, years):
    label = country + "".join(f"{n}Y" for n in years)
    return label + ("_ZC" if country == "UK" else "")


def _read(root, ticker, coverage, stamp):
    """Keep observations with a known complete timestamp in the parent build."""
    f = root / "bars" / (ticker + ".csv")
    data = pd.read_csv(f, float_precision="round_trip")
    meta = coverage.loc[ticker]
    if list(data) != ["date", *COLUMNS] or int(meta.n) != len(data) or meta.unit != "bp":
        raise ValueError("Parent schema mismatch " + ticker)
    data.index = pd.DatetimeIndex(pd.to_datetime(data.pop("date")), name="date")
    if data.index.has_duplicates or not data.index.is_monotonic_increasing:
        raise ValueError("Duplicate or unsorted yield dates " + ticker)
    for key in ("cut_utc", "available_utc"):
        data[key] = pd.to_datetime(data[key], utc=True)
    if not data.empty:
        if data[["cut_utc", "available_utc", "availability", "close"]].isna().any().any():
            raise ValueError("Missing timing or yield " + ticker)
        if ((data.cut_utc > data.available_utc).any() or not np.isfinite(data.close).all()
                or str(data.index[0].date()) != meta["first"] or str(data.index[-1].date()) != meta["last"]):
            raise ValueError("Inconsistent parent clocks or coverage " + ticker)
    kept = data.loc[(data.cut_utc <= stamp) & (data.available_utc <= stamp)]
    return kept, dict(asset=ticker, source=meta.source, status=meta.status, rows=len(data),
                      eligible=len(kept), sha256=sha256(f.read_bytes()).hexdigest())


def _join(legs):
    """Form an unweighted yield butterfly or a long-minus-short spread, in bp."""
    common = legs[0].index
    for x in legs[1:]:
        common = common.intersection(x.index, sort=False)
    result = pd.DataFrame(index=common, columns=COLUMNS)
    if result.empty:
        return result
    joined = [d.loc[common] for d in legs]
    values = [d.close for d in joined]
    if len(values) == 2:
        result["close"] = values[1] - values[0]
    else:
        result["close"] = 2 * values[1] - values[0] - values[2]
    for field in ["cut_utc", "available_utc"]:
        latest = pd.concat([d[field] for d in joined], axis=1).max(axis=1)
        result[field] = latest.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    result["availability"] = ["|".join(dict.fromkeys(row)) for row in zip(*(d.availability for d in joined))]
    return result


def _validate_parent_pairs(directory, country, nodes, stamp):
    """Reject a changed maturity convention before producing additional spreads."""
    for pair in sorted(PUBLISHED_PAIRS):
        path = directory / "bars" / (_asset(country, pair) + ".csv")
        saved = pd.read_csv(path, float_precision="round_trip")
        saved = saved[(pd.to_datetime(saved.cut_utc, utc=True) <= stamp)
                      & (pd.to_datetime(saved.available_utc, utc=True) <= stamp)]
        calc = _join([nodes[t] for t in pair])
        if not np.array_equal(pd.to_datetime(saved.date).to_numpy(), calc.index.to_numpy()):
            raise ValueError(f"Parent slope dates differ for {country}, {pair}")
        if not np.allclose(saved.close.astype(float), calc.close.astype(float), rtol=0, atol=1e-9):
            raise ValueError(f"Parent slope convention differs for {country}, {pair}")


def build(raw: Path, target: Path, cutoff, fetch: bool):
    """Derive new curves from sibling wide/bars only, with no previous ID overwritten.

    Fetch is accepted for compatibility. Refresh the wide build first. Public
    catalogue discovery is optional, isolated in probe(), and supplies no bars.
    """
    target = Path(target)
    parent = target.parent / "wide"
    stamp = pd.Timestamp(cutoff)
    stamp = stamp.tz_localize("UTC") if stamp.tz is None else stamp.tz_convert("UTC")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(cutoff)):
        stamp += pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    if target.resolve() == parent.resolve():
        raise ValueError("Separate destination required")
    coverage = pd.read_csv(parent / "coverage_curves.csv").set_index("asset", verify_integrity=True)
    folder = target / "bars"
    folder.mkdir(parents=True, exist_ok=True)
    records, inputs = [], []
    for country in COUNTRIES:
        nodes = {}
        for t in TENORS:
            ticker = _asset(country, (t,))
            nodes[t], info = _read(parent, ticker, coverage, stamp)
            inputs.append(info)
        _validate_parent_pairs(parent, country, nodes, stamp)
        for years in (*EXTRA_PAIRS, *FLIES):
            name = _asset(country, years)
            if name in coverage.index or (parent / "bars" / (name + ".csv")).exists():
                raise ValueError("Duplicate curve ID " + name)
            keys = [_asset(country, (n,)) for n in years]
            legs = [nodes[t] for t in years]
            frame = _join(legs)
            metadata = coverage.loc[keys]
            expected = metadata.expected.unique()
            if len(expected) != 1:
                raise ValueError("Parent expected-date disagreement for " + name)
            expected = str(expected[0])
            if len(years) == 2:
                formula = keys[1] + " minus " + keys[0] + "."
            else:
                formula = "Twice " + keys[1] + " minus " + keys[0] + " minus " + keys[2] + "."
            desc = formula + " Common dates only. Latest leg availability."
            absent = [key for key, df in zip(keys, legs) if df.empty]
            if frame.empty:
                status = "source_blocked" if metadata.status.eq("source_blocked").any() else "unavailable"
                if absent:
                    desc += " Missing " + ", ".join(absent) + "."
                    if country == "DE":
                        desc += " No staged Bundesbank nodes. ECB daily YC covers the euro-area aggregate."
                    if country == "AU" and 30 in years:
                        desc += " No RBA F2 30Y. F16 lists individual issues. F17 ends at 10Y."
                else:
                    desc += " No shared dates."
            else:
                status = "fresh" if str(frame.index[-1].date()) == expected else "stale"
                if country == "UK":
                    desc += " BoE nominal zero-coupon curve. Limited current workbook in this capture."
                elif country == "AU":
                    desc += " RBA F2 published interpolated nodes. Weekly release clock."
                elif country == "JP":
                    desc += " MOF historical backfill remains flagged."
                elif country == "US" and 30 in years:
                    desc += " The 30Y publication gap remains."
            frame.to_csv(folder / (name + ".csv"), float_format="%.17g")
            records.append(dict(asset=name, asset_class="Rates",
                                source=" | ".join(dict.fromkeys(metadata.source)),
                                status=status, detail=desc, first=frame.index[0].date() if len(frame) else "",
                                last=frame.index[-1].date() if len(frame) else "", n=len(frame), unit="bp",
                                expected=expected, bar_type="close-only" if len(frame) else "unavailable",
                                last_available_utc=frame.available_utc.iat[-1] if len(frame) else ""))
    out = pd.DataFrame(records)
    if out.asset.duplicated().any() or len(out) != len(COUNTRIES) * (len(EXTRA_PAIRS) + len(FLIES)):
        raise ValueError("Missing or repeated curve IDs")
    out.to_csv(target / "coverage_curve_extra.csv", index=False)
    pd.DataFrame(inputs).to_csv(target / "sources_curve_extra.csv", index=False)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--probe", action="store_true", help="Inspect official catalogues separately")
    args = parser.parse_args()
    if args.probe:
        report = probe(args.raw, args.fetch)
        report.to_csv(args.raw / "catalogues.csv", index=False)
        print(report.to_string(index=False))
    output = build(args.raw, args.target, args.cutoff, args.fetch)
    print(output[["asset", "status", "first", "last", "n"]].to_string(index=False))
