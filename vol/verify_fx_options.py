"""Check the published aggregate and optionally reprice a public DTCC archive.

Run python -m vol.verify_fx_options [--live]. Emit counts and dates only.
No network writes, persistent downloads, credentials or private cache needed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, time, timezone
from pathlib import Path
import tempfile

from hybrid import dtcc_weekly
from scripts.deskpack.deskpack import get
from . import audit, dtcc, verify_dtcc


def compare(path, day, bars):
    """Compare 1M wing counts and signed solutions against the separate A45 reader."""
    if path.name != dtcc.raw_name(str(day)):
        raise ValueError("Unexpected archive name")
    reference = []
    verify_dtcc.from_report(path, {k: sorted(v.items()) for k, v in bars.items()}, wing_samples=reference)
    dtcc.configure()
    doc = dtcc.extract_day(path, str(day), dtcc.spot_lookup(bars))
    actual = [(pair, dte, bool(fwd), v, delta) for pair, trades in doc["wings"].items()
              for v, dte, _, fwd, delta in trades if pair in verify_dtcc.PAIRS and 20 <= dte <= 40]
    groups = defaultdict(lambda: ([], []))
    for i, sample in enumerate((actual, reference)):
        for pair, dte, fwd, v, delta in sample:
            groups[pair, dte, fwd, delta > 0][i].append((v, delta))
    if not groups:
        raise ValueError("No matched one-month wing coverage")
    for left, right in groups.values():
        if len(left) != len(right):
            raise ValueError("Wing counts differ by expiry, basis or side")
        for i, tolerance in ((0, .000005), (1, .00002)):
            a, b = (sorted(row[i] for row in sample) for sample in (left, right))
            if max(abs(x-y) for x, y in zip(a, b)) > tolerance:
                raise ValueError("Independent repricing differs")
    counts = Counter(row[-1] > 0 for row in actual)
    return dict(calls=counts[True], puts=counts[False])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", help="Check latest report using the public PPD or S3 archive")
    args = cli.parse_args()
    idx = get("vol-data/vol.json")
    audit.catalog(idx)
    sample = idx["brief"]["dtcc_compare"]
    day = date.fromisoformat(sample["report_date"])
    both = sum(all(asset.get("dtcc_samples", {}).get(key, {}).get("state") == "observed"
                   for key in ("5", "21")) for asset in idx["universe"])
    print(day, "UTC verified ATM cells", sample["observed"], "both weekly and monthly", both)
    if not args.live:
        return
    try:
        with tempfile.TemporaryDirectory() as root:
            path, provider = dtcc_weekly.fetch_report(day, Path(root))
            start = int(datetime.combine(day, time(), timezone.utc).timestamp())
            routes = dtcc.configure()
            bars = dict(dtcc_weekly.get_bars((pair, routes[pair]), start-86400, start+86400)
                        for pair in verify_dtcc.PAIRS)
            counts = compare(path, day, bars)
            print(day, provider, "independent 1M wing check passed", counts)
    except (OSError, RuntimeError) as exc:
        raise SystemExit(f"Live replay unavailable ({type(exc).__name__})") from None


if __name__ == "__main__":
    main()
