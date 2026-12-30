"""Verify all published item 1 tests using independent arithmetic, no downloads."""
from csv import DictReader
from collections import Counter
from datetime import date
from decimal import Decimal
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, median, stdev

HERE = Path(__file__).resolve().parent


def rows(name):
    with (HERE / name).open() as f:
        return list(DictReader(f))


def verify():
    v = rows("variants.csv")
    events = rows("events.csv")
    paths = rows("paths.csv")
    cases = rows("headlines.csv")
    assert len(v) == len({row["variant"] for row in v}) == 56
    assert Counter(t["role"] for t in v) == {"primary": 1, "test": 51, "unavailable": 4}
    assert len({(t["variant"], t["run"]) for t in events}) == len(events)
    assert all(t["pnl"] == "" and t["split"] == "skip" for t in events if t["status"] != "complete")
    for t in events:
        if t["status"] != "complete":
            continue
        assert t["signal"] < t["entry"] < t["exit"] <= t["expiry"]
        assert t["entry"] <= t["worst_mark"] <= t["exit"]
        assert Decimal(t["entry_mark"])-Decimal(t["exit_mark"]) == Decimal(t["pnl"])
        assert float(t["adverse"]) >= max(0, -float(t["pnl"]))
        assert Decimal(t["pnl"]) - Decimal(t["cost_scenario"]) == (
            Decimal("0.0221") if t["asset"] == "Brent" else Decimal("0.02874"))
        assert float(t["spread"]) > 2
        if t["screen"] in ("rally_narrow", "rally_flat_or_wider"):
            assert float(t["week_pct"]) > 0
            assert (float(t["ds"]) < 0) == (t["screen"] == "rally_narrow")
        if t["screen"] == "rally_narrow" and t["horizon"] == "20":
            path = [m for m in paths if m["asset"] == t["asset"] and m["signal"] == t["signal"]]
            assert [int(m["step"]) for m in path] == list(range(1, 21))
            assert path[0]["date"] == t["entry"] and path[-1]["date"] == t["exit"]
            assert path[-1]["pnl"] == t["pnl"]
            assert max(-float(m["pnl"]) for m in path) == float(t["adverse"])
            assert all(m["delivery"] == t["delivery"] for m in path)
    for test in v:
        key = test["variant"].removeprefix("holdout_")
        part = [t for t in events if t["variant"] == key and t["split"] in ("fit", "holdout")]
        for first, second in zip(part[:-1], part[1:], strict=True):
            assert first["exit"] < second["signal"]
        n_fit = 7*len(part)//10
        assert all(r["split"] == ("fit" if i < n_fit else "holdout") for i, r in enumerate(part))
        if test["variant"] != key:
            part = part[n_fit:]
        n = len(part)
        assert n == int(test["n"]) == int(test["n_shuffled"])
        assert int(test["n_matched"]) <= n
        if not n:
            assert test["p_shuffled"] == test["p_matched"] == test["p_selected"] == ""
            continue
        pnl = [float(r["pnl"]) for r in part]
        expected = [("hit_pct", 100*sum(p > 0 for p in pnl)/n), ("median", median(pnl)),
                    ("mean", mean(pnl)), ("max_adverse", max(float(t["adverse"]) for t in part))]
        if n > 1:
            expected.append(("t", sqrt(n)*mean(pnl)/stdev(pnl)))
        for field, ref in expected:
            assert isclose(float(test[field]), ref, abs_tol=1e-9), (key, field, test[field], ref)
        for label in ["shuffled", "matched"]:
            if test["p_"+label]:
                expected = (1001-10*float(test[label+"_rank"]))/1001
                assert isclose(float(test["p_"+label]), expected, abs_tol=1e-10)
        if test["p_selected"]:
            assert float(test["p_selected"]) >= float(test["p_shuffled"])
    assert Counter(t["wire"] for t in cases) == {"yes": 5, "unknown": 4}
    assert Counter(t["expanded"] for t in cases) == {"yes": 6, "unknown": 3}
    assert all((t["expanded"] == "yes") == (date.fromisoformat(t["signal"]).year >= 2020) for t in cases)
    for t in cases:
        for field in ["wire_date", "eia_date", "additional_utc", "corroborating_utc"]:
            if t[field]:
                assert t["entry"] < t[field][:10] < t["exit"]
    print(f"Verified {len(v)} specifications, {len(events)} candidate trades and {len(paths)} path marks.")


if __name__ == "__main__":
    verify()
