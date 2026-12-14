"""Diagnose existing forward inversions without retiring or modifying any point.

The DTCC daily statistics are independent medians. Neither a common session
nor a nominal tenor proves a synchronous curve or an actual delivery date.
"""
from collections import defaultdict


def _samples(row):
    """Post-correction, post-MAD observations at the median trade's exact expiry."""
    trades = defaultdict(list)
    median = row["close"]
    for stamp, _, p, *_ in row["prints"]:
        if p.expiry == median.expiry:
            trades[stamp, p.fix, p.spot].append(p)
    return trades


def _matched(far, near):
    # Compare all simultaneous trades with the identical reference, never
    # nearest neighbours. Multiple reports at one instant are one witness.
    a, b = _samples(far), _samples(near)
    hours, directions = set(), set()
    for cross in a.keys() & b.keys():
        if any(v * far["close"] <= 0 for v in a[cross] + b[cross]):
            return
        far_size, near_size = list(map(abs, a[cross])), list(map(abs, b[cross]))
        if max(far_size) < min(near_size):
            directions.add("fwd_printed")
        elif min(far_size) > max(near_size):
            directions.add("fwd_divergent")
        else:
            return  # ties or contradictory prints
        hours.add(int(cross[1] // 3600))
    # Use A54's three-print minimum independently across spot hours.
    if len(hours) >= 3 and len(directions) == 1:
        return directions.pop()


def compare(far, near):
    """Compact in-memory evidence. No raw trade or level enters the ledger."""
    p, q = far["close"], near["close"]
    if p.expiry <= q.expiry or p * q <= 0 or abs(p) > abs(q):
        return
    reason = _matched(far, near)
    if not reason:
        if p.fix != q.fix:
            reason = "fwd_async"
        elif any(v.expiry != row["close"].expiry for row in (far, near)
                 for _, _, v, *_ in row["prints"]):
            reason = "fwd_bucket"
    if reason:
        return float(p), p.spot, float(q), q.spot, reason


def verdict(book, key, day):
    """Require the actual shorter leg, not a nominal neighbour or frozen revision."""
    peer = getattr(book, "forward_peers", {}).get((key, day))
    if not peer:
        return
    far, near = (book.col(k).get(day) for k in (key, peer))
    if far * near < 0:
        return "UNRESOLVED", "fwd_opposite"
    if not key.endswith("_T"):
        return
    by_tenor = getattr(book, "forward_evidence", {}).get(key, {}).get(day, {})
    proof = by_tenor.get(peer.split("_")[2])
    if proof and proof[:4] == (far, book.col(key, "spot").get(day),
                               near, book.col(peer, "spot").get(day)):
        return "UNRESOLVED", proof[4]
