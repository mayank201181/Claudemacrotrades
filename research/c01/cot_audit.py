"""Check source columns and cross-match CFTC CME reports to annual noncommercial nets.

No outcomes or z-scores. This runs offline against the frozen files and writes
only metadata and discrepancies under the private snapshot directory.
"""
from __future__ import annotations

import argparse
import re
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

if __package__:
    from .cot import CODES, CUTOFF, URLS, digest, reports, run, sources
else:
    from cot import CODES, CUTOFF, URLS, digest, reports, run, sources


def audit_inventory(root):
    """Inspect the native as-of calendar and unit definitions before mapping."""
    annual = reports(root)
    data = annual[annual.contract.isin(CODES)].copy()
    data.sort_values(["contract", "report_date"], inplace=True)
    data["week"] = data.report_date.dt.to_period("W-FRI")
    irregular = data.loc[data.report_date.dt.dayofweek != 1, "report_date"]
    print("As-ofs outside Tuesday", irregular.drop_duplicates().sort_values().dt.strftime("%Y-%m-%d %a").to_list())
    duplicates = data[data.duplicated(["contract", "week"], keep=False)]
    print("Colliding calendar weeks before aligning Friday as-ofs",
          duplicates.week.astype(str).unique().tolist())
    print("Missing numerics", data[["long", "short", "oi"]].apply(pd.to_numeric, errors="coerce").isna().sum())
    print("Missing before alignment", pd.period_range(data.week.min(), data.week.max(),
                                                    freq="W-FRI").difference(data.week))
    rows = []
    for path in sorted((root / "raw").glob("deacot*.zip")):
        with ZipFile(path) as archive:
            files = [f for f in archive.namelist() if f.lower().endswith((".txt", ".csv"))]
            with archive.open(files[0]) as f:
                header = pd.read_csv(f, nrows=0, encoding="latin1")
                cols = header.columns[[0, 2, 3, 7, 8, 9, -4]]
                print(path.stem, *cols, sep="|")
            with archive.open(files[0]) as f:
                frame = pd.read_csv(f, usecols=[3, len(header.columns)-4], dtype=str, encoding="latin1")
                frame.columns = ["contract", "units"]
                frame["contract"] = frame.contract.str.strip()
                frame["units"] = frame.units.str.strip()
                rows.append(frame[frame.contract.isin(CODES)].drop_duplicates())
    units = pd.concat(rows).drop_duplicates().sort_values("contract")
    units.to_csv(root / "units.csv", index=False)
    print(units.to_string(index=False))


def cross_match(root):
    """Independently parse the weekly printed report, preserving all discrepancies."""
    raw = root / "raw"
    pos = pd.read_csv(root / "positions.csv", dtype={"contract": str},
                      parse_dates=["report_date", "week_end", "release_date"])
    assert not pos.duplicated(["asset", "week_end"]).any()
    assert (pos.release_date > pos.report_date).all()
    assert (pos.week_end.dt.dayofweek == 4).all()
    assert (pos.week_end - pos.report_date).dt.days.between(1, 7).all()
    assert pos.groupby("asset").release_date.diff().dt.days.dropna().ge(0).all()
    assert pos.asset.nunique() == len(CODES)
    print("No duplicate week, backward release, same-day release or missing contract")
    # The short format prints NON-COMMERCIAL long and short first.
    counts = re.compile(r"COMMITMENTS\s+([0-9,]+)\s+([0-9,]+)")
    matches = []
    for path in sorted((raw / "weekly").glob("*.htm")):
        report = pd.Timestamp(path.stem)
        text = path.read_text(encoding="latin1")
        weekly = {}
        annual = pos.loc[(pos.report_date == report) & (pos.contract.str[3:5] == "74")]
        if not annual.quality.str.contains("archive_wrong_asof|archive_missing").any():
            for block in text.split("Code-")[1:]:
                code = block[:6].strip()
                if code not in CODES:
                    continue
                if f"POSITIONS AS OF {report:%m/%d/%y}" not in block:
                    raise ValueError(f"Mismatched date for {code} on {report}")
                values = counts.search(block)
                if not values or code in weekly:
                    raise ValueError(f"Invalid or repeated text for {code} on {report}")
                long, short = [int(value.replace(",", "")) for value in values.groups()]
                weekly[code] = long - short
            for row in annual.itertuples():
                value = weekly.pop(row.contract, None)
                matches.append(dict(report_date=report, contract=row.contract, asset=row.asset,
                                    status="match" if value == row.net else
                                    ("mismatch" if value is not None else "missing_weekly")))
            for code in weekly:
                matches.append(dict(report_date=report, contract=code, asset=CODES[code][0],
                                    status="missing_annual"))
        else:
            for row in annual.itertuples():
                matches.append(dict(report_date=report, contract=row.contract, asset=row.asset,
                                    status="archive_invalid"))
    audit = pd.DataFrame(matches)
    audit.to_csv(root / "archive_check.csv", index=False)
    print(audit.groupby(["asset", "status"]).size().unstack(fill_value=0).to_string())
    print(audit.status.value_counts())
    if not audit.status.isin(("archive_invalid", "match")).all():
        raise ValueError("CFTC annual and weekly files disagree. Inspect archive_check.csv.")


