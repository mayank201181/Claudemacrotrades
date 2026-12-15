"""Prove the origin of E1 versus E6 historical extension-tercile differences.

Run from the integrated checkout after context.py using the same local inputs.

    PYTHONPATH=. python research/c05/redteam/context_ties.py CACHE REPLAY

Recompute every available 20-session extension on whole-bp, close-only
histories in integer units. Use Fraction for the extension, comparisons
and midrank. Independently replay the frozen TL1 arithmetic on native units.
The receipt contains dates and counts only. No state or outcome is changed.
"""

import argparse
import json
from bisect import bisect_left, bisect_right, insort
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np

import context
from scripts.trendlabels import state_context as sc
from scripts.trendlabels import ta_metrics as m


def bucket(history, value):
    if value is None or len(history) < 252:
        return -1
    rank = Fraction(bisect_left(history, value) + bisect_right(history, value), 2 * len(history))
    return 0 if rank < Fraction(1, 3) else 2 if rank > Fraction(2, 3) else 1


def deviation(window):
    return sum(abs(x - y) for x, y in zip(window[1:], window[:-1], strict=True))


def audit(panel, asset, frame, counts):
    bp = frame.close.round().astype(int).tolist()
    original = panel.frames[asset]
    native = original.close.tolist()
    assert frame.index.equals(original.index)
    e1 = m.extension(frame).to_numpy()
    _, _, _, e6 = sc._states(asset, panel.classes[asset], original, panel.states[asset])
    exact_values, native_values = [None] * 20, [None] * 20
    exact_hist, native_hist, differences = [], [], []
    for i in range(20, len(frame)):
        # ATR20 is total absolute change / 20 for a close-only yield or spread.
        iv = bp[i - 20 : i + 1]
        total = deviation(iv)
        exact = Fraction(20 * iv[-1] - sum(iv[1:]), total) if total else None
        if exact is None:
            assert not np.isfinite(e1[i])
        else:
            assert float(exact) == e1[i], (asset, i)
            counts["exact_extensions"] += 1
        raw = native[i - 20 : i + 1]
        atr = deviation(raw) / 20
        tl = (raw[-1] - sum(raw[1:]) / 20) / atr if atr else None
        assert (exact is None) == (tl is None)
        if i > 1260:
            for history, values in ((native_hist, native_values), (exact_hist, exact_values)):
                gone = values[i - 1261]
                if gone is not None:
                    history.pop(bisect_left(history, gone))
        exact_values.append(exact)
        native_values.append(tl)
        assert bucket(native_hist, tl) == e6[i], (asset, i)
        label = bucket(exact_hist, exact)
        if label >= 0:
            counts["eligible_terciles"] += 1
        if label != e6[i]:
            # A different bucket must be fully explained by a change in the
            # handling of equal values. Verify that all strict ordering holds.
            assert exact in exact_hist
            for x, y in zip(exact_values[-1261:-1], native_values[-1261:-1], strict=True):
                if x is not None and x != exact:
                    assert (x < exact) == (y < tl) and y != tl
            assert exact_hist.count(exact) > native_hist.count(tl)
            if i == len(frame) - 1:
                counts["current_differences"] += 1
            differences.append(dict(date=frame.index[i].date().isoformat(), prior=len(exact_hist),
                                    exact_ties=exact_hist.count(exact), native_ties=native_hist.count(tl)))
        if exact is not None:
            insort(exact_hist, exact)
            insort(native_hist, tl)
    return differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    receipt = json.loads(Path(__file__).with_name("context.json").read_text())["real"]
    assert receipt["wire_sha256"] == context.sha(args.replay / "trend-data/ta_context.json")
    panel, _, canonical = context.inputs(args.cache, args.replay)
    counts, differences = Counter(current_differences=0), {}
    for asset, frame in sorted(canonical.items()):
        if not (frame.high.isna().all() and frame.low.isna().all()
                and (frame.close - frame.close.round()).abs().le(1e-12).all()):
            continue
        counts["histories"] += 1
        rows = audit(panel, asset, frame, counts)
        if rows:
            differences[asset] = rows
            counts["differences"] += len(rows)
    assert {a: len(rows) for a, rows in differences.items()} == receipt["e1_vs_tl1_tercile_differences"]
    assert counts["current_differences"] == len(receipt["current_tercile_differences"])
    print(json.dumps(dict(counts=counts, differences=differences), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
