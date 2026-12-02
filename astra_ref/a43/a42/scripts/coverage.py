"""Validate monitor tables, ranking completeness and input ordering without network access."""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import date
from itertools import permutations
from pathlib import Path

FIELDS = ("check_id", "category", "symbol", "date", "expected", "actual", "abs_error",
          "status", "source", "detail")
ANCHORS = (("USDCNH", "up"), ("USDCNH", "down"), ("USDINR", "up"), ("USDKRW", "up"),
           ("AUDUSD", "down"), ("USDJPY", "down"), ("EURUSD", "up"), ("XAUUSD", "up"))
EPS = 0.000004  # percentage points, accommodating six decimal CSV rounding


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def run(out, raw):
    payload = json.loads((out / "comove.json").read_text(encoding="utf-8"))
    as_of = date.fromisoformat(payload["as_of"])
    symbols = [asset["symbol"] for asset in payload["assets"]]
    rows = []
    problems = defaultdict(list)
    counts = Counter()

    def test(check, condition, label):
        counts[check] += 1
        if not condition:
            problems[check].append(str(label))

    def equal(a, b):
        if b is None:
            return a == ""
        if isinstance(b, (int, float)):
            return a != "" and math.isclose(float(a), b, rel_tol=0, abs_tol=1e-12)
        return a == b

    files = {"pair_quadrants": payload["pairs"], **payload["tables"]}
    tables = {}
    for table, doc in files.items():
        fields, records = doc["columns"], doc["rows"]
        data = tables[table] = read_csv(out / (table + ".csv"))
        test("json_csv_schema", len(set(fields)) == len(fields), table)
        test("json_csv_schema", not data or list(data[0].keys()) == fields, table)
        test("json_csv_schema", len(data) == len(records), table)
        for i, (record, arr) in enumerate(zip(data, records)):
            test("json_csv_content", len(fields) == len(arr) and
                 all(equal(record[k], b) for k, b in zip(fields, arr)), (table, i))

    test("universe", len(set(symbols)) == len(symbols) == 60, len(symbols))
    for asset in payload["assets"]:
        symbol = asset["symbol"]
        file = raw / (symbol + ".csv")
        if not file.exists():
            test("raw_series", False, symbol + ": missing")
            continue
        input_rows = read_csv(file)
        dates = [date.fromisoformat(r["date"]) for r in input_rows]
        test("raw_series", bool(dates) and all(a < b for a, b in zip(dates, dates[1:])),
             symbol + ": invalid ordering")
        test("raw_series", all(math.isfinite(float(r["close"])) for r in input_rows), symbol)
        dates = [d for d in dates if d <= as_of]
        test("raw_series", bool(dates) and dates[-1].isoformat() == asset["last"], symbol)

    pairs = {(r["a"], r["b"], int(r["months"])): r for r in tables["pair_quadrants"]}
    expected = {(a, b, m) for a, b in permutations(symbols, 2) for m in (1, 2, 3, 6)}
    test("ordered_pair_coverage", len(pairs) == len(tables["pair_quadrants"]) and
         set(pairs) == expected, "ordered pairs × windows")
    for (a, b, m), pair in pairs.items():
        if a > b:
            continue
        other = pairs.get((b, a, m))
        if not other:
            test("pair_symmetry", False, (a, b, m))
            continue
        swap = {"a":"b", "b":"a", "move_a":"move_b", "move_b":"move_a",
                "z_a":"z_b", "z_b":"z_a"}
        for p in ("", "hit05_", "hit10_"):
            swap[p+"ud_pct"] = p+"du_pct"
            swap[p+"du_pct"] = p+"ud_pct"
        symmetric = all((v[::-1] if k == "quadrant" else v) == other[swap.get(k, k)]
                        for k, v in pair.items())
        test("pair_symmetry", symmetric, (a, b, m))
        if pair["uu_pct"] == "":
            continue
        quads = ("uu", "ud", "du", "dd")
        total = sum(float(pair[q+"_pct"]) for q in quads) + float(pair["zero_pct"])
        test("quadrants_total", abs(total - 100) < EPS, (a, b, m))
        for q in quads:
            q0, q05, q1 = (float(pair[p+q+"_pct"]) for p in ("", "hit05_", "hit10_"))
            test("nested_thresholds", 0 <= q1 <= q05 <= q0 <= 100, (a, b, m, q))
        test("pair_dates", date.fromisoformat(pair["end"]) <= as_of and
             (as_of - date.fromisoformat(pair["end"])).days == int(pair["age_days"]) and
             pair["first_end"] <= pair["last_end"] < pair["end"] and pair["start"] < pair["end"],
             (a, b, m))

    partners = defaultdict(list)
    for record in tables["best_partners"]:
        partners[(record["anchor"], record["anchor_direction"])].append(record)
        for sample in ("full", "3y"):
            n = int(record["n_"+sample])
            if n == 0:
                continue
            a, b, j, independent = (float(record[k+"_"+sample+"_pct"]) for k in
                                    ("anchor","partner","joint","independent"))
            test("frechet_bounds", max(a+b-100,0)-EPS <= j <= min(a,b)+EPS, record["partner"])
            test("independence_and_hits", abs(a*b/100 - independent) < EPS and
                 abs(100*int(record["hits_"+sample])/n-j) < EPS and
                 abs((j-independent)-float(record["gain_"+sample+"_pp"])) < EPS, record["partner"])
    test("top_partners", set(partners) == set(ANCHORS), "anchor directions")
    for key in ANCHORS:
        anchor, direction = key
        ranks = partners[key]
        sign = direction[0]
        windows = {b:r for (a,b,m), r in pairs.items() if a == anchor and m == 3
                   and r.get("hit10_uu_pct")}
        best_possible = {b:max(float(r["hit10_"+sign+p+"_pct"]) for p in "ud")
                         for b,r in windows.items()}
        expected = sorted(best_possible.values(), reverse=True)[:15]
        test("top_partners", len(ranks) == len(expected) and
             len({r["partner"] for r in ranks}) == len(ranks), key)
        for i, (record, value) in enumerate(zip(ranks, expected), 1):
            partner, pdir = record["partner"], record["partner_direction"][0]
            valid = partner in windows and abs(float(windows[partner]["hit10_"+sign+pdir+"_pct"]) - value) < EPS
            test("top_partners", valid and abs(float(record["joint_full_pct"])-value) < EPS
                 and int(record["rank"]) == i, (key, partner))

    candidates = []
    for (a, b, m), pair in pairs.items():
        if a >= b or m != 1:
            continue
        valid = [p for p in (pair, pairs[(a, b, 3)]) if p["status"] == "current" and p["rarity_pct"]]
        if not valid:
            continue
        best = max(valid, key=lambda p:(float(p["rarity_pct"]), -int(p["months"])))
        if float(best["rarity_pct"]) >= 95:
            candidates.append(best)
    candidates.sort(key=lambda p:(-float(p["rarity_pct"]), int(p["age_days"]), p["a"], p["b"]))
    alerts = tables["unusual_now"]
    test("unusual_top_list", len(alerts) == min(30,len(candidates)), "list length")
    test("unusual_unique", len({tuple(sorted((r["a"],r["b"]))) for r in alerts}) == len(alerts), "pairs")
    for i,(alert, pair) in enumerate(zip(alerts,candidates),1):
        test("unusual_top_list", int(alert["rank"]) == i and bool(alert["reading"].strip()) and
             all(alert[k] == pair[k] for k in ("a","b","months","end","rarity_pct","age_days")), i)
        test("unusual_freshness", 0 <= (as_of - date.fromisoformat(alert["end"])).days <=
             payload["settings"]["max_gap_days"], i)
    for check, n in sorted(counts.items()):
        violations = problems[check]
        rows.append(dict(check_id="coverage_"+check, category="coverage", symbol="",
                         date=as_of.isoformat(), expected=n, actual=n-len(violations),
                         abs_error=len(violations), status="FAIL" if violations else "PASS",
                         source="frozen monitor and per-series inputs",
                         detail="Passed comparisons out of total. " + ", ".join(violations[:3])))
    with (out / "coverage_checks.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return not any(problems.values())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--raw", type=Path, required=True)
    args = cli.parse_args()
    raise SystemExit(0 if run(args.out, args.raw) else 1)
