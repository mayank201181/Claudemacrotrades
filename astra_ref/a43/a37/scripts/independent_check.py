"""Rebuild five prespecified audit cells from prices with scalar standard-library math.

No import from hps, no dependency on production numpy routines. Published results
are read only after each independent set of strikes, counts and intervals is built.
Run from any directory: python scripts/independent_check.py
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import statistics
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Anchor and candidate IDs are fixed before the output cells are read.
CASES = [
    ("EURUSD", "USDJPY", 5, "below", 2.0, 63),
    ("AUDUSD", "US10Y", 10, "below", 3.0, 21),
    ("SPX", "GOLD", 10, "below", 5.0, 21),
    ("US10Y", "EURUSD", 5, "above", 40.0, 63),
    ("USDINR", "AUDUSD", 5, "above", 2.0, 126),
]
RATE_IDS = {"US10Y"}
TOLERANCE = 2e-8


def years_before(day: date, count: int) -> date:
    try:
        return day.replace(year=day.year - count)
    except ValueError:
        return day.replace(year=day.year - count, day=28)


def load_prices(path: Path) -> dict[date, dict[str, float]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file)
        if not rows.fieldnames:
            raise ValueError(f"empty price panel: {path}")
        date_name = rows.fieldnames[0]
        wanted = {symbol for anchor, cand, *_ in CASES for symbol in (anchor, cand)}
        panel = {}
        for row in rows:
            d = date.fromisoformat(row[date_name][:10])
            values = {}
            for symbol in wanted:
                raw = row.get(symbol, "")
                if raw and math.isfinite(value := float(raw)):
                    values[symbol] = value
            if d in panel:
                raise ValueError(f"duplicate price date: {d}")
            panel[d] = values
    return panel


def test_hit(entry: float, expiry: float, direction: str, size: float, asset: str) -> bool:
    if not entry:
        return False
    if asset in RATE_IDS:
        change = expiry - entry
        boundary = size / 100.0
    else:
        change = (expiry - entry) / abs(entry) * 100.0
        boundary = size
    return change >= boundary if direction == "above" else change <= -boundary


def own_hr(series: list[float], tenor: int, direction: str, move: float, asset: str) -> float:
    pairs = zip(series, series[tenor:])
    return sum(test_hit(open_, close, direction, move, asset) for open_, close in pairs) / (len(series) - tenor)


def calibrate(series: list[float], tenor: int, target: float, asset: str) -> tuple[str, float]:
    above = own_hr(series, tenor, "above", 0.01, asset)
    below = own_hr(series, tenor, "below", 0.01, asset)
    direction = "above" if above >= below else "below"
    if max(above, below) <= target:
        return direction, 0.01

    lo, hi = 0.0, 200.0 if asset in RATE_IDS else 30.0
    for _ in range(20):
        candidate = (lo + hi) / 2.0
        hr = own_hr(series, tenor, direction, candidate, asset)
        if hr > target:
            lo = candidate
        else:
            hi = candidate
        if abs(hr - target) < 0.01:
            break
    return direction, math.floor(10 * (lo + hi) / 2 + 0.5) / 10


def intervals(events: list[tuple[int, int]], p: float, anchor_count: int, lag: int) -> dict[str, float]:
    # Delta-method influence at each original daily start, retaining zero-anchor days.
    n = len(events)
    z = statistics.NormalDist().inv_cdf(0.975)
    q = z * z / anchor_count
    center = (p + q / 2) / (1 + q)
    half = z / (1 + q) * math.sqrt((p * (1 - p) + q / 4) / anchor_count)
    anchor_probability = anchor_count / n
    influence = [a * (c - p) / anchor_probability for a, c in events]
    omega = sum(value * value for value in influence) / n
    for shift in range(1, min(lag, n - 1) + 1):
        cov = sum(influence[i] * influence[i - shift] for i in range(shift, n)) / n
        omega += 2 * (1 - shift / (lag + 1)) * cov
    hac_half = z * math.sqrt(max(0.0, omega) / n)
    return {
        "wilson_lo": max(0.0, center - half),
        "wilson_hi": min(1.0, center + half),
        "hac_lo": max(0.0, p - hac_half),
        "hac_hi": min(1.0, p + hac_half),
    }


def recompute(
    panel: dict[date, dict[str, float]], asof: date,
    case: tuple[str, str, int, str, float, int],
) -> dict[str, float | int | str]:
    anchor, candidate, years, anchor_dir, anchor_move, tenor = case
    dates = sorted(d for d in panel if years_before(asof, years) <= d <= asof)
    native = [panel[d][anchor] for d in dates if anchor in panel[d]]
    dates = [d for d in dates if anchor in panel[d] and candidate in panel[d]]
    target = own_hr(native, tenor, anchor_dir, anchor_move, anchor)
    cand_dir, strike = calibrate([panel[d][candidate] for d in dates], tenor, target, candidate)
    events = []
    recent = []
    for opening, maturity in zip(dates, dates[tenor:]):
        a, b = panel[opening][anchor], panel[maturity][anchor]
        x, y = panel[opening][candidate], panel[maturity][candidate]
        if 0 in (a, b, x, y):
            continue
        pair = (
            int(test_hit(a, b, anchor_dir, anchor_move, anchor)),
            int(test_hit(x, y, cand_dir, strike, candidate)),
        )
        events.append(pair)
        if opening >= years_before(asof, 1):
            recent.append(pair)
    n = len(events)
    anchor_count = sum(a for a, _ in events)
    both = sum(a * c for a, c in events)
    recent_anchors = sum(a for a, _ in recent)
    p = both / anchor_count
    recent_hr = sum(a * c for a, c in recent) / recent_anchors if recent_anchors else math.nan
    return dict(
        old_target=target, old_direction=1 if cand_dir == "above" else -1, old_move=strike, n_windows=n, anchor_hits=anchor_count,
        both_hits=both, old_hr=p, old_ind_hr=sum(c for _, c in events) / n,
        old_joint_hr=both / n, recent_n=len(recent), recent_anchor_hits=recent_anchors,
        recent_hr=recent_hr, divergence_pp=100 * ((recent_hr if recent_anchors else 0) - p),
        **intervals(events, p, anchor_count, tenor - 1),
    )


def main(root: Path) -> int:
    audit_config = json.loads((root / "audit_config.json").read_text())
    asof = date.fromisoformat(str(audit_config["asof"])[:10])
    path = root / "data/prices.csv"
    if not path.exists():
        path = path.with_suffix(".csv.gz")
    panel = load_prices(path)
    calculated = {case[:3]: recompute(panel, asof, case) for case in CASES}
    with (root / "audit_cells.csv").open(newline="") as f:
        published = {
            (r["anchor"], r["candidate"], int(r["years"])): r for r in csv.DictReader(f)
        }
    output = []
    for (anchor, candidate, years), metrics in calculated.items():
        source = published.get((anchor, candidate, years), {})
        for name, actual in metrics.items():
            expected = source.get(name, "")
            if isinstance(actual, str):
                ok = expected == actual
                difference = ""
            else:
                if not math.isfinite(actual) and not expected:
                    difference = 0.0  # Match a genuinely undefined statistic on both sides.
                else:
                    difference = abs(float(expected) - actual) if expected else math.inf
                ok = difference <= TOLERANCE
            output.append(dict(
                anchor=anchor, candidate=candidate, years=years, metric=name,
                audit_value=expected, independent_value=actual, abs_error=difference,
                tolerance=TOLERANCE if not isinstance(actual, str) else "exact",
                status="PASS" if ok else "FAIL",
            ))
    with (root / "independent_checks.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    failures = [r for r in output if r["status"] == "FAIL"]
    for failure in failures:
        print(failure)
    print(f"{len(CASES)} independent audit cells; {len(output) - len(failures)}/{len(output)} matched fields")
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    raise SystemExit(main(parser.parse_args().root))
