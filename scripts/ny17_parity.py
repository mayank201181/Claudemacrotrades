"""Check the private FX panel against Technicals daily bars. Emit counts and dates only."""
import argparse
import csv
import json
import math
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from hybrid.daily import completed_date
from hybrid import duka_guard
from hybrid.ny_fx import read_panel
from scripts.ny17_h10_check import compare_h10
from technicals import feeds
from vol.sources import fx_universe


FIELDS = ("open", "high", "low", "close")
# The archived 30 November Fed release covered the preceding Friday. Its
# publication predates the Wednesday snapshot. Later Fed releases cannot enter it.
REPLAY_TIME = datetime.fromisoformat("2026-12-02T07:45:00+08:00")
REPLAY_H10_THROUGH = "2026-11-27"


def ledger_days(symbol, *roots):
    """Sessions the private quarantine/verification ledger withdrew or replaced."""
    days = set()
    for root in roots:
        if root is None or not duka_guard.ledger(root, symbol).is_file():
            continue
        path = duka_guard.ledger(root, symbol)
        for row in json.loads(path.read_text()):
            if row.get("id") != symbol or row.get("action") not in duka_guard.ACTIONS:
                raise ValueError(f"{symbol} invalid private quarantine ledger")
            days.add(date.fromisoformat(row["date"]).isoformat())
    return frozenset(days)


def check_symbol(symbol, bars, native_csv, as_of, ledger=frozenset()):
    sources = Counter()
    for day, bar in bars.items():
        if date.fromisoformat(day).isoformat() != day or day > as_of or date.fromisoformat(day).weekday() > 4:
            raise ValueError(f"{symbol} invalid session date {day}")
        if bar.source != "h10-noon" and not bar.source.startswith("ny17-"):
            raise ValueError(f"{symbol} unrecognised price source on {day}")
        if not duka_guard.stored(symbol, day, bar[:4]):
            raise ValueError(f"{symbol} retained an impossible offshore observation")
        if not math.isfinite(bar.close) or bar.close <= 0:
            raise ValueError(f"{symbol} invalid close on {day}")
        if bar.source in ("h10-noon", "ny17-cross") and any(getattr(bar, f) is not None for f in FIELDS[:3]):
            raise ValueError(f"{symbol} has unobserved intraday data on {day}")
        sources[bar.source] += 1

    matched, quarantined = 0, 0
    if native_csv is not None and native_csv.is_file():
        with native_csv.open(newline="") as stream:
            for row in csv.DictReader(stream):
                day = row["date"][:10]
                if day > as_of or day < "2000-01-01":
                    continue
                # Only a demonstrably invalid legacy reference can be excluded
                # during rollout. Every other native observation stays exact.
                # The Hybrid reader withdraws or replaces every ledger-listed
                # session, not only impossible daily aggregates. Those days are
                # exempt only because the private ledger names them.
                if (day in ledger or
                        not duka_guard.stored(symbol, day, tuple(float(row[k]) for k in FIELDS))):
                    quarantined += 1
                    continue
                bar = bars.get(day)
                if bar is None or bar.source in ("h10-noon", "ny17-cross"):
                    raise ValueError(f"{symbol} lost a direct Technicals observation on {day}")
                for key in FIELDS:
                    actual = getattr(bar, key)
                    if actual is None or not math.isclose(actual, float(row[key]), rel_tol=0, abs_tol=1e-9):
                        raise ValueError(f"{symbol} {key} differs from Technicals on {day}")
                matched += 1

    # This tests the session clock and the publication cutoff using the currently
    # available hourly history. Vendor revisions after that morning are possible.
    session = completed_date(REPLAY_TIME)
    last = max((day for day, bar in bars.items() if day <= session
                and (bar.source != "h10-noon" or day <= REPLAY_H10_THROUGH)), default=None)
    return {
        "symbol": symbol,
        "rows": len(bars),
        "native_rows_matched": matched,
        "native_quarantined": quarantined,
        "source_counts": dict(sorted(sources.items())),
        "replay_last": last,
        "replay_source": bars[last].source if last is not None else None,
    }


def verify(technicals, cache, reference_kind="restored"):
    manifest = json.loads((cache / "ny17" / "manifest.json").read_bytes())
    as_of = manifest["as_of"]
    date.fromisoformat(as_of)
    native = {s for s, (group, _) in feeds.assets().items() if group.startswith("FX")}
    gaps = json.loads((cache / "ny17_checks.json").read_bytes())
    rows = []
    for symbol in sorted(fx_universe()):
        csv_path = technicals / "bars" / f"{symbol}.csv" if symbol in native else None
        row = check_symbol(symbol, read_panel(cache, symbol), csv_path, as_of,
                           ledger_days(symbol, cache, technicals))
        gap = gaps[symbol]
        n = gap["matched"]
        if type(n) is not int or not 0 <= n <= row["rows"]:
            raise ValueError(f"{symbol} invalid count for the H.10 comparison")
        for field in ("median_abs_bp", "p99_abs_bp"):
            value = gap[field]
            if value is None and n == 0:
                continue
            if not n or type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{symbol} invalid H.10 gap statistic")
        row["h10_comparison"] = {key: gap[key] for key in ("matched", "median_abs_bp", "p99_abs_bp")}
        rows.append(row)
    matched = sum(row["native_rows_matched"] for row in rows)
    if matched == 0:
        raise ValueError("Could not verify any native Technicals OHLC observations")
    return {
        "as_of": as_of,
        "reference_kind": reference_kind,
        "replay_as_of": REPLAY_TIME.isoformat(),
        "replay_session": completed_date(REPLAY_TIME),
        "replay_h10_through": REPLAY_H10_THROUGH,
        "h10_two_year": compare_h10(cache, as_of),
        "native_rows_matched": matched,
        "native_quarantined": sum(row["native_quarantined"] for row in rows),
        "native_pairs_matched": sum(row["native_rows_matched"] > 0 for row in rows),
        "pairs": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--technicals", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference-kind", choices=("restored", "acquired"), default="restored")
    args = parser.parse_args()
    report = verify(args.technicals, args.cache, args.reference_kind)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(f"Verified {report['native_rows_matched']} native bars across {report['native_pairs_matched']} FX pairs")
