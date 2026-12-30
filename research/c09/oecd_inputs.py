"""Restore only the OECD part of the C08 publication panel, outside Git.

Requires C08 in the local Git object database. Run as a separate process with
--work <private directory> --fetch, or --replay for the retained captures.
The input ledger chooses rows from the original OECD edition and revised
readers. CLI is amplitude-adjusted, IP is percentage growth over the exact
year-ago observation on the same basis. IP_USA lives in realtime_inputs.py.
The quarterly IP series stay quarterly. No publication date is inferred here.

oecd_sources.csv has one row per original SDMX file. The subset digest hashes
its retained rows in private panel order, including the series,date,available,
value,eligible header and LF terminators, at C08's twelve significant digits.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
C08 = "8846f188b0bd13b90871bacee41f002330182bb3"
CLOCK = ["series", "date", "available", "vintage", "clock", "eligible", "source"]
OUT = ["series", "date", "available", "value", "eligible"]


def stage(work):
    if REPO in (work, *work.parents) or not __debug__:
        raise ValueError("Use a private work directory and enable Python assertions")
    root = work / "oecd/c08"
    root.mkdir(parents=True, exist_ok=True)
    for name in ("macro_fetch.py", "macro_data.py", "macro_sources.csv", "macro_dates.csv.gz"):
        data = subprocess.check_output(["git", "show", f"{C08}:research/c08/{name}"], cwd=REPO)
        path = root / name
        if not path.exists():
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"Wrong C08 input {name}")
    sys.path.insert(0, str(root))
    import macro_fetch as fetch
    import macro_data as macro
    if macro.ROOT != root or fetch.ROOT != root:
        raise RuntimeError("Run oecd_inputs.py in its own process")
    fetch.CACHE = macro.CACHE = work / "oecd/raw"
    return fetch, macro


def capture(fetch, online):
    targets = [(k, url) for k, url in fetch.urls() if url.startswith(fetch.OECD)]
    reference = pd.read_csv(fetch.ROOT / "macro_sources.csv")
    reference = reference[reference.source.str.startswith(fetch.OECD)].reset_index(drop=True)
    if targets != list(zip(reference.file, reference.source)) or len(targets) != 32:
        raise ValueError("Changed SDMX archive list")
    # Run C08's serial, throttled downloader strictly on OECD endpoints.
    fetch.urls = lambda: iter(targets)
    if online:
        fetch.download()
    if {p.name for p in fetch.CACHE.glob("revision_*")} != {k for k, _ in targets if k.startswith("revision_")}:
        raise ValueError("Incomplete or unexpected set of edition files")
    actual = pd.DataFrame(fetch.receipts())
    pd.testing.assert_frame_equal(actual, reference)
    return actual


def restore(m, oecd):
    ledger = pd.read_csv(m.ROOT / "macro_dates.csv.gz", usecols=CLOCK, parse_dates=["date", "available"])
    keep = ledger.source.str.startswith(oecd) & ledger.series.ne("IP_USA")
    ledger = ledger.loc[keep, CLOCK].sort_values(["series", "date"]).reset_index(drop=True)
    candidates = pd.concat([m.revisions(), m.long_history()], ignore_index=True)
    # Match the exact source (including membership and edition), publication,
    # vintage and clock. This also preserves the revised tails and archive gaps.
    x = ledger.merge(candidates[CLOCK + ["value", "freq"]], on=CLOCK, how="left", validate="one_to_one")
    if (x.duplicated(["series", "date"]).any() or not np.isfinite(x.value).all()
            or not x.date.le(x.available).all() or x.available.max() > m.CUT
            or not x.groupby("series").available.apply(lambda t: t.is_monotonic_increasing).all()
            or not x.eligible.eq(x.vintage.eq("first").astype(int)).all()):
        raise ValueError("Unverified OECD observation or publication clock")
    quarterly = x.freq.eq("Q")
    if (not x.date.dt.is_month_end.all() or not x.date[quarterly].dt.is_quarter_end.all()
            or set(x.series[quarterly]) != {"IP_AUS", "IP_CHE", "IP_NZL"}):
        raise ValueError("Changed quarterly support")
    edition = (x.available.dt.to_period("M") - 1).dt.year.astype(str)
    monthly_edition = "revision_" + edition
    x["file"] = np.where(quarterly, "revision_q", monthly_edition)
    for url, name in ((m.CLI, "oecdclih"), (m.IP, "oecdkh"), (m.IP_Q, "oecdkqh")):
        x.loc[x.source.eq(url), "file"] = name
    return x


def panel_bytes(x):
    return x[OUT].to_csv(index=False, float_format="%.12g", lineterminator="\n").encode()


def document(x, receipts):
    if set(x.file) != set(receipts.file):
        raise ValueError("Missing SDMX attribution")
    rows = []
    for record in receipts.itertuples(index=False):
        g = x[x.file.eq(record.file)]
        rows.append(dict(file=record.file, url=record.source, sha256=record.sha256,
                         frequency=g.freq.unique().item(), n=len(g), eligible=int(g.eligible.sum()),
                         first=g.date.min().date(), last=g.date.max().date(),
                         available_from=g.available.min().date(), available_to=g.available.max().date(),
                         subset_sha256=hashlib.sha256(panel_bytes(g)).hexdigest(),
                         series="|".join(sorted(g.series.unique()))))
    return pd.DataFrame(rows).to_csv(index=False, lineterminator="\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    fetch, macro = stage(work)
    receipts = capture(fetch, args.fetch)
    x = restore(macro, fetch.OECD)
    info = document(x, receipts)
    frozen = Path(__file__).with_name("oecd_sources.csv")
    if frozen.exists() and info != frozen.read_bytes():
        raise ValueError("OECD register differs from the frozen panel")
    (work / "oecd/oecd_sources.csv").write_bytes(info)
    target = work / "inputs/oecd.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".pending")
    temp.write_bytes(panel_bytes(x))
    temp.replace(target)
    print(f"Verified {len(receipts)} C08 files, {x.series.nunique()} series and {len(x)} publication clocks.")


if __name__ == "__main__":
    main()
