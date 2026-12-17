"""Verify observation metadata, source integrity and replay. No trading outcomes."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import re

import numpy as np
import pandas as pd

import credit_source as credit
from credit_probe import ALTERNATIVES


def _path(asset):
    return Path("monthly" if asset.endswith("_M") else "bars") / (asset+".csv")


def audit(raw, target, cutoff):
    ledger = credit._archive(raw, cutoff, False)
    coverage = pd.read_csv(target/"coverage_credit.csv").set_index("asset")
    assert set(coverage.index) == set(credit.OAS) | set(credit.GAPS)
    assert coverage.index.is_unique
    with TemporaryDirectory(dir=raw.parent) as folder:
        twin = Path(folder)
        with patch("socket.socket.connect", side_effect=AssertionError("Network during replay")):
            credit.build(raw, twin, cutoff, fetch=False)
        paths = sorted(p.relative_to(twin) for p in twin.rglob("*.csv"))
        for path in paths:
            assert (twin/path).read_bytes() == (target/path).read_bytes(), path
        print("Identical offline reconstruction", len(paths), "files")
        # Verify CSV ingest independently of the paginated text parser.
        for code in credit.SERIES:
            series, _, kind = credit._fred(raw, ledger, code)
            if kind != "indexed FRED":
                continue
            simulated = series.rename(code)/100.
            if code in ("BAA","AAA"):
                simulated.index = simulated.index.to_period("M").to_timestamp()
            simulated.rename_axis("observation_date").to_csv(twin/(code+".csv"))
            meta = pd.DataFrame([dict(series=code, status=200, kind="staged", part=0, path=code+".csv")])
            reparsed, _, _ = credit._fred(twin, meta, code)
            np.testing.assert_array_equal(series.index, reparsed.index)
            np.testing.assert_array_equal(series.values, reparsed.values)
    for asset, row in coverage.iterrows():
        path = target/_path(asset)
        if not row.n:
            assert not path.exists()
            continue
        df = pd.read_csv(path, parse_dates=["date","cut_utc","available_utc"]).set_index("date")
        assert df.index.is_unique and df.index.is_monotonic_increasing and len(df)==row.n
        assert df.index[0].date().isoformat() == row["first"] and df.index[-1].date().isoformat() == row["last"]
        assert (df.index.is_month_end if asset.endswith("_M") else df.index.weekday<5).all()
        assert np.isfinite(df.close).all() and df[["open","high","low"]].isna().all().all()
        assert (df.cut_utc<=df.available_utc).all() and (df.available_utc<=cutoff).all()
        print(asset, row["first"], row["last"], row.n, "verified")


def _probe(raw, name):
    path = raw/"probe"/name
    meta = json.loads(path.with_suffix(".json").read_text())
    assert meta["status"] == 200 and ALTERNATIVES[name] == meta["url"]
    assert meta["sha256"] == sha256(path.read_bytes()).hexdigest()
    return path.read_text()


def notes(raw, target, cutoff):
    """Document the particular capture. A weekly refresh leaves this unchanged."""
    ledger = credit._archive(raw, cutoff, False)
    coverage = pd.read_csv(target/"coverage_credit.csv").set_index("asset")
    overlap = pd.read_csv(target/"credit_overlap.csv")
    assert len(overlap)==len(credit.YIELDS) and not overlap.changed_n.any()
    capture = ledger[ledger.kind.eq("index") & ledger.part.eq(0)].set_index("series").path
    bodies = {code:(raw/capture.loc[code]).read_text() for code in credit.SERIES}
    titles = {code:re.search(r"\| Title \| (.*?) \|", body)[1] for code,body in bodies.items()}
    windows = {re.search(r"Starting in (\w+ \d{4}), this series will only include (\d+) years", bodies[k]).groups()
               for k in credit.OAS.values()}
    assert len(windows)==1
    start, years = windows.pop()
    status, = ledger.loc[ledger.series.isin(credit.SERIES) & ledger.kind.eq("direct"),"status"].unique()
    assert status==503
    ice = " and ".join(f"[{titles[k]}]({credit.TABLE}{k})" for k in credit.OAS.values())
    moody = " and ".join(f"[{titles[k]}](https://fred.stlouisfed.org/series/{k})" for k in ("DBAA","DAAA"))
    discontinuation = re.search(r"were discontinued on (\w+ \d+, \d{4})", _probe(raw,"h15_qa"))[1]
    hy = _probe(raw,"feds_hy").split("Figure 2:")[1].split("</table>")[0]
    assert "MarkitHub" in hy and "non-Board" in _probe(raw,"feds_license")
    days = re.findall(r"<tr(?: [^>]*)?>\s*<td(?: [^>]*)?>([0-9/]+)</td>", hy)
    end = pd.Timestamp(days[-1]).date()
    dates = pd.read_csv(target/_path("BAA20Y"), parse_dates=["date"]).date
    j = dates.diff().idxmax()
    labels = {
        "USIG":"ICE BofA US investment-grade OAS", "USHY":"ICE BofA US high-yield OAS",
        "BAA10Y":"Moody’s Baa less 10Y Treasury", "BAA20Y":"Moody’s Baa less 20Y Treasury",
        "BAA_AAA":"Moody’s Baa less Aaa",
    }
    rows = "\n".join(f"| `{k}` | {labels[k.removesuffix('_M')]} | {'Monthly' if k.endswith('_M') else 'Daily'} "
                     f"| {r['first']} | {r['last']} | {r.n:,} |" for k,r in coverage.iterrows())
    weekend, = set(int(re.search(r"Excluded (\d+)", coverage.loc[k,"detail"])[1]) for k in credit.OAS)
    return f"""# US corporate credit

