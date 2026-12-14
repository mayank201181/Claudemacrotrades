"""Verify archived FX sessions directly against hourly payloads, without analytics.

Run after fx.py. Use --compare PATH to compare with an independent raw replay.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
import gzip
import hashlib
import json
from pathlib import Path
import random
import sys
from zoneinfo import ZoneInfo

import pandas as pd

NY = ZoneInfo("America/New_York")
SEED = 20261214
COLUMNS = ["open", "high", "low", "close"]


def raw_sample(root, asset, source, wanted):
    seen = {}
    if source.startswith("Dukascopy"):
        for page in sorted((root / "raw" / "duka" / asset).glob("*.json.gz")):
            rows = json.loads(gzip.decompress(page.read_bytes()).strip()[4:-2])
            for stamp, op, hi, lo, cl, volume in rows or []:
                if volume > 0 and stamp // 1000 in wanted:
                    assert stamp % 3600000 == 0
                    seen[stamp // 1000] = [op, hi, lo, cl]
    else:
        assert "60m" in source
        for page in sorted((root / "raw" / "yahoo_hour" / asset).glob("*.json.gz")):
            rows = json.loads(gzip.decompress(page.read_bytes()))["chart"]["result"][0]
            quote = rows["indicators"]["quote"][0]
            for i, stamp in enumerate(rows["timestamp"]):
                if stamp in wanted:
                    seen[stamp] = [quote[col][i] for col in COLUMNS]
    return seen


def diagnose(root, out):
    """Early checks on completed downloads only, outside the production path."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from research.c01 import fx
    if out.resolve() == root.resolve():
        raise ValueError("Diagnostic output requires a separate --out directory")
    prior = pd.read_csv(fx.LEDGER).set_index("asset")
    selected, ledger = [], []
    for s in fx.PAIRS:
        if all((root / "raw" / "status" / provider / (s + ".json")).exists()
               for provider in ["chart", "yahoo"]):
            selected.append(s)
            ledger.append(fx.construct(root, out, s, prior)[0])
    fx.data.atomic_csv(pd.DataFrame(ledger), out / "coverage.csv")
    return selected


def audit(root, out, compare=None, selected=None):
    rng = random.Random(SEED)
    frame = pd.read_csv(out / "coverage.csv")
    if selected is None:
        assert frame.asset.is_unique and len(frame) == 48
    else:
        frame = frame[frame.asset.isin(selected)]
    result, gaps = [], []
    for a in frame.itertuples():
        filename = "bars/" + a.asset + ".csv"
        bars = pd.read_csv(out / filename, index_col=0, float_precision="round_trip")
        assert len(bars) == a.rows and bars.index.is_monotonic_increasing
        for left, right in zip(bars.index, bars.index[1:]):
            delta = (date.fromisoformat(right) - date.fromisoformat(left)).days
            if delta > 7:
                gaps.append((a.asset, left, right, delta))
        sample = rng.sample(bars.index.tolist(), k=min(25, len(bars)))
        hours = {}
        for label in sample:
            day = date.fromisoformat(label)
            end = datetime(day.year, day.month, day.day, 17, tzinfo=NY)
            start = end - timedelta(days=1)
            times = list(range(int(start.timestamp()), int(end.timestamp()), 3600))
            assert len(times) == 24 and day.weekday() < 5
            hours[label] = times
        raw = raw_sample(root, a.asset, a.source, {t for h in hours.values() for t in h}) if hours else {}
        for label, times in hours.items():
            values = [raw[t] for t in times]
            assert all(v > 0 for bar in values for v in bar)
            op = values[0][0]
            hi = max(bar[1] for bar in values)
            lo = min(bar[2] for bar in values)
            cl = values[-1][-1]
            assert bars.loc[label, COLUMNS].tolist() == [op, hi, lo, cl], (a.asset, label)
        result.append(dict(asset=a.asset, audited_bars=len(sample),
                           sha256=hashlib.sha256((out / filename).read_bytes()).hexdigest(),
                           gap_days_max=a.max_gap_days, rows=a.rows,
                           a49_count_delta=a.delta_to_a49_at_a49_end))
        if compare:
            assert (out / filename).read_bytes() == (compare / filename).read_bytes(), filename
    if compare:
        for f in ("coverage.csv", "sources.csv", "cleaning_log.csv"):
            assert (out / f).read_bytes() == (compare / f).read_bytes(), f
    report = pd.DataFrame(result)
    pd.DataFrame(gaps, columns=["asset", "left", "right", "days"]).to_csv(
        out / "fx_gaps.csv", index=False)
    report.to_csv(out / "fx_audit.csv", index=False)
    print(report.drop(columns="sha256").to_string(index=False))
    print("Observed sessions:", report.rows.sum(), "Raw reconstructions:", report.audited_bars.sum())
    print("Clean files compared byte-for-byte:", bool(compare))