def verify_replay(root):
    names = ["positions.csv", "releases.csv", "metadata.csv", "inventory.csv", "contracts.csv"]
    baseline = {name: digest(root / name) for name in names}
    for _ in range(2):
        with TemporaryDirectory(dir=root.parent) as temp:
            fresh = Path(temp)
            shutil.copytree(root / "raw", fresh / "raw")
            shutil.copyfile(root / "sources.csv", fresh / "sources.csv")
            run(fresh, "replay")
            if baseline != {name: digest(fresh / name) for name in names}:
                raise ValueError("CFTC rebuild does not match original data")
    print("Two clean replays match the original", baseline)


def write_notes(root, path):
    pos = pd.read_csv(root / "positions.csv", dtype={"contract": str})
    meta = pd.read_csv(root / "metadata.csv", dtype={"contract": str})
    clock = pd.read_csv(root / "releases.csv")
    cross = pd.read_csv(root / "archive_check.csv")
    too_short = ", ".join(meta.loc[~meta.eligible_history, "asset"])
    discordant = ", ".join(clock.loc[clock.quality.str.contains("archive_wrong_asof"), "report_date"])
    energy = pos.loc[pos.quality.str.contains("energy_reclassification")]
    compare = cross.status.value_counts()
    changes = pos.loc[pos.quality.str.contains("correction_notice")]
    table = "\n".join(
        f"| {d} | {group.release_date.max()} | {', '.join(group.asset)} |"
        for d, group in changes.groupby("report_date")
    )
    cohorts = "\n".join(
        f"| {flag} | {len(g)} | {g.report_date.min()} | {g.report_date.max()} |"
        for flag, g in clock.groupby(clock.quality.str.split("+", regex=False).str[0])
    )
    path.write_text(f"""# CFTC positioning inputs

**{len(pos):,} weekly rows across {len(meta)} contracts.** {meta.eligible_history.sum()} have at least one run of 156 consecutive report weeks. The other series ({too_short}) remain in the inventory with unavailable z-scores. The last report in the snapshot is {pos.report_date.max()}, released {pos.release_date.max()}. The study cutoff is {CUTOFF.isoformat()}. Eligibility still depends on each instrument's completed session.

## Contract choice and signs

The [annual CFTC Legacy futures-only archives]({URLS['archives.html']}) supply raw contract counts, noncommercial long less short, all maturities, excluding spreads. [The contract inventory](contracts.csv) includes the orientation and longest continuous run. One direct contract per instrument prevents splicing, double-counting and synthetic crosses. SPX and NDX use the E-mini series throughout. The CFTC introduced consolidated equity-index reports partway through the sample. N225 uses the dollar-denominated CME Nikkei contract. WTI uses NYMEX light sweet crude. Gold and copper use COMEX.

Contract units establish the sign. Long CAD, CHF or JPY against USD has negative loading on the study's USD-base quote. Short Treasury futures indicate a positive yield move. The USD/CNH contract has USD face value, and the old NYCE yen-per-pound contract has GBP face value. Both have positive orientation. All series other than inverse USD quotes and Treasury yields have positive orientation. The unadjusted net and the orientation occupy separate fields.

## Timing

* The [CFTC description]({URLS['about.html']}) and [release schedule]({URLS['calendar.html']}) place usual publication on Friday at 15:30 New York time, for Tuesday positions. The [CFTC FAQ, section 5]({URLS['faq.html']}) says there is no comprehensive historical release list. **Historical dates are reconstructed.** Silent revisions and unscheduled delays cannot be ruled out.
* Preserve the actual as-of. Monday through Wednesday as-ofs align to that Friday. Friday holiday substitutions align to the next Friday. The default release is the later of the aligned Friday and the third US government business day following the observation. The current official calendar and [special announcements]({URLS['notices.html']}) override that estimate. The government calendar includes mourning days and extra closures and counts listed half-day closures conservatively.
* [2013 shutdown]({URLS['backlog2013.html']}) recovery weeks use their Friday where the regulator gave only a week. [2018–19 shutdown]({URLS['backlog2019.html']}) uses the published Tuesday and Friday catch-up sequence. The ION delays use individual CFTC issuance notices. The later accelerated shutdown table supersedes the earlier 2025 schedule. The table below counts distinct as-of dates before contract-specific corrections.

| Basis | Dates | First as-of | Last as-of |
|---|---:|---|---|
{cohorts}

* A second check compares the CFTC's [weekly CME archive]({URLS['index2019.html']}) HTTP Last-Modified day to the schedule. The day agrees in {clock.quality.str.contains('archive_match').sum()} cases. Starting in 2019, a later individual update defers all instruments conservatively in {clock.quality.str.contains('archive_later').sum()} cases. A file modification cannot establish first publication and never advances release. The 2018 archive rollout and batches of three or more files modified on the same UTC date are unreliable for inferring delays. Those use the documented schedule or holiday model. {discordant} has a mismatched as-of in the short archive and uses the annual file plus schedule.
* The annual archive incorporates a retrospective energy reclassification. WTI observations starting {energy.report_date.min()} through {energy.report_date.max()} enter no earlier than {energy.release_date.max()}. Known corrections to the selected legacy files also defer the affected observations as follows. A later corrected value cannot be used for an earlier signal.

| Report | Release bound | Affected series |
|---|---|---|
{table}

Within each series release bounds are nondecreasing. The downstream join requires a strictly later local trading date, an as-of within 14 calendar days and a closed information set. A tied bound selects the latest report. A gap resets the 156-week sample. See [definitions](definitions.md) for the signal calculation.

## Audit and replay

An independent text parser found {compare['match']:,} matching noncommercial nets in the weekly CME short reports. The misdated archive above prevents {compare['archive_invalid']} comparisons. There are no disagreements among the available comparisons. This test compares two formats from one regulator. Two clean offline replays from the frozen source bytes and their SHA-256 index reproduced all five CFTC output files byte-for-byte.

Run `python research/c01/cot.py --root PATH --mode fetch` in a new private directory. For the exact snapshot, retain `raw/` and `sources.csv` and use `--mode replay`. Run `python research/c01/cot_audit.py --root PATH --inventory --verify-replay` to inspect units and verify the builds. A fresh download may differ after official revisions or a calendar rollover. No raw positions, prices or downloaded archives belong in Git.
""", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--verify-replay", action="store_true")
    parser.add_argument("--notes", type=Path, help="Write the data audit note after checking two clean replays")
    args = parser.parse_args()
    sources(args.root, "replay")
    if args.inventory:
        audit_inventory(args.root)
    cross_match(args.root)
    if args.verify_replay or args.notes:
        verify_replay(args.root)
    if args.notes:
        write_notes(args.root, args.notes)


if __name__ == "__main__":
    main()
