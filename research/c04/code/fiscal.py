"""Descriptive US federal deficit histories. Input files and outputs stay outside Git.

A positive value is a deficit. Reference dates are not announcement dates.
The historical data are published revisions, even when release dates are known.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

if __package__:
    from .fred_refresh import checked_file, guard_receipt
else:
    from fred_refresh import checked_file, guard_receipt

FRED = "https://fred.stlouisfed.org/"
ALFRED = "https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid="
MTS = "U.S. Department of the Treasury. Fiscal Service"
OMB = "U.S. Office of Management and Budget"
BEA = "U.S. Bureau of Economic Analysis"
MONTH = ("MTSDS133FMS", "MTSR133FMS", "MTSO133FMS")
META = {**{key: (MTS, "Monthly", "Millions") for key in MONTH},
        "GDP": (BEA, "Quarterly", "Billions"),
        "FYFSD": (OMB, "Annual, Fiscal Year", "Millions"),
        "FYGDP": (OMB, "Annual, Fiscal Year", "Billions")}
CALENDAR = {"release_dates_363": "Monthly Treasury Statement",
            "release_dates_53": "Gross Domestic Product"}
URL = {**{c: FRED + "graph/fredgraph.csv?id=" + c for c in META},
       **{c: ALFRED + c.split("_")[-1] for c in CALENDAR}}
ASSET = "US_DEFICIT_R12"
ANNUAL = "US_DEFICIT_FY"


def _utc(cutoff):
    stamp = pd.Timestamp(cutoff)
    stamp = stamp.tz_localize("UTC") if stamp.tz is None else stamp.tz_convert("UTC")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(cutoff)):
        stamp += pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    return stamp


def _source(raw, code, stamp, fetch):
    """Publisher or staged exports. Retained indexed tables are replay-only."""
    url = URL[code]
    filename = code + (".csv" if code in META else ".txt")
    dest = raw / stamp.date().isoformat()
    path = dest / filename
    receipt = dest / f"{code}.json"
    staged = raw.parent.parent / "staged" / "history" / filename
    archive = raw / "index" / (code + ".txt")
    if fetch and not receipt.exists() and not staged.is_file():
        dest.mkdir(exist_ok=True, parents=True)
        info = {"url": url, "status": "", "sha256": ""}
        try:
            r = requests.get(url, allow_redirects=False, timeout=30)
            info["status"] = str(r.status_code)
            if r.status_code == 200:
                path.write_bytes(r.content)
                info["sha256"] = hashlib.sha256(r.content).hexdigest()
        except requests.exceptions.RequestException as exc:
            info["status"] = type(exc).__name__
        info["retrieved_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
        receipt.write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")

    info = json.loads(receipt.read_text()) if receipt.exists() else {}
    if info and info["url"] != url:
        raise ValueError("Direct source mismatch " + code)
    guard_receipt(info, code, fetch=fetch, indexed=archive.is_file() and not staged.exists())
    if info.get("status") == "200":
        kind = "direct"
        if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("Direct source changed " + code)
    elif staged.is_file():
        checked_file(staged, stamp)
        path, kind = staged, "staged"
    elif not fetch and archive.is_file():
        path, kind = archive, "indexed"
        if code in META:
            url = FRED + "data/" + code
    else:
        raise FileNotFoundError(f"Need {filename} from {url} or a full indexed public table")
    data = path.read_bytes()
    record = dict(code=code, url=url, capture=kind, sha256=hashlib.sha256(data).hexdigest(),
                  direct_status=info.get("status", ""), source_updated_utc="")
    if kind == "direct":
        record["retrieved_utc"] = info["retrieved_utc"]
    return data.decode("utf-8-sig"), record


def _table(text, record):
    code = record["code"]
    if record["capture"] == "indexed":
        source, freq, unit = META[code]
        fields = (f"URL: {record['url']}\n", f"| Series ID | {code} |",
                  f"| Source | {source} |", f"| Frequency | {freq} |",
                  f"| Units | {unit} of Dollars |")
        if not all(field in text for field in fields):
            raise ValueError("Indexed FRED table header mismatch " + code)
        first, last = re.search(r"\| Date Range \| ([\d-]+) to ([\d-]+) \|", text).groups()
        update, zone = re.search(r"\| Last Updated \| (.+?) (C[DS]T) \|", text).groups()
        stamp = pd.to_datetime(update, format="%Y-%m-%d %I:%M %p").tz_localize("America/Chicago")
        if stamp.tzname() != zone:
            raise ValueError("FRED time zone mismatch " + code)
        record["source_updated_utc"] = stamp.tz_convert("UTC").isoformat()
        rows = re.findall(r"(?m)^\| (\d{4}-\d{2}-\d{2}) \| ([-+.\d]+) \|$", text)
        if not rows or (rows[0][0], rows[-1][0]) != (first, last):
            raise ValueError("Incomplete FRED table " + code)
        frame = pd.DataFrame(rows, columns=["observation_date", code])
    else:
        frame = pd.read_csv(io.StringIO(text), dtype=str)
        if list(frame) not in (["observation_date", code], ["DATE", code]):
            raise ValueError("Unexpected FRED CSV " + code)
    idx = pd.DatetimeIndex(pd.to_datetime(frame.iloc[:, 0], format="%Y-%m-%d"), name="date")
    if not idx.is_monotonic_increasing or idx.has_duplicates or idx.empty:
        raise ValueError("Bad reference dates " + code)
    if code in MONTH or code == "GDP":
        freq = "MS" if code in MONTH else "QS"
        expected = pd.date_range(idx[0], idx[-1], freq=freq)
        if not idx.equals(expected):
            raise ValueError("Missing or misaligned source periods " + code)
    elif not (idx.is_quarter_end.all() and np.isin(idx.month, [6, 9]).all()
              and (np.diff(idx.year) == 1).all()):
        raise ValueError("Expected fiscal-year ends, including the transition, for " + code)
    values = pd.to_numeric(frame[code].replace(".", np.nan)).to_numpy(dtype=float)
    if not np.isfinite(values).all() or ("GDP" in code and (values <= 0).any()):
        raise ValueError("Invalid or missing value " + code)
    record.update(first=idx[0].date(), last=idx[-1].date(), n=len(idx))
    return pd.Series(values, index=idx, name=code)


def _dates(text, record):
    code = record["code"]
    heading = r"(?m)^\s*Release:\s*" + re.escape(CALENDAR[code]) + r"\s*$"
    if not re.search(heading, text) or "Release Dates:" not in text:
        raise ValueError("Unexpected ALFRED release table " + code)
    dates = pd.DatetimeIndex(re.findall(r"(?m)^\s*(\d{4}-\d{2}-\d{2})\s*$",
                                       text.split("Release Dates:")[-1]))
    if not len(dates) or dates.has_duplicates or not dates.is_monotonic_increasing:
        raise ValueError("Invalid release sequence " + code)
    record.update(first=dates[0].date(), last=dates[-1].date(), n=len(dates))
    return dates


def _monthly(data, records, stamp):
    balance, receipts, outlays = (data[c] for c in MONTH)
    if not (balance.index.equals(receipts.index) and balance.index.equals(outlays.index)):
        raise ValueError("Refresh all three MTS tables together")
    residual = balance - receipts + outlays
    if residual.abs().max() > 1.000001:
        raise ValueError("MTS balance inconsistent with receipts and outlays beyond USD 1 million")
    d = pd.DataFrame({"balance_usd_mn": balance, "identity_residual_usd_mn": residual})
    d["reference_end"] = d.index + pd.offsets.MonthEnd(0)
    d["deficit_r12_usd_bn"] = -balance.rolling(12, min_periods=12).sum() / 1000
    d = d.dropna(subset=["deficit_r12_usd_bn"])

    # Pair by order. A shutdown can cause two releases in a month, or none.
    releases = data["release_dates_363"]
    first = (releases[0].to_period("M") - 1).start_time
    keys = pd.date_range(first, periods=len(releases), freq="MS")
    lag = releases - (keys + pd.offsets.MonthEnd(0))
    if (lag.days < 1).any() or (lag.days > 60).any():
        raise ValueError("MTS release order needs review")
    d["release_date"] = pd.Series(releases, index=keys).reindex(d.index)
    old = d.index < first
    d.loc[old, "release_date"] = d.loc[old, "reference_end"] + pd.offsets.MonthEnd(1)
    d["release_basis"] = np.where(old, "assumed following month-end", "ALFRED release order")
    if d.release_date.isna().any():
        raise ValueError("MTS table is newer than its ALFRED calendar. Refresh them together")
    # Calendar dates have no clock. The proxy is midnight in Chicago after release day.
    # The newest indexed balance carries FRED's actual last-update minute.
    d["proxy_available_utc"] = ((d.release_date + pd.Timedelta(days=1)).dt
                                .tz_localize("America/Chicago").dt.tz_convert("UTC"))
    update = records[MONTH[0]]["source_updated_utc"]
    if update and d.index[-1] == balance.index[-1]:
        t = pd.Timestamp(update)
        if t.tz_convert("America/Chicago").date() == d.release_date.iloc[-1].date():
            d.loc[d.index[-1], "proxy_available_utc"] = t
            d.loc[d.index[-1], "release_basis"] = "ALFRED date, FRED update time"
    d = d.loc[d.proxy_available_utc <= stamp].copy()

    # Prevent a late MTS from pulling in a GDP quarter beyond its reference month.
    # GDP's ALFRED calendar includes benchmark revisions and data corrections.
    # The first entry >=24 calendar days after quarter end is an eligibility
    # convention, not a claim that every first estimate arrived on that date.
    g = data["GDP"].rolling(4, min_periods=4).mean().dropna()
    periods = g.index + pd.offsets.QuarterEnd(0)
    dates = data["release_dates_53"]
    pos = dates.searchsorted(periods + pd.Timedelta(days=24))
    ok = pos < len(dates)
    quarters = pd.DataFrame({"gdp_quarter_end": periods[ok],
                              "gdp_eligible_date": dates[pos[ok]],
                              "gdp_4q_usd_bn": g.to_numpy()[ok]})
    # Use the same denominator clock before and after ALFRED coverage begins.
    pick = quarters.gdp_eligible_date.searchsorted(d.reference_end, side="right") - 1
    if (pick < 0).any():
        raise ValueError("No GDP denominator available")
    for key in quarters:
        d[key] = quarters[key].to_numpy()[pick]
    if ((d.gdp_quarter_end > d.reference_end) | (d.gdp_eligible_date > d.reference_end)
            | ((d.reference_end - d.gdp_quarter_end).dt.days > 190)).any():
        raise ValueError("Ineligible or stale GDP denominator")
    d["close"] = 100 * d.deficit_r12_usd_bn / d.gdp_4q_usd_bn
    d["vintage_status"] = "revised history"
    for key, source in (("mts_source_updated_utc", MONTH[0]), ("gdp_source_updated_utc", "GDP")):
        d[key] = records[source]["source_updated_utc"]
    return d


def _annual(data, monthly, stamp):
    bal = data["FYFSD"]
    both = pd.concat([bal, data["FYGDP"]], axis=1, join="inner").dropna()
    both = both[both.index < stamp.tz_localize(None)].copy()
    if not (np.diff(both.index.year) == 1).all():
        raise ValueError("Gap in fiscal-year match")
    both["fiscal_year_end"] = both.index
    both["close"] = -100 * both.FYFSD / (1000 * both.FYGDP)
    mts = monthly.set_index("reference_end").deficit_r12_usd_bn
    both["mts_minus_omb_deficit_usd_bn"] = mts + both.FYFSD / 1000
    both.index = pd.DatetimeIndex(both.index.year.astype(str) + "-01-01", name="date")
    return both


def build(raw: Path, target: Path, cutoff: str, fetch: bool):
    """Write private input tapes, a release ledger, coverage and source hashes."""
    raw, target = Path(raw), Path(target)
    stamp = _utc(cutoff)
    data, records = {}, {}
    for c in URL:
        content, row = _source(raw, c, stamp, fetch)
        data[c] = (_table if c in META else _dates)(content, row)
        if row["source_updated_utc"] and pd.Timestamp(row["source_updated_utc"]) > stamp:
            raise ValueError("Snapshot revised after cutoff. Supply an earlier capture for " + c)
        records[c] = row
    monthly = _monthly(data, records, stamp)
    annual = _annual(data, monthly, stamp)
    coverage = []
    for frame, asset, freq, name, sources, note in [
        (monthly, ASSET, "monthly", "US federal deficit, trailing 12 months, % of GDP",
         [*MONTH, "GDP", *CALENDAR],
         "Treasury monthly balances divided by trailing four eligible quarterly nominal GDP SAAR "
         "observations averaged in levels. Revised history with release-date proxies."),
        (annual, ANNUAL, "annual", "US federal deficit, fiscal year, % of GDP",
         ["FYFSD", "FYGDP"], "OMB balance and GDP with identical fiscal ends. "
         "Reference-year labels only. Transition quarter excluded.")]:
        if frame.empty or not np.isfinite(frame.close).all():
            raise ValueError("No complete ratio history " + asset)
        folder = target / freq
        folder.mkdir(parents=True, exist_ok=True)
        frame[["close"]].to_csv(folder / (asset + ".csv"), float_format="%.17g")
        coverage.append(dict(asset=asset, frequency=freq, unit="pp", name=name,
                             source=" ".join(records[c]["url"] for c in sources),
                             detail=note + " Positive values indicate deficits.",
                             first=frame.index[0].date(), last=frame.index[-1].date(), n=len(frame)))
    monthly.to_csv(target / "fiscal_vintages.csv", float_format="%.17g")
    annual.to_csv(target / "fiscal_fy.csv", float_format="%.17g")
    pd.DataFrame(records.values()).to_csv(target / "sources_fiscal.csv", index=False)
    ledger = pd.DataFrame(coverage)
    ledger.to_csv(target / "coverage_fiscal.csv", index=False)
    return ledger


def notes(target, cutoff, output):
    """Build a public source note from the private input ledgers."""
    src = pd.read_csv(target / "sources_fiscal.csv").set_index("code").fillna("")
    m = pd.read_csv(target / "fiscal_vintages.csv", parse_dates=["date", "release_date"])
    a = pd.read_csv(target / "fiscal_fy.csv", parse_dates=["date", "fiscal_year_end"])
    for field in ("mts_source_updated_utc", "gdp_source_updated_utc"):
        m[field] = m[field].fillna("")
    last, fy = m.iloc[-1], a.iloc[-1]
    update = (f"the latest monthly balance carries the FRED update {last.mts_source_updated_utc}."
              if last.mts_source_updated_utc else "the monthly balance has no published update time in the CSV.")
    denominator = (f"The denominator comes from the GDP snapshot updated {last.gdp_source_updated_utc}."
                   if last.gdp_source_updated_utc else "The GDP CSV omits its update time.")
    trans = a.loc[a.fiscal_year_end.dt.month.diff() > 0, "fiscal_year_end"].iloc[0].year - 1
    oldest = m.loc[m.release_basis.str.contains("ALFRED")].iloc[0]
    n_assumed = m.release_basis.str.contains("assumed").sum()
    missing = len(pd.date_range(m.date.min(), m.date.max(), freq="MS")) - len(m)
    if src.capture.eq("indexed").all() and pd.to_numeric(src.direct_status, errors="coerce").eq(503).all():
        acquisition = ("The direct CSV and ALFRED text requests returned HTTP 503 in this capture. "
                       "Complete indexed public tables supplied the values and calendars. "
                       "The adapter checks series identities, units, endpoints, continuity and the "
                       "monthly fiscal identity. It records source hashes and update times outside the repository.")
    else:
        counts = src.capture.value_counts().sort_index()
        acquisition = ("FRED and ALFRED supplied " + ", ".join(f"{v} {k}" for k, v in counts.items())
                       + " inputs. The adapter checks series identifiers, dates, continuity and the monthly "
                       "fiscal identity. The private archive records hashes and available update times. "
                       "Graph CSV files omit source timestamps and units. The units follow the named series.")
    text = f"""# US federal deficit relative to nominal GDP

