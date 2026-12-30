"""Recover specific cells in ALFRED's dated public CSV, never the current series.

Default: verify the saved panel. With --refresh: re-read exact queries and
require the same (series, observation month, vintage date, observed value)
tuples. --local accepts the original markdown tables in .cache/regional.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
CACHE = ROOT / ".cache" / "regional"
ALFRED = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?"
QUERIES = TABLES / "regional_queries.csv"
PANEL = TABLES / "regional_alfred.csv"
SERIES = {
    "ny": ["GACDISA066MSFRBNY", "NOCDISA066MSFRBNY", "SHCDISA066MSFRBNY",
           "NECDISA066MSFRBNY", "DTCDISA066MSFRBNY", "IVCDISA066MSFRBNY"],
    "phl": ["GACDFSA066MSFRBPHI", "NOCDFSA066MSFRBPHI", "SHCDFSA066MSFRBPHI",
            "NECDFSA066MSFRBPHI", "DTCDFSA066MSFRBPHI", "IVCDFSA066MSFRBPHI"],
    "sny": ["BACDINA066MNFRBNY", "EMCDINA066MNFRBNY"],
    "sphl": ["GARBNDIF066MSFRBPHI", "NOBNDIF066MSFRBPHI", "SRBNDIF066MSFRBPHI",
             "NFBNDIF066MSFRBPHI", "IVBNDIF066MSFRBPHI"],
    "sphlnsa": ["GARBNDIF066MNFRBPHI"],
    "dal": ["BACTSAMFRBDAL", "VNWOSAMFRBDAL", "PRODSAMFRBDAL",
            "NEMPSAMFRBDAL", "DTMSAMFRBDAL", "FGISAMFRBDAL"],
    "sdal": ["TSSOSREVSAMFRBDAL", "TSSOSEMPSAMFRBDAL"],
}
FIELDS = ["headline", "orders", "production", "employment", "deliveries", "inventories"]
OUTPUT = {
    "ny": FIELDS, "phl": FIELDS, "sny": ["headline", "employment"],
    "sphl": ["headline", "orders", "production", "employment", "inventories"],
    "sphlnsa": ["clock_only"], "dal": FIELDS, "sdal": ["headline", "employment"],
}


def _period(code, stamp):
    # A calendar-tagged Dallas print on days 1–3 covers the prior month.
    if code.endswith("FRBDAL") and int(stamp[-2:]) <= 3:
        return str(pd.Period(stamp[:7], freq="M") - 1)
    return stamp[:7]


def _query(url):
    assert url.startswith(ALFRED)
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    ids, dates, starts, ends = [q[k][0].split(",") for k in ("id", "vintage_date", "cosd", "coed")]
    assert len(ids) == len(dates) == len(starts) == len(ends) > 0
    assert set(ids).issubset({code for codes in SERIES.values() for code in codes})
    for code, stamp, start, end in zip(ids, dates, starts, ends):
        assert end == _period(code, stamp) + "-01" and stamp <= "2026-12-26"
        assert start <= end <= stamp
    return ids, dates, ends


def _read(url, rows):
    """Require exact headers and select only the target month in each column."""
    ids, dates, ends = _query(url)
    header, *data = rows
    expected = ["observation_date"] + [i + "_" + d.replace("-", "") for i, d in zip(ids, dates)]
    if header != expected:
        raise ValueError("ALFRED vintage headers changed at " + url)
    by_month = {row[0]: row for row in data}
    if len(by_month) != len(data) or not data:
        raise ValueError("Incomplete ALFRED table at " + url)
    selected = []
    for j, (code, stamp, end) in enumerate(zip(ids, dates, ends), 1):
        raw = by_month[end][j] if end in by_month else ""
        value = None if raw in ("", ".") else float(raw)
        if value is not None and not -100 <= value <= 100:
            raise ValueError(f"Bad diffusion reading for {code} as of {stamp}")
        selected.append((code, stamp, value))
    return selected


def _digest(values):
    encoded = json.dumps(values, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def _local(file):
    rec = json.loads(file.read_text())
    body, url = rec["body"], rec["url"]
    assert "URL: " + url + "\n" in body and "[Showing" not in body
    rows = [[v.strip() for v in line[1:-1].split("|")] for line in body.splitlines()
            if line.startswith("| ") and not line.startswith("| ---")]
    values = _read(url, rows)
    return dict(query=file.stem[5:], fetched_utc_day="2026-12-26",
                requested=len(values), observed=sum(v is not None for _, _, v in values),
                selection_sha256=_digest(values),
                selection=" ".join("." if v is None else str(v) for _, _, v in values),
                url=url), values


def _replay(record):
    """Reconstruct each ordered tuple from the URL and lossless selected cells."""
    ids, dates, ends = _query(record.url)
    values = [None if x == "." else float(x) for x in record.selection.split()]
    assert len(values) == record.requested == len(ends)
    assert sum(v is not None for v in values) == record.observed
    assert all(v is None or -100 <= v <= 100 for v in values)
    tuples = list(zip(ids, dates, values))
    if _digest(tuples) != record.selection_sha256:
        raise ValueError(f"Saved values disagree with original digest for {record.query}")
    return record.query, tuples


def _refresh(record):
    error = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(record.url, timeout=35) as stream:
                body = stream.read(1_000_000).decode("utf-8-sig")
            values = _read(record.url, list(csv.reader(io.StringIO(body))))
            if _digest(values) != record.selection_sha256:
                raise ValueError(f"Vintage history changed for {record.query}")
            return record.query, values
        except OSError as exc:
            error = exc
    raise RuntimeError(f"ALFRED unavailable for {record.query}") from error


def _selected(records):
    """Use the issue-day vintage only. No prior-month carry or release-rule backfill."""
    cells = {}
    for name, values in records.items():
        for series, stamp, value in values:
            key = series, stamp
            if key in cells:
                assert cells[key][0] == value
            cells[key] = (value, name)
    out = []
    for tag, series in SERIES.items():
        sel = {}
        for (code, stamp), (value, _) in sorted(cells.items()):
            if code != series[0] or value is None:
                continue
            # No contemporaneous Philadelphia M vintage on 17 Nov 2022.
            if tag == "phl" and stamp.startswith("2022-11"):
                continue
            sel.setdefault(_period(code, stamp), stamp)
        for month, stamp in sorted(sel.items()):
            audit = "calendar"
            if tag.startswith("s") and tag != "sdal":
                prev = str((pd.Timestamp(stamp) - pd.Timedelta(days=1)).date())
                if (tag, month) in (("sny", "2014-03"), ("sphl", "2019-09"), ("sphlnsa", "2015-05")):
                    audit = "series starts"
                else:
                    prior_value, prior_query = cells[series[0], prev]
                    assert prior_value is None, (tag, month, prev, prior_value)
                    audit = prior_query
            row = dict(target="S" if tag.startswith("s") else "M",
                       region="NY" if tag in ("ny", "sny") else "DAL" if tag.endswith("dal") else "PHL",
                       month=month,
                       vintage_day=stamp, prior_check=audit, timing_only=tag=="sphlnsa")
            used = []
            for field, code in zip(OUTPUT[tag], series):
                value, key = cells[code, stamp]
                if field != "clock_only":
                    row[field] = value
                if key not in used:
                    used.append(key)
            if tag in ("sny", "sdal"):
                row["production"] = row["headline"]
            row["queries"] = " ".join(used)
            out.append(row)
    return pd.DataFrame(out).sort_values(["target", "region", "month"]).reset_index(drop=True)


def _cached_tables():
    """Convert verified dated extracts once. Cold replay uses the saved query ledger."""
    paths = sorted(p for p in CACHE.glob("vint_*.json") if re.fullmatch(
        r"vint_((s?ny|s?phl|sphlnsa|s?dal)_\d_\d{4}(_before)?|ny_extra_oct19|sny_extra_[01]_later1"
        r"|sphlnsa_extra_0_dec1[78]|sphl_extra_0_april21|phl_extra_nov22_28|ny_extra_emp18_28)", p.stem))
    local = [_local(p) for p in paths]
    records = {log["query"]: data for log, data in local}
    assert len(records) == 343  # A partial cache must not overwrite the ledger.
    panel = _selected(records)
    panel.to_csv(PANEL, index=False, float_format="%.9g")
    pd.DataFrame(log for log, _ in local).to_csv(QUERIES, index=False)


def verify(refresh=False):
    manifest = pd.read_csv(QUERIES, dtype={"selection": str})
    panel = pd.read_csv(PANEL)
    assert not panel.duplicated(["target", "region", "month"]).any()
    assert all(_period("FRBDAL" if x.region == "DAL" else "", x.vintage_day) == x.month
               for x in panel.itertuples())
    assert panel.loc[panel.timing_only, FIELDS].isna().all(axis=None)
    assert panel.loc[~panel.timing_only, "headline"].notna().all()
    assert set(" ".join(panel.queries).split()).issubset(set(manifest["query"]))
    assert len(manifest) == 343 and manifest["query"].is_unique
    records = dict(map(_replay, manifest.itertuples(index=False)))
    pd.testing.assert_frame_equal(_selected(records), panel, check_dtype=False, check_exact=True)
    if refresh:
        queries = manifest.itertuples(index=False)
        records = dict([_refresh(next(queries))])
        with ThreadPoolExecutor(max_workers=3) as pool:
            records.update(pool.map(_refresh, queries))
        pd.testing.assert_frame_equal(_selected(records), panel, check_dtype=False)
    print(panel.groupby(["target", "region", "timing_only"])[FIELDS].count().to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    if args.local:
        _cached_tables()
    verify(args.refresh)
