"""Monthly Shiller series from a workbook published by the observation cutoff.

Publication is checked for this snapshot. Historical reference dates are
retrospective and must not be used as trading-time release timestamps.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
import pandas as pd
import requests


REPOSITORY = "datasets/s-and-p-500"
WORKBOOK = "archive/shiller.xls"
COMMITS = f"https://api.github.com/repos/{REPOSITORY}/commits?"
RAW = f"https://raw.githubusercontent.com/{REPOSITORY}/"
YALE = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
SERIES = {
    "SHILLER_E_M": ("E", "%", "US composite trailing earnings per share"),
    "SHILLER_EYOY_M": ("eps_growth_yoy_pct", "pp", "US trailing earnings growth, year on year"),
    "SHILLER_REYOY_M": ("real_eps_growth_yoy_pct", "pp", "US real earnings growth, year on year"),
    "SHILLER_CAPE_M": ("CAPE", "turns", "US Shiller CAPE"),
}


def capture(folder, key, url, fetch, local=None):
    """Preserve replies and verify them again on network-free replay."""
    path = folder / (key + ".data")
    receipt = folder / (key + ".json")
    if fetch and not receipt.exists():
        if local is not None:
            content = local.read_bytes()
            status = "staged"
        else:
            reply = requests.get(url, timeout=45)
            reply.raise_for_status()
            content = reply.content
            status = reply.status_code
        entry = dict(key=key, url=url, path=path.name, status=status,
                     sha256=sha256(content).hexdigest(),
                     retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat())
        path.write_bytes(content)
        receipt.write_text(json.dumps(entry, indent=2, sort_keys=True) + "\n")
    entry = json.loads(receipt.read_text())
    content = path.read_bytes()
    if entry["url"] != url or sha256(content).hexdigest() != entry["sha256"]:
        raise ValueError("Shiller source receipt mismatch")
    return content, entry


def table(payload, *, omit_provisional=False):
    data = pd.read_excel(BytesIO(payload), sheet_name="Data", header=None)
    columns = {0: "Date", 1: "P", 3: "E", 4: "CPI", 7: "Price", 10: "Earnings", 12: "CAPE"}
    if not all(str(data.iat[7, k]).strip() == v for k, v in columns.items()):
        raise ValueError("Unexpected Shiller workbook layout")
    x = data.iloc[8:, list(columns)].rename(columns=columns)
    x = x.apply(pd.to_numeric, errors="coerce").dropna(subset=["Date"])
    # The workbook encodes October as YYYY.1 and January as YYYY.01.
    labels = (x.pop("Date") * 100).round().astype(int)
    x.index = pd.DatetimeIndex(pd.to_datetime(labels.astype(str), format="%Y%m"), name="date")
    assert x.index.equals(pd.date_range(x.index.min(), x.index.max(), freq="MS"))
    # A publisher can append a provisional price before the other columns
    # arrive. It is never a completed month, even if the file is unchanged
    # after month-end. Keep the provisional date for the other readers.
    provisional = x.index[-1]
    if omit_provisional:
        x = x.iloc[:-1].copy()
    assert x[["P", "CPI"]].gt(0).all().all()
    assert x.E.dropna().gt(0).all() and x.CAPE.dropna().gt(0).all()
    assert x.E.loc[:x.E.last_valid_index()].notna().all()
    if x.E.last_valid_index() is None or x.CAPE.last_valid_index() is None:
        raise ValueError("No published earnings or CAPE observations")
    assert x.CAPE.loc[x.CAPE.first_valid_index():x.CAPE.last_valid_index()].notna().all()
    # Real price/earnings may be rebased each month. The common factor cancels.
    real = x.E / x.CPI
    x["n_earnings"] = real.shift(1).rolling(120, min_periods=1).count()
    x["check_cape"] = (x.P / x.CPI) / real.shift(1).rolling(120, min_periods=1).mean()
    x.loc[x.index[:120], "check_cape"] = np.nan
    # A blank trailing multiple is unreported. Never promote the arithmetic
    # check into a source observation. Missing interior months still fail.
    checked = x.loc[:x.CAPE.last_valid_index()]
    if not np.allclose(checked.CAPE, checked.check_cape, rtol=1e-10, atol=1e-10, equal_nan=True):
        raise ValueError("Published CAPE does not reproduce from trailing real earnings")
    x["eps_growth_yoy_pct"] = x.E.pct_change(periods=12, fill_method=None) * 100
    x["real_eps_growth_yoy_pct"] = real.pct_change(periods=12, fill_method=None) * 100
    assert np.allclose(x.real_eps_growth_yoy_pct,
                       x.Earnings.pct_change(periods=12, fill_method=None) * 100,
                       atol=1e-10, equal_nan=True)
    x.attrs["provisional"] = provisional
    return x


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    raw, target = Path(raw), Path(target)
    cutoff = pd.Timestamp(cutoff)
    cutoff = cutoff.tz_localize("UTC") if cutoff.tz is None else cutoff.tz_convert("UTC")
    folder = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True, exist_ok=True)
    (target / "monthly").mkdir(parents=True, exist_ok=True)
    url = COMMITS + urlencode(dict(path=WORKBOOK, until=cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  per_page=1))
    body, entry = capture(folder, "valuation_commit", url, fetch)
    records = [entry]
    commit = json.loads(body)[0]
    published = pd.Timestamp(commit["commit"]["committer"]["date"])
    assert published <= cutoff and len(commit["sha"]) == 40
    link = RAW + commit["sha"] + "/" + WORKBOOK
    body, entry = capture(folder, "valuation_workbook", link, fetch)
    records.append(entry)
    book = table(body, omit_provisional=True)
    edge = cutoff.tz_localize(None).to_period("M").start_time
    main = book.loc[book.index < edge].copy()
    main["snapshot_published_utc"] = published
    assert main.index[-1] < cutoff.tz_localize(None)
    diag = dict(as_of_utc=cutoff.isoformat(), commit=commit["sha"], workbook=link,
                published_utc=published.isoformat(), excluded=book.attrs["provisional"].strftime("%Y-%m"),
                earnings_last=main.E.last_valid_index().strftime("%Y-%m"),
                cape_last=main.CAPE.last_valid_index().strftime("%Y-%m"),
                cape_count=int(main.n_earnings.loc[main.CAPE.last_valid_index()]), observations=len(main),
                cape_max_abs_error=float((main.CAPE - main.check_cape).abs().max()))
    stage = raw.parent.parent / "staged" / "history" / "shiller_ie.xls"
    if (fetch and stage.exists()) or (folder / "valuation_staged.json").exists():
        payload, entry = capture(folder, "valuation_staged", YALE, fetch, stage)
        records.append(entry)
        before = table(payload)
        for col in ("E", "CAPE"):
            overlap = main[col].to_frame("new").join(before[col].rename("old")).dropna()
            same = np.isclose(overlap.new, overlap.old, rtol=1e-10, atol=1e-10)
            assert len(overlap) > 120 and same.mean() > .95
            diag[col + "_common"] = len(overlap)
            diag[col + "_unchanged"] = int(same.sum())
            diag[col + "_stage_last"] = overlap.index[-1].strftime("%Y-%m")
    rows = []
    for asset, (column, unit, title) in SERIES.items():
        out = main[column].dropna()
        assert out.index.equals(pd.date_range(out.index[0], out.index[-1], freq="MS"))
        assert np.isfinite(out).all()
        out.rename("close").to_csv(target / "monthly" / (asset + ".csv"), float_format="%.17g")
        detail = ("Retrospective Shiller workbook. Monthly interpolation, no historical release times. ")
        if column == "CAPE":
            detail += (f"Last ratio uses {diag['cape_count']} of 120 prior real earnings. "
                       "Recent CPI may be estimated.")
        elif unit == "pp":
            detail += "Growth in percent. Use differences in percentage points."
        else:
            detail += "Trailing annual nominal earnings per share."
        rows.append(dict(asset=asset, frequency="monthly", unit=unit, name=title,
                         source=link, detail=detail, first=out.index[0].date(),
                         last=out.index[-1].date(), n=len(out)))
    keep = ["E", "eps_growth_yoy_pct", "real_eps_growth_yoy_pct", "CAPE",
            "n_earnings", "snapshot_published_utc"]
    main[keep].to_csv(target / "valuation.csv", float_format="%.17g")
    result = pd.DataFrame(rows)
    result.to_csv(target / "coverage_valuation.csv", index=False)
    pd.DataFrame(records).to_csv(target / "sources_valuation.csv", index=False)
    (target / "valuation_diagnostics.json").write_text(json.dumps(diag, indent=2, sort_keys=True) + "\n")
    return result


def audit(folder, twin=None, notes=None):
    diag = json.loads((folder / "valuation_diagnostics.json").read_text())
    if twin:
        paths = ["valuation.csv", "coverage_valuation.csv", "sources_valuation.csv",
                 "valuation_diagnostics.json"] + [f"monthly/{key}.csv" for key in SERIES]
        for name in paths:
            assert (folder / name).read_bytes() == (twin / name).read_bytes(), name
    if notes:
        overlap = ""
        if "E_common" in diag:
            earlier = (diag["E_stage_last"] < diag["earnings_last"]
                       and diag["CAPE_stage_last"] < diag["cape_last"])
            intro = "The staged Yale workbook ended earlier. " if earlier else ""
            use = ("The newer archive replaces the old vintage throughout." if earlier else
                   "The staged workbook is only an overlap check. The pinned revision supplies all observations.")
            overlap = (f"{intro}Across shared observations "
                       f"{diag['E_unchanged']:,}/{diag['E_common']:,} earnings and "
                       f"{diag['CAPE_unchanged']:,}/{diag['CAPE_common']:,} CAPE values agree "
                       f"to rounding. {use}")
        notes.write_text(f"""# US historical earnings and CAPE