Only the two ICE series measure option-adjusted spreads. FRED limits each to {years} years as of {start}. The longer Moody’s histories measure investment-grade yield gaps. No high-yield observations were inferred from them.

| ID | Measure | Frequency | First | Last | Observations |
|---|---|---|---|---|---:|
{rows}

The cutoff was {cutoff.isoformat()}. A positive change is widening, in basis points. The daily rows trail the final weekday because the public observations available at capture ended earlier. The counts exclude {weekend} month-end weekend accrual entries from each ICE series. Each weekday or month must have observations on both legs. There is no filling, resampling of daily quotes into monthly observations or splicing of providers.

## History and interpretation

- **ICE Data Indices via FRED.** See the Notes on {ice}. ICE uses constituent option-adjusted spreads against the spot Treasury curve and weights by market capitalisation. The effective mix of issuers, ratings and durations changes with index membership. A fixed issuer basket cannot be reconstructed from the published aggregates.
- **Moody’s via FRED.** See the Notes on {moody}, and their monthly counterparts [BAA](https://fred.stlouisfed.org/series/BAA) and [AAA](https://fred.stlouisfed.org/series/AAA). Both grades are investment grade and refer to bonds with maturities of at least 20 years. The 20Y comparison is closer in tenor. Neither Treasury comparison matches duration, adjusts for options or controls for composition. Baa less Aaa adds differences in issuer mix across the two grades.
- **Treasury yields.** [Federal Reserve H.15]({credit.H15}) supplies constant maturities. The 10Y series follows the definitions of [BAA10Y](https://fred.stlouisfed.org/series/BAA10Y) and [BAA10YM](https://fred.stlouisfed.org/series/BAA10YM). The daily 20Y pair stops after {dates.iloc[j-1].date()} and resumes {dates.iloc[j].date()}. The monthly pair also preserves the gap. The Board [discontinued its publication of Moody’s rates]({ALTERNATIVES['h15_qa']}) on {discontinuation}. All {overlap.common_n.sum():,} overlapping observations in the four independent H.15 and FRED downloads agree.
- **Separate HY sources.** The Board’s [Financial Stability Monitoring, Figure 2]({ALTERNATIVES['feds_hy']}) provides fitted near- and far-forward high-yield spreads through {end}. It names third-party bond data in the source note. The [Board’s disclaimer]({ALTERNATIVES['feds_license']}) distinguishes third-party content. These forward spreads cannot extend the current ICE OAS series. No distinct open-licence, current US high-yield OAS history was verified.

## Licensing and local refresh

The ICE Notes limit end-of-day values, returns and index statistics to internal use without prior written approval. The Moody’s Notes also restrict redistribution. Keep source files, derived levels and price paths private. These links identify the providers’ terms.

[The builder](code/credit_source.py) accepts a private raw directory, target directory and UTC cutoff. Use `--fetch` for a new snapshot. Its normal inputs are the Board archive and unmodified [FRED graph downloads]({credit.CSV}{credit.OAS['USIG']}) with the series ID after `id=`. If local publisher CSVs are available, point `C04_STAGED_HISTORY` to a private directory with names `BAMLC0A0CM.csv`, `BAMLH0A0HYM2.csv`, `DBAA.csv`, `DAAA.csv`, `BAA.csv` and `AAA.csv`. The code requires a matching series header and dates.

At capture the FRED CSV service returned HTTP {status}. Publicly indexed FRED table text supplied the observations. For this optional local input, each file in the raw directory’s `index/` is named `<series>_<offset>.txt` with the FRED table URL, a first page at offset zero and overlapping continuations. The parser checks the published date range, every weekday or month, units and repeated rows. A missing source remains unavailable or, for Moody’s only, falls back to the separately identified historical H.15 release. The working ledger `sources_credit.csv` retains URLs, retrieval details and SHA-256 digests. [The audit](code/credit_verify.py) verifies replay with networking disabled.

Monthly observations use their reference month end. The time fields are descriptive. The date convention is 17:00 New York. Only the latest observation in each indexed FRED series carries its published last-update time. Other release times are approximated at 17:00 on the next weekday, or the same day for daily US Treasuries. For a pair the later timestamp applies. This convention cannot establish historical real-time availability.
"""


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff", type=pd.Timestamp)
    parser.add_argument("--notes", type=Path, help="Write capture-specific source notes")
    args = parser.parse_args()
    audit(args.raw, args.target, args.cutoff)
    if args.notes:
        args.notes.write_text(notes(args.raw, args.target, args.cutoff))
