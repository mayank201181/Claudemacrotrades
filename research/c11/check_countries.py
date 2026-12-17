"""Verify a Countries strip from one edition, without printing source observations.

python -m countries.attention_scan --root DAY --out CHECK/attention.json
python -m research.c11.check_countries --edition DAY --attention CHECK/attention.json
"""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import mean, median, stdev

from countries.fetch_all import metrics, shift_months
from countries.market_history import slug


def check(root, output):
    doc = json.loads((root / "countries.json").read_bytes())
    rows = {(r["c"], r["i"]): r for r in doc["rows"]}
    scan = json.loads(output.read_bytes())
    assert scan["as_of"] == doc["as_of"] and scan["built_at"] == doc["fetch_utc"]
    assert len({r["id"] for r in scan["rows"]}) == len(scan["rows"]) == min(10, scan["count"])
    print(doc["fetch_utc"], scan["count"], "flagged")
    for alert in scan["rows"]:
        x = alert["x"]
        r = rows[x["country"], x["indicator"]]
        assert alert["obs_date"] == r["d"] <= scan["as_of"]
        file = root / "hist" / (slug(r["c"]) + ".json")
        points = json.loads(file.read_bytes())[r["i"]]["p"]
        assert points[-1][0] == r["d"]
        cutoff = shift_months(date.fromisoformat(r["d"]), -12 * x["years"]).isoformat()
        series = []
        for i, (stamp, value) in enumerate(points):
            if stamp <= cutoff:
                continue
            if x["metric"] == "change_3m":
                # Independent replay with the tab's production calculator.
                # Only ~3 months of each prefix are needed to reproduce this move.
                first = (date.fromisoformat(stamp) - timedelta(days=130)).isoformat()
                history = [(d, v) for d, v in points[max(i-130, 0):i+1] if d >= first]
                move = metrics(history, dict(country=r["c"], indicator=r["i"], frequency=r["f"]))
                value = move["three_month_change"]
                if stamp == r["d"]:
                    assert x["comparison_date"] == move["comparison_date"]
            if value is not None:
                series.append(value)
        now = series.pop()
        n = len(series)
        assert n == x["n"]
        pc = 100 * sum((v < now) + .5 * (v == now) for v in series) / n
        assert abs(alert["pctl"] - pc) < .00501
        center = median(series)
        mad = median(abs(v - center) for v in series)
        if alert["z"] is not None:
            assert abs(alert["z"] - (now - center) / (1.4826 * mad)) < .00051
        if x["z_plain"] is not None:
            assert abs(x["z_plain"] - (now - mean(series)) / stdev(series)) < .00051
        inputs = ("magnitude", "significance", "rarity", "depth")
        assert abs(alert["score"] - sum(k * x[name] for k, name in zip((35, 30, 20, 15), inputs))) <= .056
        print(alert["obs_date"], alert["label"], alert["score"], alert["pctl"], alert["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True, type=Path)
    parser.add_argument("--attention", type=Path)
    args = parser.parse_args()
    check(args.edition, args.attention or args.edition / "attention.json")