A positive ratio denotes a deficit. Values are percentages of GDP. Changes are percentage points. These are **revised descriptive histories**. The reference dates printed on charts cannot stand in for vintage estimates.

|Series|First reference|Last reference|Observations|Latest|
|---|---|---|---:|---:|
|Treasury, rolling 12 months|{m.date.min():%Y-%m}|{last.date:%Y-%m}|{len(m)}|{last.close:.3f}%|
|OMB, fiscal years|FY{a.date.min().year}|FY{fy.date.year}|{len(a)}|{fy.close:.3f}%|

At the {_utc(cutoff).isoformat()} cutoff, {update} Its trailing deficit is ${last.deficit_r12_usd_bn:,.2f} billion against ${last.gdp_4q_usd_bn:,.2f} billion of nominal GDP through {last.gdp_quarter_end}. {denominator} GDP can lag the monthly numerator.

## Construction and timing

- **Monthly**. Negate the sum of 12 consecutive Treasury balances in USD millions and divide by 1,000 for billions. Divide by the arithmetic mean of the four latest eligible quarterly BEA nominal GDP levels in USD billions at seasonally adjusted annual rates, then multiply by 100. Internal gaps total {missing} months. Each monthly balance agrees with receipts less outlays within USD 1 million of rounding. No interpolation.
- **Treasury release clock**. Pair ALFRED dates in order starting with the {oldest.date:%Y-%m} reference month. This handles a delayed release and two publications in one month. ALFRED dates can reflect first FRED availability or a revision. The private ledger uses midnight Chicago time after each release date unless the latest reference has a matching FRED update timestamp. The earlier {n_assumed} observations have an assumed following month-end release. All of these are timing proxies. The values themselves incorporate subsequent revisions.
- **GDP clock**. A quarter becomes eligible on the first ALFRED GDP release at least 24 calendar days after quarter-end. Only releases through the Treasury reference month-end enter. This rule skips early corrections and can defer an early advance print. The GDP calendar alone cannot identify first estimates.
- **Fiscal years**. Negate OMB's fiscal balance in millions and divide by OMB's fiscal GDP in billions on the identical fiscal year-end, with the same unit conversion. The OMB inputs begin in different years and end at {src.loc['FYFSD','last']} and {src.loc['FYGDP','last']}. The matched ratio stops at their common end. The June-to-September transition quarter in {trans} has no separate annual observation. Annual labels identify the year of the fiscal end. No publication-date interpretation. FRED's [precomputed ratio](https://fred.stlouisfed.org/data/FYFSGDA188S) uses calendar-year GDP.
- **Reconciliation**. The annual and monthly versions remain separate. At common fiscal ends the maximum absolute difference in their deficit numerators is ${a.mts_minus_omb_deficit_usd_bn.abs().max():,.3f} billion. The underlying balances differ even before assigning GDP. The private ledger records the discrepancies.

## Public inputs

{acquisition} To refresh, use the public downloads below, naming FRED files by series code with a CSV extension and ALFRED calendars by release code with a TXT extension. Keep them in the private history staging folder. An unchanged private capture remains an old reading.

|Input|Reference span|Rows|Table|Refresh|
|---|---|---:|---|---|
"""
    for c, r in src.iterrows():
        text += f"|{c}|{r['first']} to {r['last']}|{r.n}|[Source]({r.url})|[Download]({URL[c]})|\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--notes", type=Path)
    args = parser.parse_args()
    print(build(args.raw, args.target, args.cutoff, args.fetch)[["asset", "first", "last", "n"]].to_string(index=False))
    if args.notes:
        notes(args.target, args.cutoff, args.notes)
