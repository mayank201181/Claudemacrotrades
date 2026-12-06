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
            note, _ = treasury_note.observed(folder, quoted, quoted, tenor=5)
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


def eligible_report(folder, original, draw_only=False):
    """Six eligible markets once each and four without-replacement extra markets.

    Select ten different dates, none from the initial sample, using only the
    original overlap date keys. Then re-read the actual deployed fallback on
    each selected date. The ten slots stay fixed, including any missing quote.
    """
    symbols = [
        "AU10Y",
        "JP10Y",
        "US10Y",
        "US2Y",
        "US30Y",
        "US5Y",
    ]  # Frozen before the holdout.
    rng = random.Random("A55 eligible fallback holdout 20261206")
    initial = original["preselected_dates"]
    excluded_dates = {row["date"] for row in initial}
    held_out = []
    for symbol in symbols + rng.sample(symbols, 10 - len(symbols)):
        native = json.loads((folder / f"investing-{symbol}.json").read_bytes())
        official = json.loads((folder / f"official-{symbol}.json").read_bytes())
        dates = sorted((native.keys() & official.keys()) - excluded_dates)
        day = rng.choice(dates)
        excluded_dates.add(day)
        held_out.append({"symbol": symbol, "date": day})
    if draw_only:
        return {
            "eligible_original": [r for r in initial if r["symbol"] in symbols],
            "eligible_held_out": held_out,
        }
    verified = []
    eligible = [r for r in initial if r["symbol"] in symbols]
    for stage, slots in (("original", eligible), ("holdout", held_out)):
        for row in slots:
            symbol, day = row["symbol"], row["date"]
            q = date.fromisoformat(day)
            native = json.loads((folder / f"investing-{symbol}.json").read_bytes())
            # For long-past dates use the source's already downloaded official
            # historical archive. In particular MoF's recent file omits old dates.
            source = json.loads((folder / f"official-{symbol}.json").read_bytes())
            if symbol == "US5Y":
                source, _ = treasury_note.observed(folder, q, q, tenor=5)
            candidate_error = (
                abs(native[day] - source[day]) * 100 if day in source else None
            )
            row.update(
                candidate_abs_bp=round(candidate_error, 6)
                if candidate_error is not None
                else None,
                candidate_within_1bp=candidate_error is not None
                and candidate_error <= 1,
            )
            # This script reproduces the original #293 screen, which used
            # FedInvest issued-note closes for US5Y/10Y.
            if symbol in {"AU10Y", "US5Y", "US10Y", "US30Y"}:
                if symbol in {"US5Y", "US10Y"}:
                    published, meta = treasury_note.observed(folder, q, q, tenor=int(symbol[2:-1]))
                else:
                    published, meta = market_sources.candidates(symbol, q, q)[0]()
                error = (
                    abs(native[day] - published[day]) * 100
                    if day in published
                    else None
                )
                verified.append(
                    {
                        "stage": stage,
                        "symbol": symbol,
                        "date": day,
                        "provider": meta["provider"],
                        "absolute_bp": round(error, 6) if error is not None else None,
                        "within_1bp": error is not None and error <= 1,
                    }
                )
    if len({r["date"] for r in verified}) != len(verified):
        raise ValueError("Duplicate date in deployed source validation")
    return {
        "original_six_candidates": eligible,
        "original_six_heldout": held_out,
        "deployed_observations": verified,
        "deployed_within_1bp": sum(r["within_1bp"] for r in verified),
        "deployed_n": len(verified),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument(
        "--collect",
        action="store_true",
        help="collect the frozen A51 and first-pass official inputs",
    )
    parser.add_argument(
        "--eligible",
        action="store_true",
        help="check the sources eligible for production",
    )
    parser.add_argument(
        "--draw-only",
        action="store_true",
        help="print eligible sample dates before reading their quotes",
    )
    args = parser.parse_args()
    folder = private_dir(args.private)
    if args.collect:
        collect(folder)
    original = compare(folder)
    report = (
        eligible_report(folder, original, args.draw_only) if args.eligible else original
    )
    print(json.dumps(report, allow_nan=False, indent=2))
