"""Reproduce the A55 sovereign comparison using private, date-keyed percent observations.

From the repository root:
  PYTHONPATH=. python tests/technicals/a55_yield_reference.py --private /private/tmp/a55-yields --collect

Omit --collect once the original private inputs are present. Releases expose
dates, errors and counts only. The original nine instruments and an extra random
instrument are chosen before sampling dates. A price never influences selection.
"""

import argparse
import json
import random
from datetime import date
from pathlib import Path

import numpy as np

from hybrid import market_sources
from technicals import treasury_note, yield_feed
from technicals.chart_archive import atomic_bytes, private_dir

SEED = 20261206
START = date(2024, 12, 5)
END = date(2026, 12, 4)
ASSETS = ("AU10Y", "DE10Y", "DE2Y", "JP10Y", "UK10Y", "US10Y", "US2Y", "US30Y", "US5Y")


def collect(folder):
    archive = private_dir(folder / "raw" / "yields")
    for symbol in ASSETS:
        instrument = yield_feed.BONDS[symbol][0]
        rows = yield_feed._load_window(
            archive, symbol, instrument, START, END, "refresh"
        )
        native = {r["rowDateTimestamp"][:10]: float(r["last_closeRaw"]) for r in rows}
        if len(native) != len(rows):
            raise ValueError(f"Duplicate A51 observation for {symbol}")
        official, _ = market_sources.candidates(symbol, START, END)[0]()
        for label, values in (("investing", native), ("official", official)):
            filtered = {
                d: v
                for d, v in values.items()
                if START.isoformat() <= d <= END.isoformat()
            }
            if not filtered:
                raise ValueError(f"Missing {label} overlap for {symbol}")
            atomic_bytes(
                folder / f"{label}-{symbol}.json",
                json.dumps(filtered, allow_nan=False).encode(),
            )


def compare(folder):
    rng = random.Random(SEED)
    seen = set()
    sample = []
    summaries = {}
    for symbol in (*ASSETS, rng.choice(ASSETS)):
        native = json.loads((folder / f"investing-{symbol}.json").read_bytes())
        official = json.loads((folder / f"official-{symbol}.json").read_bytes())
        overlap = native.keys() & official.keys()
        day = rng.choice(sorted(overlap - seen))
        seen.add(day)
        error = abs(native[day] - official[day]) * 100
        final_error = error
        if symbol == "US5Y":
            # Test actual issued security on exactly the frozen par-candidate date.
            # Never replace an unavailable EOD quote with a different price field.
            quoted = date.fromisoformat(day)
            note, _ = treasury_note.observed(folder, quoted, quoted)
            final_error = abs(native[day] - note[day]) * 100 if day in note else None
        sample.append(
            {
                "symbol": symbol,
                "date": day,
                "original_abs_bp": round(error, 6),
                "final_candidate_abs_bp": round(final_error, 6)
                if final_error is not None
                else None,
                "original_within_1bp": error <= 1,
                "final_candidate_within_1bp": final_error is not None
                and final_error <= 1,
            }
        )
        gaps = np.asarray([abs(native[d] - official[d]) * 100 for d in overlap])
        summaries[symbol] = {
            "original_candidate_latest": max(official),
            "n": len(gaps),
            "original_candidate_median_abs_bp": round(float(np.median(gaps)), 4),
            "original_candidate_p99_abs_bp": round(float(np.quantile(gaps, 0.99)), 4),
        }
    result = {
        "preselected_dates": sample,
        "all_original_overlaps": summaries,
        "original_within_1bp": sum(row["original_within_1bp"] for row in sample),
        "final_candidates_within_1bp": sum(
            row["final_candidate_within_1bp"] for row in sample
        ),
        "sample_n": len(sample),
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument(
        "--collect",
        action="store_true",
        help="collect the frozen A51 and first-pass official inputs",
    )
    args = parser.parse_args()
    folder = private_dir(args.private)
    if args.collect:
        collect(folder)
    print(json.dumps(compare(folder), allow_nan=False, indent=2))
