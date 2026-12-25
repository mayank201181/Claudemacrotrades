"""Check publication lags and two offline, raw-only reconstructions of C01 macro inputs."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from macro import CUTOFF, HERE, sha
from macro_calendar import BLS_HIST, REVISION_NOTE, correction_urls, jan_duplicates


def rebuild(root):
    with tempfile.TemporaryDirectory(prefix="raw-replay-", dir=root) as temp:
        path = Path(temp)
        shutil.copytree(root / "raw", path / "raw")
        shutil.copyfile(root / "sources.csv", path / "sources.csv")
        proc = subprocess.run(
            [sys.executable, str(HERE / "macro.py"), "--root", str(path), "--mode", "replay"],
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr)
        assert "CPI regenerated" in proc.stdout
        return {f.name: sha(f) for f in path.glob("*.csv") if f.name != "sources.csv"}


def evidence(root, path):
    # Preserve URLs and receipts for the external, indexed text sources.
    # The same checksum applies to all entries from one public text response.
    sources = pd.read_csv(root / "sources.csv").set_index("path")
    rows = []
    for filename in (
        "exa_main",
        "exa_cpi_calendar",
        "exa_cpi_releases",
        "exa_january",
        "exa_bls",
        "exa_cli_oecd",
        "exa_cli_us",
        "cpi_history",
    ):
        src = sources.loc["raw/" + filename]
        urls = [src.url]
        if filename == "exa_main":
            urls.append(REVISION_NOTE)
        elif filename == "exa_cpi_calendar":
            urls.append(BLS_HIST)
        elif filename == "exa_cpi_releases":
            urls = list(correction_urls(root / "raw").values())
        elif filename == "exa_january":
            urls = list(jan_duplicates(root / "raw").values())
        for url in urls:
            if filename.startswith("exa_"):
                assert url in (root / "raw" / filename).read_text()
            rows.append(
                {
                    "document": filename,
                    "source_url": url,
                    "access": "indexed_text" if filename.startswith("exa_") else "direct_csv",
                    "capture_utc": src.retrieved_utc,
                    "response_sha256": src.sha256,
                }
            )
    pd.DataFrame(rows).to_csv(path, index=False)


def audit(root):
    raw = pd.read_csv(root / "sources.csv")
    for row in raw.itertuples():
        assert sha(root / row.path) == row.sha256, row.path
    assert raw.path.is_unique
    one, two = rebuild(root), rebuild(root)
    assert one == two
    assert all(sha(root / key) == digest for key, digest in one.items())
    print(
        f"{len(raw)} raw input checksums, {len(one)} byte-identical output tables, two clean replays"
    )
    snapshots = pd.read_csv(root / "raw" / "cli_vintage.csv", dtype={"EDITION": str})
    snapshots["month"] = pd.PeriodIndex(snapshots.TIME_PERIOD, freq="M")
    report = []
    for name in ["growth_us", "growth_oecd", "inflation", "fed"]:
        frame = pd.read_csv(
            root / (name + ".csv"), parse_dates=["reference", "release", "available_utc"]
        )
        times = frame.available_utc
        assert times.is_monotonic_increasing and times.is_unique
        assert times.max() <= CUTOFF
        assert (frame.release >= frame.reference).all()
        assert (times.dt.tz_localize(None) >= frame.release).all()
        if name.startswith("growth"):
            area = "USA" if name.endswith("_us") else "OECD"
            history = snapshots[snapshots.REF_AREA == area].copy()
            vintages = history.pivot(index="EDITION", columns="month", values="OBS_VALUE")
            newest = history.groupby("EDITION").month.max().drop_duplicates(keep="first")
            for event in frame.itertuples():
                month = event.reference.to_period("M")
                edition = event.edition.replace("-", "")
                assert newest.loc[edition] == month
                assert event.available_utc.date() > (month + 1).end_time.date()
                assert event.available_utc.date() > pd.Period(event.edition).end_time.date()
                levels = vintages.loc[edition, month - 3 : month]
                assert len(levels) == 4 and not levels.isna().any()
                assert abs(levels.iloc[-1] - levels.iloc[0] - event.value) < 1e-10
        elif name == "inflation":
            # A missing year-on-year comparison must not advance to a different
            # calendar month, even if observations form a dense irregular list.
            months = frame.reference.dt.to_period("M")
            seen = set(months)
            missing = [
                m for m in pd.period_range(months.min(), months.max(), freq="M") if m not in seen
            ]
            invalid = months.map(
                lambda month, gaps=missing: any(month - lag in gaps for lag in [6, 12, 18])
            )
            assert frame.value.isna().equals(invalid)
            clock = times.dt.tz_convert("America/New_York")
            assert (clock.dt.date == frame.release.dt.date).all()
            assert (
                clock[~frame.status.str.contains("correction")].dt.strftime("%H:%M") == "08:30"
            ).all()
            print("Missing CPI reference month(s)", *[str(m) for m in missing])
            print("Missing CPI changes", *[str(m) for m in months[invalid]])
        else:
            assert (times.dt.tz_convert("America/New_York").dt.date == frame.release.dt.date).all()
            assert (frame.rate.diff().dropna() == frame.value.iloc[1:]).all()
            assert (frame.effective_date.notna() == frame.value.ne(0)).all()
            delay = (pd.to_datetime(frame.effective_date) - frame.release).dt.days.dropna()
            assert delay.isin([0, 1]).all()
            print("Effective dates by days after announcement", delay.value_counts().to_dict())
        report.append(
            {
                "series": name,
                "events": len(frame),
                "missing": frame.value.isna().sum(),
                "exact_ties": frame.value.eq(0).sum(),
                "first_available": times.min(),
                "last_available": times.max(),
                "largest_gap_days": times.diff().dt.days.max(),
                "sha256": one[name + ".csv"],
            }
        )
    print(pd.DataFrame(report).drop(columns="sha256").to_string(index=False))
    pd.DataFrame(report).to_csv(root / "timing_summary.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    audit(args.root)
    if args.evidence:
        evidence(args.root, args.evidence)