The [Shiller workbook]({diag['workbook']}) was available in the [public archive](https://github.com/{REPOSITORY}/commit/{diag['commit']}) at {diag['published_utc']}, before the observation cutoff. The calculation uses the original workbook at full precision. {overlap}

- The [source notes](https://github.com/{REPOSITORY}/blob/{diag['commit']}/README.md) describe Robert Shiller’s reconstruction. Cowles annual observations are interpolated before 1926. Subsequent observations interpolate four-quarter S&P earnings totals. The index and accounting conventions evolve. This archive supports descriptive comparisons only. Reference months are not historical release dates.
- The final workbook row, {diag['excluded']}, uses a provisional price and is excluded. Earnings stop at {diag['earnings_last']}. Nominal year-on-year growth compares the trailing earnings series with its level twelve months earlier. Real growth makes that comparison after dividing each observation by its own CPI. Growth is expressed as a percentage and changes are measured in percentage points. No earnings are extrapolated.
- CAPE ends at {diag['cape_last']}. Its numerator is real price and its denominator averages available real earnings in the preceding 120 months, excluding the current month. The last ratio uses {diag['cape_count']} observations. Recent CPI can be estimated. The formula reproduces published values to within {diag['cape_max_abs_error']:.2g} multiple points.
- `code/valuation.py` pins the last workbook revision published by the cutoff and checks continuity, spreadsheet headers, reconstructed CAPE, real earnings growth, overlap and optional byte-level replay. The raw workbook, publication receipts and monthly levels stay out of Git.
""")
    return diag


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--twin", type=Path)
    p.add_argument("--notes", type=Path)
    a = p.parse_args()
    print(build(a.raw, a.target, a.cutoff, a.fetch).to_string(index=False))
    if a.twin:
        build(a.raw, a.twin, a.cutoff, False)
    print(audit(a.target, a.twin, a.notes))
