"""Development helper for the intermediate tie test and change text. Emit a diff only."""

import difflib
from pathlib import Path

root = Path.cwd()
base = Path("scripts/trendlabels")
updates = []


def edit(name, a, b):
    p = base / name
    updates.extend(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a/" + str(p), "b/" + str(p)))


name = "trendlabels.py"
a = (root / base / name).read_text()
k1 = a.index('        out.append(f"short trend flipped')
k2 = a.index('    if r["mom"] == -2', k1)
b = (
    a[:k1]
    + """        if r["primary"]:
            relative = "with" if r["short"] == r["primary"] else "against"
            context = f"{relative} the {'up' if r['primary'] > 0 else 'down'} primary trend"
        else:
            context = "primary trend unavailable" if r["primary"] is None else "primary trend flat"
        out.append(f"short trend flipped {'up' if r['short'] > 0 else 'down'} ({context})")
"""
    + a[k2:]
)
k1 = b.index('        out.append(f"primary trend (MA20 vs MA100) flipped')
k2 = b.index("    return out", k1)
b = (
    b[:k1]
    + """        change = {1: "flipped up", -1: "flipped down", 0: "is now flat"}[r["primary"]]
        out.append(f"primary trend (MA20 vs MA100) {change}")
"""
    + b[k2:]
)
edit(name, a, b)
name = "test_trendlabels.py"
a = (root / base / name).read_text()
b = (
    a
    + """

def test_flat_primary_never_reported_as_down():
    prev = dict(short=-1, primary=1, mom=0)
    flat = dict(short=1, primary=0, mom=0)
    assert tl.changes(prev, flat) == [
        "short trend flipped up (primary trend flat)", "primary trend (MA20 vs MA100) is now flat"]
    assert tl.changes(prev, dict(flat, primary=None)) == ["short trend flipped up (primary trend unavailable)"]
    assert tl.changes(prev, dict(flat, primary=-1)) == [
        "short trend flipped up (against the down primary trend)", "primary trend (MA20 vs MA100) flipped down"]


def test_close_only_tail_never_rewrites_earlier_momentum():
    observations = bars([1 + i / 1000 for i in range(180)], rng=0.02)
    prefix = observations[:-30]
    tail = [(d, c, None, None) for d, c, _, _ in observations[-30:]]
    old, was_close_only = tl.compute(EQ, prefix)
    new, close_only = tl.compute(EQ, prefix + tail)
    assert not was_close_only and close_only
    assert new[:len(old)] == old
    assert new[-1]["hi5"] == max(c for _, c, _, _ in tail[-6:-1])
"""
)
edit(name, a, b)
print("".join(updates))