def notes(out, path, gap_source):
    """Publish counts only. Leave the source archives and prices outside Git."""
    ledger = pd.read_csv(out / "coverage.csv")
    gaps = pd.read_csv(out / "fx_gaps.csv")
    audit_log = pd.read_csv(out / "fx_audit.csv")
    cached = pd.read_csv(gap_source / "fx_gap_cached.csv")
    tested = pd.read_csv(gap_source / "fx_gap_source_check.csv")
    assert ledger.asset.nunique() == 48
    assert int(ledger.gaps_gt_7d.sum()) == len(gaps)
    assert len(audit_log) == len(ledger)
    current = ledger.status.eq("fresh")
    duka = ledger.source.fillna("").str.startswith("Dukascopy")
    yahoo = ledger.source.fillna("").str.startswith("Yahoo")
    counts = ledger.delta_to_a49_at_a49_end.eq(0)
    cleaning = pd.read_csv(out / "cleaning_log.csv")
    excluded = cleaning[cleaning.action.eq("quarantine")]
    missing_overlap = ledger.loc[duka & ledger.duka_yahoo_overlap_hours.lt(20), "asset"].tolist()
    lines = [
        "# FX source audit",
        "",
        f"{int(ledger.rows.sum()):,} completed sessions across {int(ledger.rows.gt(0).sum())} of "
        f"{len(ledger)} requested pairs. {int(current.sum())} reach the expected "
        f"{ledger.expected.iloc[0]} New York cut. Dukascopy BID hourly charts supply "
        f"{int(duka.sum())} pairs. Yahoo hourly supplies {', '.join(ledger.loc[yahoo, 'asset'])}.",
        "",
        "## Construction",
        "",
        "* The universe comes from `technicals.feeds.assets()`. The 45 G10 pairs preserve the "
        "Hybrid quote convention. Add USD/CNH, USD/KRW and USD/SGD.",
        "* `fx_fetch.py` uses the A49 chart request and public Hybrid transport. "
        "Each response has a URL, retrieval time and SHA-256 for both the payload and its "
        "private gzip copy. `fx.py` validates the bytes and applies the Hybrid quote guard "
        "to all Dukascopy hours in time order. Only positive-volume BID hours qualify.",
        "* Yahoo 60-minute bars provide an identity check and possible whole-series fallback. "
        "Use a maximum of 730 days. As in A49, reject the native feed if the median absolute "
        "same-hour relative discrepancy exceeds 1% across at least 20 observations. If the "
        "native path ends more than a week early, use the fallback only if it has a newer "
        "complete session. Disable the dashboard's quiet-hour fill.",
        "* `technicals.data.ny_daily` requires every aligned UTC hour in the local 17:00 "
        "to 17:00 window, including the first and final opening stamps. A Monday starts on "
        "Sunday. Apply `technicals.data.clean(..., fx=True)` to completed sessions only. "
        "The data files contain only observed rolls. The study segments each tape at gaps "
        "strictly longer than seven calendar days.",
        "",
        "## Verification and gaps",
        "",
        f"* {int(counts.sum())} of {len(ledger)} counts match the A49 coverage ledger at its own "
        "per-series endpoint. A matching count alone does not establish identical quotes. "
        "The current Hybrid guard quarantines some extreme hours. Yahoo's rolling window can "
        "also move the available start date.",
        f"* `fx_check.py` reconstructed {int(audit_log.audited_bars.sum()):,} sampled sessions "
        "directly from the raw hours using Python zoneinfo, up to 25 per pair with seed "
        f"{SEED}. All four OHLC fields agreed exactly. The replay produced byte-identical "
        "session files, cleaning log, source receipts and coverage ledger.",
        f"* {len(gaps)} interruptions exceed seven calendar days across {gaps.asset.nunique()} "
        "pairs. The table counts elapsed calendar days between accepted session labels. The "
        "last column gives the number of accepted bars in the longest uninterrupted segment.",
    ]
    if missing_overlap:
        lines.append("* The Yahoo hourly overlap check was unavailable for "
                     + ", ".join(missing_overlap) + ". See the coverage ledger for source errors.")
    lines.extend(["", "## Tail exclusions and differences from A49", "",
                  "The guard can remove genuine extreme observations. A missing roll can shift "
                  "entry or expiry to the next accepted bar, and a close-based stop cannot "
                  "observe the missing session. This limits inference about tails. The table "
                  "shows quarantine dates from the cleaning log and count differences from "
                  "the A49 snapshot. The columns need not match because a quarantined hour "
                  "can belong to an already incomplete session.",
                  "", "| Pair | Count change at A49 end | Quarantined sessions | Reason and date span |",
                  "|---|---:|---:|---|"])
    for row in ledger[~counts | ledger.quarantine.gt(0)].itertuples():
        marks = excluded[excluded.asset == row.asset]
        reason = "Yahoo 730-day window" if row.source.startswith("Yahoo") else ""
        if len(marks):
            reason = ", ".join(sorted(marks.reason.str.removeprefix("duka_guard_").unique()))
            reason += " " + marks.date.min()
            if len(marks) > 1:
                reason += " to " + marks.date.max()
        lines.append(f"| {row.asset} | {row.delta_to_a49_at_a49_end:+d} | "
                     f"{row.quarantine} | {reason} |")
    lines.extend(["", "## Gaps by pair"])
    lines.extend(["", "| Pair | Gaps >7 days | Largest gap (days) | Longest segment (bars) |",
                  "|---|---:|---:|---:|"])
    for row in ledger[ledger.gaps_gt_7d > 0].itertuples():
        lines.append(f"| {row.asset} | {row.gaps_gt_7d} | {int(row.max_gap_days)} | "
                     f"{row.longest_segment} |")
    lines.extend(["", "## Known undercoverage", "",
                  f"A separate diagnostic sampled the midpoint month of {len(tested)} gaps over "
                  "90 days in the first completed download batch. The vendor's binary BID "
                  "archive can contain records absent from its chart. The diagnostic counts "
                  "hours with positive volume. It does not replace or splice observations. "
                  "The backtest retains the A49 chart convention throughout.",
                  "",
                  "| Pair | Archive month | Result |", "|---|---|---|"])
    for row in tested.itertuples():
        result = row.status.replace("HTTPError HTTP Error ", "HTTP ").replace(": ", " ")
        match = cached[(cached.asset == row.asset) & (cached.month == row.month)]
        if len(match):
            item = match.iloc[0]
            result = (f"{int(item.hours_with_volume)} hours with volume, "
                      f"{int(item.complete_rolls)} complete 24-hour weekday windows")
        lines.append(f"| {row.asset} | [{row.month}]({row.url}) | {result} |")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--diagnose", action="store_true")
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--gap-source", type=Path)
    args = parser.parse_args()
    out = args.out or args.root
    selected = diagnose(args.root, out) if args.diagnose else None
    audit(args.root, out, args.compare, selected)
    if args.notes:
        if not (args.compare and args.gap_source) or selected is not None:
            parser.error("--notes requires a full replay comparison and --gap-source")
        notes(out, args.notes, args.gap_source)
