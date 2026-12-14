"""Generated ordinal signals only. No archive, rates, prices or market fixtures."""
from datetime import date
from types import SimpleNamespace

import pytest

from history import accuracy, accuracy_relative, adjudication, forward_prints as tape
from history.forward_review import compare

DAY = date(2001, 1, 3)
PAIR = "AAABBB"
FAR, NEAR = (f"FWD_{PAIR}_{t}_T" for t in ("1M", "1W"))


def synthetic(tenor, *, invert=True, shift=0, hour_shift=0, mix=False, hours=3):
    # Independent control of the daily weighted median and the simultaneous
    # subset. Never use the original trades as extra independent witnesses.
    far = tenor == "1M"
    trades = []
    for i in range(hours + 1):
        target = not i
        hour = i + (hour_shift if target else 0)
        instant = hour * 3600 + (int(far) if target else shift)
        order = far if target or invert else not far
        p = tape._Points(-len("LAB") + int(order), len("X"), hour * 3600,
                         tape.dtcc.BUCKETS[21 if far else 5][0] + int(mix and i == 1))
        trades.append((instant, len(trades), p, hours + 1 if target else 1, "native"))
    return trades


def inspect(far, near, proof=None):
    days = [str(DAY)]
    registry = {key: {"id": key, "unit": "pips"} for key in (FAR, NEAR)}
    data = {k: dict(d=days, c=[float(p)], spot=[p.spot]) for k, p in ((FAR, far), (NEAR, near))}
    book = accuracy.Book(registry, {}, data)
    book.forward_evidence = {FAR: {days[0]: {"1W": proof}}}
    accuracy_relative.run(book)
    series = [{"id": k, "accuracy": book.index_record(k)} for k in registry]
    adjudication.apply(book, series)
    assert list(adjudication.unresolved(series)) == [(FAR, "fwd_term", days[0])]
    record = series[0]["accuracy"]
    assert record["checks"]["fwd_term"]["reason"] == "tenor_inversion"
    [finding] = record["verdicts"]["groups"]
    assert finding["verdict"] == "UNRESOLVED"
    assert set(finding) == {"verdict", "dates", "reason", "check"}
    return finding["reason"]


@pytest.mark.parametrize("params,reason", [
    ({}, "fwd_printed"),
    ({"invert": False}, "fwd_divergent"),
    ({"hour_shift": 1, "shift": 1}, "fwd_async"),
    ({"mix": True}, "fwd_bucket"),
    ({"shift": 1}, "tenor_inversion"),
    ({"hours": 2}, "tenor_inversion"),
])
def test_distinguish_synchronous_evidence_from_median_mixing(params, reason):
    far = tape._bar(synthetic("1M", **params))
    near = tape._bar(synthetic("1W", invert=params.get("invert", True)))
    assert inspect(far["close"], near["close"], compare(far, near)) == reason


def test_require_same_reference_and_consistent_sign_without_clearing_an_inversion():
    far, near = tape._bar(synthetic("1M")), tape._bar(synthetic("1W"))
    proof = compare(far, near)
    near["close"].spot += 1
    assert inspect(far["close"], near["close"], proof) == "tenor_inversion"
    near["prints"][1][2].spot += 1
    assert not compare(far, near)
    p = far["close"]
    reversed_point = tape._Points(-p, p.spot, p.fix, p.expiry)
    assert inspect(reversed_point, near["close"], proof) == "fwd_opposite"


def test_duplicate_witnesses_do_not_count_as_independent_hours():
    far, near = tape._bar(synthetic("1M", hours=2)), tape._bar(synthetic("1W", hours=2))
    for row in (far, near):
        row["prints"] *= 3
    assert not compare(far, near)


def test_daily_proof_follows_lifecycle_corrections_without_changing_released_columns(monkeypatch):
    trades = []
    for tenor in ("1M", "1W"):
        for stamp, _, p, weight, payout in synthetic(tenor):
            trades.append([len(trades) + 1, (PAIR, tenor), str(DAY), stamp, p, weight, payout])
    updates = []

    def report(_, day, *_args):
        selected = trades if day == str(DAY) else []
        return dict(roots=[p[0] for p in selected], trades=selected, updates=updates if selected else [], date=day)

    monkeypatch.setattr(tape, "_report", report)

    def fetch():
        rows = tape._daily({PAIR: {"1M", "1W"}}, None, DAY, DAY, lambda day: b"")
        ctx = SimpleNamespace(full=False, start=str(DAY), once=lambda *a: (rows, DAY))
        return tape.fetch(ctx, dict(symbol=PAIR, tenor="1M", calendar="FX"), str(DAY), str(DAY))

    before = fetch()
    assert before.pop("forward_evidence")[str(DAY)]["1W"][-1] == "fwd_printed"
    updates.append([len(trades) + 1, trades[-1][0], "CANC", None])
    after = fetch()
    assert not after.pop("forward_evidence")
    assert after == before
