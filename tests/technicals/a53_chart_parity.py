"""Compare an exported private study archive with its exact dated A51 publication.

PYTHONPATH=. python tests/technicals/a53_chart_parity.py --release /private/chart-export \
    --public /private/matching-public-output

Reports contain identifiers, dates, counts and errors only. Each of the same ten
random assets (5 D / 5 W) contributes a published reading and an independently
sampled historical A51 prefix per study. All of the prefix's events and its
terminal chart component levels are checked as well.
"""
import argparse
import gzip
import hashlib
import json
import math
import random
from pathlib import Path

import numpy as np
import pandas as pd

from technicals.chart_studies import LINES
from technicals.indicators import evaluate, latest

SEED = 20261205
ATOL = 1e-6


def read(path):
    return json.loads(path.read_bytes())


def verified_gzip(path, sha):
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != sha:
        raise ValueError(f"Private archive integrity check failed for {path.name}")
    return json.loads(gzip.decompress(body))


def check_number(value, expected, label):
    if value is None and (expected is None or not math.isfinite(expected)):
        return 0.0
    if value is None or expected is None or not math.isfinite(value) or not math.isfinite(expected):
        raise AssertionError(f"Availability mismatch: {label}")
    error = abs(value - expected)
    if error > ATOL:
        raise AssertionError(f"Difference exceeds {ATOL}: {label} ({error})")
    return error


def frame_history(release, manifest, symbol, tf):
    shard = verified_gzip(release / (symbol + ".json.gz"), manifest["assets"][symbol])
    assert shard["asset"] == symbol
    bars = pd.DataFrame(shard["bars"][tf], columns=["date", "open", "high", "low", "close"]).set_index("date")
    bars.index = pd.to_datetime(bars.index)
    # Base eligibility solely on observed OHLC and count. The last bar is reserved
    # for the direct published-cell check, and each past draw has a full warm-up.
    complete = bars.notna().all(axis=1).rolling(253).sum().eq(253).to_numpy()
    return shard, bars, np.flatnonzero(complete[:-1]).tolist()


def sample_frames(index, cards, rng, release, manifest):
    # No chart study values are read when selecting eligible asset-date pairs.
    used = set()
    sample = []
    for tf, key, status in (("W", "weekly", "weeklyStatus"), ("D", "daily", "status")):
        candidates = sorted(
            a["id"] for a in index["assets"]
            if a["id"] not in used and a[status] == "fresh" and a[key] and a["barType"] == "ohlc"
            and all(v[tf][0] is not None for v in cards[a["id"]]["rows"].values())
        )
        selected = set()
        while len(selected) < 5:
            needed = 5 - len(selected)
            if len(candidates) < needed:
                raise ValueError(f"Fewer than five fresh {tf} assets have sufficient native history")
            for symbol in rng.sample(candidates, needed):
                candidates.remove(symbol)
                shard, bars, positions = frame_history(release, manifest, symbol, tf)
                if positions:
                    selected.add(symbol)
                    sample.append((symbol, tf, shard, bars, positions))
        used.update(selected)
    return sample


def check_public(cell, tape, spec, pos, label):
    flags, ages = cell[2], cell[3]
    expected = set(flags)
    actual = {k for k, indices in tape["events"].items() if pos in indices}
    assert actual == expected, f"Published event mismatch: {label}"
    for key, expected_age in zip(spec["flags"], ages, strict=True):
        indices = tape["events"][key]
        age = pos - indices[-1] if indices else None
        assert age == expected_age, f"Published event age mismatch: {label} {key}"
    return check_number(tape["reading"][pos], cell[0], label)


def chart_component(components, study, line):
    if study in ("donchian20", "donchian55"):
        return components[("hi" if line == "upper" else "lo") + study[8:]].iloc[-2]
    if study == "keltner":
        side = {"keltner_lower": -1, "ema20": 0, "keltner_upper": 1}[line]
        return components["ema20"].iloc[-1] + side * 2 * components["atr10"].iloc[-1]
    return components[line].iloc[-1]


