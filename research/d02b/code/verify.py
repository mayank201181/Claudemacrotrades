"""Offline reconciliation of the published records. No price reads or forward calculations."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import NormalDist

from tables import render

TOP = Path(__file__).resolve().parent.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_q(cells, key):
    for field in ["signal", "excess"]:
        # Reconcile saved p and q without fitting or re-scoring any return.
        group = [c[field] for c in cells]
        order = sorted((1. if x["p"] is None else x["p"], i) for i, x in enumerate(group))
        for rank, (p, i) in enumerate(order):
            ref = min(v * len(order) / (j + 1) for j, (v, _) in enumerate(order) if j >= rank)
            assert (group[i][key] is None if group[i]["p"] is None
                    else math.isclose(group[i][key], ref, abs_tol=1e-12))


def verify(doc):
    run = doc["run"]
    assert sha((TOP / "definitions.md").read_bytes()) == run["definition_sha256"]
    for file, digest in run["seal"]["code"].items():
        assert sha((TOP / "code" / file).read_bytes()) == digest
    original = {k: doc[k] for k in ("verdict", "primary", "samples", "signals", "events",
                                     "observations", "coverage", "run")}
    data = (json.dumps(original, allow_nan=False, ensure_ascii=False) + "\n").encode()
    assert sha(data) == doc["crosscheck"]["sealed_scores_sha256"]
    ready, opening, done = map(datetime.fromisoformat, [run["seal"]["completed_utc"],
                                                       run["opened_utc"], run["completed_utc"]])
    assert ready < opening < done
    assert all(datetime.fromisoformat(src["retrieved_utc"]) > done
               for key, src in doc["sources"].items() if key.startswith(("etf", "dive", "white", "wgbi")))
    rows = doc["observations"]["rows"]
    date_index = {r[0]: i for i, r in enumerate(rows)}
    assert list(date_index) == sorted(date_index) and len(date_index) == len(rows)
    assert rows[-1][0] == doc["cutoff"]["date"] and rows[-1][2:5] == [None] * 3
    events = doc["events"]
    assert len(events) == len({e["date"] for e in events})
    for e in events:
        row = rows[date_index[e["date"]]]
        assert e["decile"] == row[1] and list(e["returns_pct"].values()) == row[2:5]
        if e["path"]:
            for i, side in enumerate(["mixed", "daily"], start=5):
                assert doc["observations"]["sides"][str(row[i])] == e["path"][side]
        for a, b in (map(int, s.split("_")) for s in e["pairs"]):
            assert e["fx_pct"] >= a / 10 - 1e-10 and e["kospi_pct"] <= -b / 10 + 1e-10
    for pair in doc["signals"]["development"]:
        dates = [e["date"] for e in events if pair in e["pairs"]]
        assert all(date_index[b] - date_index[a] > 10 for a, b in zip(dates, dates[1:]))
        for key in ["development", "holdout"]:
            a = doc["signals"][key][pair]
            assert a["kept"] + len(a["skipped"]) == a["raw"]
            assert a["kept"] == sum((d >= "2017") == (key == "holdout") for d in dates)
            assert all(any(0 < date_index[x] - date_index[y] <= 10 for y in dates)
                       for x in a["skipped"])
    check_q([x for name in ["development", "holdout"]
             for x in doc["samples"][name]["cells"].values()], "q36")
    z2 = NormalDist().inv_cdf(.975) ** 2
    for name, sample in doc["samples"].items():
        check_q(list(sample["cells"].values()), "q18")
        assert len(sample["cells"]) == 18 and len(sample["races"]) == 6
        half = name.removesuffix("_no_0809")
        exclude = name.endswith("_no_0809")
        selected = [r for r in events if half == "pooled" or
                    (r["date"] >= "2017") == (half == "holdout")]
        for key, c in sample["cells"].items():
            pair, h = key.rsplit("_", 1)
            entries = [r for r in selected if pair in r["pairs"] and r["returns_pct"][h] is not None
                       and (not exclude or int(h) in r["outside_crisis"])]
            n = c["signal"]["n"]
            assert n == len(entries)
            assert c["crisis_n"] == sum(r["date"][:4] in ("2008", "2009") for r in entries)
            assert sum(g["events"] for g in c["strata"]) == n
            assert sum(g["controls"] for g in c["strata"]) == c["matched"]["n"]
            assert c["excess"]["n"] + c["excess"]["unmatched"] == n
            assert c["excess"]["n"] == c["matched"]["draws"]
            if n:
                assert math.isclose(sum(r["returns_pct"][h] for r in entries), n * c["signal"]["mean"],
                                    abs_tol=1e-9)
                assert math.isclose(sum(r["returns_pct"][h] < 0 for r in entries), n * c["signal"]["hit"])
            if c["excess"]["n"]:
                assert math.isclose(c["excess"]["paired_signal_mean"] - c["matched"]["mean"],
                                    c["excess"]["mean"], abs_tol=1e-12)
            for fixed in ["signal", "all_days", "matched", "excess"]:
                o = c[fixed]
                if o["t"] is not None:
                    assert math.isclose(o["t"] * o["se"], o["mean"], abs_tol=1e-12)
                    assert o["ci95"][0] <= o["mean"] <= o["ci95"][1]
            if h == "20":
                race = sample["races"][pair]
                assert len(race["draw_dates"]) == c["matched"]["draws"]
                for kind in ["mixed", "daily"]:
                    count = Counter(e["path"][kind] for e in entries)
                    for group in ["signal", "all_days", "matched_draw"]:
                        q = race[kind][group]
                        assert sum(q[k]["count"] for k in ["up", "down", "neither"]) == q["n"]
                        for k in ["up", "down", "neither"]:
                            y = q[k]
                            if group == "signal":
                                assert y["count"] == count[k]
                            if q["n"]:
                                assert math.isclose(y["share"] * q["n"], y["count"])
                                lo, hi = y["wilson95"]
                                assert -1e-12 <= lo <= y["share"] + 1e-12
                                assert y["share"] - 1e-12 <= hi <= 1 + 1e-12
                                # Wilson endpoints solve the inverted score-test equation.
                                for v in [lo, hi]:
                                    assert math.isclose(q["n"] * (y["share"] - v) ** 2,
                                                        z2 * v * (1 - v), abs_tol=1e-10)
                    assert math.isclose(sum(race[kind]["expected_matched"].values()), 1.)
    md = (TOP / "results.md").read_text()
    assert md.startswith(doc["verdict"]) and render(md, doc) == md
    for link in re.findall(r'\]\(([^)]+)\)', md):
        if not link.startswith(("https://", "#")):
            assert (TOP / link).is_file(), link
    assert len(re.findall(r'!\[.+?\]\(.+?\.png\)', md)) == 3
    print(f'Verified sealed scores, {len(rows):,} dates, {len(events)} distinct retained starts, '
          '90 return cells, 30 races, generated tables and local report links.')


if __name__ == "__main__":
    verify(json.loads((TOP / "results.json").read_bytes()))
