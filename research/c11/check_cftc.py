"""Check the strip against a matching public CFTC edition, without writing source data.

python -m cftc_live.attention --source <cftc-data> --out <scratch>/attention.json
python -m research.c11.check_cftc <cftc-data> <scratch>/attention.json
"""
import argparse
import json
from pathlib import Path
from statistics import median, stdev


def check(source, output):
    doc = json.loads(output.read_text())
    table = json.loads((source / "cftc.json").read_text())
    charts = json.loads((source / "hist.json").read_text())
    meta = table["meta"]
    assert doc["built_at"] == meta["generated"]
    assert len(doc["rows"]) == min(10, doc["count"]) > 0
    markets = {r["key"]: r for r in table["rows"]}
    for r in doc["rows"]:
        key, group = r["id"], r["x"]["group"]
        m = markets[key]
        g = m["g"][group]
        assert r["obs_date"] == m["d"] == charts[key]["d"][-1]
        assert r["stale"] == (m["d"] < meta["expected_report"])
        prior = charts[key][group][-156:-1]
        pct = 100 * sum((x < g["net"]) + .5 * (x == g["net"]) for x in prior) / len(prior)
        assert r["pctl"] == round(pct, 2) and g["p3y"] == round(pct, 1)
        for p in ("p1y", "p3y", "p5y"):
            if r["x"][p] is not None:
                assert r["x"][p] == g[p]
        center = median(prior)
        mad = median(abs(x - center) for x in prior)
        if mad:
            assert abs((g["net"] - center) / (1.4826 * mad) - r["z"]) <= .00051
        for lag, field, change in ((1, "chg_1w_sd", g["chg"]), (4, "chg_1m_sd", g["net"] - prior[-4])):
            sd = stdev(b - a for a, b in zip(prior, prior[lag:]))
            if sd and change is not None:
                assert abs(change / sd - r[field]) <= .00051
        print(r["obs_date"], r["label"], r["signal"], r["score"], r["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    check(args.source, args.output)