def check_archive(public, archive):
    index = read(public / "indicators.json")
    build = index["build_id"]
    release = archive / build
    manifest = read(release / "manifest.json")
    if (manifest["build"], manifest["snapshot"]) != (build, index["snapshot_utc"]):
        raise ValueError("Public and private builds differ")
    metadata = {a["id"]: a for a in index["assets"]}
    specs = {s["id"]: s for s in index["studies"]}
    if specs.keys() != LINES.keys() or len(specs) != len(index["studies"]):
        raise ValueError("Unexpected chart study catalogue")
    cards = {symbol: read(public / "indicator-assets" / (symbol + ".json")) for symbol in metadata}
    rng = random.Random(SEED)
    draws = []
    report = {sid: dict(published=0, historical=0, numeric_historical=0, flags=0, components=0,
                        max_published_error=0.0, max_historical_error=0.0, max_component_error=0.0)
              for sid in specs}
    for symbol, tf, shard, bars, positions in sample_frames(index, cards, rng, release, manifest):
        assert cards[symbol]["build_id"] == build
        parts = shard["studyParts"][tf]
        assert set(parts) == set(specs)
        studies = {}
        for fingerprint in set(parts.values()):
            part = verified_gzip(release / "parts" / (fingerprint + ".gz"), fingerprint)
            assert part["asset"] == symbol and part["frame"] == tf
            for sid, tape in part["studies"].items():
                assert parts[sid] == fingerprint
                studies[sid] = tape
        if studies.keys() != specs.keys():
            raise ValueError(f"Decoded studies differ from declaration for {symbol} {tf}")
        for sid, tape in studies.items():
            if set(tape["lines"]) != set(LINES[sid]) or set(tape["events"]) != set(specs[sid]["flags"]):
                raise ValueError(f"Decoded lines or events differ for {symbol} {tf} {sid}")
        asof = metadata[symbol]["daily" if tf == "D" else "weekly"]
        assert bars.index[-1].date().isoformat() == asof
        pos = rng.choice(positions)
        prefix = bars.iloc[:pos + 1]
        historical = latest(prefix, tf)
        components, tapes = evaluate(prefix, tf)
        date = prefix.index[-1].date().isoformat()
        draws.append({"asset": symbol, "frame": tf, "published_date": asof, "historical_date": date})
        for sid, tape in studies.items():
            label = f"{symbol} {tf} {sid}"
            row = report[sid]
            error = check_public(cards[symbol]["rows"][sid][tf], tape, specs[sid], len(bars) - 1, label)
            row["max_published_error"] = max(row["max_published_error"], error)
            row["published"] += 1
            assert len(tape["reading"]) == len(bars)
            reading = historical[sid]["reading"]
            error = check_number(tape["reading"][pos], reading, label + " " + date)
            row["max_historical_error"] = max(row["max_historical_error"], error)
            row["historical"] += 1
            row["numeric_historical"] += int(reading is not None)
            for key, indices in tape["events"].items():
                expected = np.flatnonzero(tapes[sid].flags[key]).tolist()
                assert [i for i in indices if i <= pos] == expected, f"Historical marker mismatch: {label} {key}"
                row["flags"] += len(expected)
            for line, values in tape["lines"].items():
                assert len(values) == len(bars)
                error = check_number(values[pos], chart_component(components, sid, line), f"{label} {line}")
                row["components"] += 1
                row["max_component_error"] = max(row["max_component_error"], error)
    if len(draws) != 10 or any(r["historical"] != 10 or r["published"] != 10 for r in report.values()):
        raise ValueError("Expected ten published and historical comparisons for each study")
    return {"build": build, "seed": SEED, "draws": draws, "studies": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", required=True, type=Path)
    parser.add_argument("--release", required=True, type=Path, help="Private chart-export root containing the build directory")
    args = parser.parse_args()
    print(json.dumps(check_archive(args.public, args.release), indent=2))
