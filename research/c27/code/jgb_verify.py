"""Independent CSV read-back. Run after jgb.py and jgb_sgx.py --score.

No estimator imports. Uses only the standard library, plus SGX cache if present.
"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date
import csv
import gzip
from hashlib import sha256
import math
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
BASE, DATA, CACHE = ROOT / "inputs", ROOT / "tables", ROOT / ".cache" / "jgb"
ASSETS = ["5y_bp", "10y_bp", "20y_bp", "30y_bp", "10s30s_bp",
          "future_points", "usdjpy_pct", "h10_pct"]


def rows(file):
    with (gzip.open if file.name.endswith(".gz") else open)(file, "rt", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def check(x, expected):
    if expected is None:
        assert x == "", x
    else:
        assert math.isclose(float(x), expected, rel_tol=1e-8, abs_tol=1e-8), (x, expected)


def adjacent(calendar, d):
    i, j = bisect_left(calendar, d), bisect_right(calendar, d)
    assert i >= 1
    return calendar[i-1], d if i != j else "", calendar[j] if j < len(calendar) else ""


def span(calendar, d, w):
    a, b, c = adjacent(calendar, d)
    return {"D0": (a, b), "D1": (b or a, c), "D01": (a, c if b else "")}[w]


def audit_marks(blocks, mo, fx, fut):
    calendars = {"cash": sorted(mo), **{k: sorted(v) for k, v in fx.items()}}
    for key, block in blocks.items():
        assert set(block) == {"D0", "D1", "D01"}
        for w, item in block.items():
            d = item["date"]
            for label, cal in calendars.items():
                a, b = span(cal, d, w)
                assert (a, b) == (item[label + "_start"], item[label + "_end"]), (key, d, label, w)
                if label != "cash":
                    # Directly use the raw USD per yen rate, so the FX return is inverted.
                    z = None if not b else 100 * (fx[label][a] / fx[label][b] - 1)
                    check(item[label+"_pct"], z)
                    continue
                if not b:
                    assert all(item[k] == "" for k in ASSETS[:6])
                    continue
                cash = {}
                for year in ("5Y", "10Y", "20Y", "30Y"):
                    cash[year] = 100 * (float(mo[b][year]) - float(mo[a][year]))
                    check(item[year.lower()+"_bp"], cash[year])
                check(item["10s30s_bp"], cash["30Y"] - cash["10Y"])
                dates = cal[bisect_left(cal, a):bisect_right(cal, b)]
                assert len(dates) == (3 if w == "D01" else 2)
                tags = {(fut[t]["contract"], fut[t]["future_source"]) for t in dates}
                active = len(tags) == 1 and all(fut[t]["future_price"] and fut[t]["future_source"]
                                                for t in dates)
                assert (item["future_status"] == "same_expiry") == active
                check(item["future_points"], float(fut[b]["future_price"]) -
                      float(fut[a]["future_price"]) if active else None)
                if active:
                    contract, venue = tags.pop()
                    assert item["future_contract"] == contract[:6] and item["future_source"] == venue
        for field in ASSETS[:6]:
            vals = [block[w][field] for w in ("D0", "D1", "D01")]
            if all(vals):
                check(vals[-1], float(vals[0]) + float(vals[1]))


def audit_stats(blocks, data, records):
    seen = set()
    releases = rows(BASE / "jp_events.csv")
    press_groups = {}
    for name, kinds in [("cut", {"schedule", "midquarter", "policy", "operation"}),
                        ("cuts_ex_operation", {"schedule", "midquarter", "policy"}),
                        ("cut_schedule", {"schedule"})]:
        for label in ("yes", "no", "mixed", "unknown"):
            press_groups[f"{name}_expected_{label}"] = [
                x["date"] for x in releases if x["cut"] == "yes"
                and x["kind"] in kinds and x["expected"] == label]
    for r in records:
        group, w, asset = r["group"], r["window"], r["asset"]
        assert (group, w, asset) not in seen
        seen.add((group, w, asset))
        sample = ("quarter_ends" if group.startswith("qe_") else
                  "implementation" if group.startswith("guided_") else "windows")
        ids = data[sample]
        out = {blocks[k][w]["date"]: blocks[k][w][asset] for k in ids}
        days = r["dates"].split("|") if r["dates"] else []
        if group in press_groups:
            eligible = press_groups[group]
            assert len(eligible) == int(r["n_windows"])
            assert sorted(d for d in eligible if out[d]) == days
        if group in ("qe_no_cut_pre_exit", "qe_no_cut_post_exit"):
            post = group == "qe_no_cut_post_exit"
            eligible = [blocks[k][w]["date"] for k in data["quarter_ends"]
                        if blocks[k][w]["no_cut"] == "True"
                        and (blocks[k][w]["date"] >= "2024-03-19") == post]
            assert len(eligible) == int(r["n_windows"])
            assert sorted(d for d in eligible if out[d]) == days
        vals = [float(out[d]) for d in days]
        assert len(days) == len(set(days)) == int(r["n"]) <= int(r["n_windows"])
        assert sum(v > 0 for v in vals) == int(r["up"])
        assert sum(v == 0 for v in vals) == int(r["flat"])
        assert sum(v < 0 for v in vals) == int(r["down"])
        for field, fn in [("median", median), ("mean", mean), ("minimum", min), ("maximum", max)]:
            check(r[field], fn(vals) if vals else None)
        benchmark = "no_cut_or_step" if sample == "implementation" else "no_cut"
        expected_base = [float(blocks[k][w][asset]) for k in data["quarter_ends"]
                         if blocks[k][w][benchmark] == "True" and blocks[k][w][asset]]
        assert r["control"] == "qe_" + benchmark and len(expected_base) == int(r["control_n"])
        mid = median(expected_base) if expected_base else None
        check(r["control_median"], mid)
        check(r["median_minus_control"], median(vals) - mid if vals and mid is not None else None)
    for group in [*press_groups, "qe_no_cut_pre_exit", "qe_no_cut_post_exit"]:
        assert all((group, w, a) in seen for w in ("D0", "D1", "D01") for a in ASSETS)


def audit_timing(blocks, source, qe, proxies):
    releases = {r["event_id"]: r for r in source}
    first = {r["event_id"]: r for r in rows(DATA / "jgb_first_cash.csv")}
    for k, r in releases.items():
        b = blocks[k]
        if r["cut"] != "yes" or r["timing"] == "unknown":
            assert k not in first
        else:
            w = "D0" if r["timing"] == "pre_close" else "D1"
            assert first[k]["window"] == w and b[w]["cash_clock"] == "first_post"
            assert all(first[k][f] == b[w][f] for f in ASSETS[:5])
        if r["timing"] == "at_close":
            assert b["D0"]["cash_clock"] == "at_fix"
        if r["timing"] == "after_close":
            assert b["D0"]["cash_clock"] == "pre_news"
        if r["period"] == "2027-Q1":
            assert b["D0"]["monthly_peer"] == "False"
            assert all(not b[w][f] for w in b for f in ASSETS)
    assert len(qe) == 43 and len(proxies) == 9
    active_days = {blocks[k]["D0"]["date"] for k in proxies}
    for k in qe:
        b = blocks[k]
        d = b["D0"]
        touched = {d["cash_end"], b["D1"]["cash_end"]}
        overlap = [t for t in releases if touched & {blocks[t]["D0"]["cash_end"],
                                                     blocks[t]["D1"]["cash_end"]}]
        cuts = [t for t in overlap if releases[t]["cut"] == "yes"]
        assert d["overlap"] == "|".join(overlap) and d["overlap_cut"] == "|".join(cuts)
        assert d["no_event"] == str(not overlap) and d["no_cut"] == str(not cuts)
        assert d["no_cut_or_step"] == str(not cuts and d["date"] not in active_days)


def audit_sgx(blocks):
    records = rows(DATA / "jgb_sgx.csv")
    assert {i["event_id"] for i in records} == set(blocks) and len(records) == len(blocks)
    files = {}
    for r in rows(BASE / "jgb_sgx_sources.csv"):
        code = r["contract"]
        path = CACHE / ("SGX_" + code + ".csv")
        if code.isdigit() and path.exists():
            assert sha256(path.read_bytes()).hexdigest() == r["sha256"]
            files[code] = {i["DATETIME"]: i for i in rows(path)}
    for r in records:
        if r["status"] != "same_expiry_active":
            assert not any(r[w+"_points"] for w in ("D0", "D1", "D01"))
            continue
        d = date.fromisoformat(r["d1"])
        q = int(r["contract"][:4])*12 + int(r["contract"][4:])
        assert q % 3 == 0 and 1 <= q - (12*d.year + d.month) <= 3
        check(r["D01_points"], float(r["D0_points"]) + float(r["D1_points"]))
        if files:
            group = [files[r["contract"]][r[day]] for day in ("start", "d0", "d1")]
            assert all(float(i["VOLUME"]) > 0 for i in group)
            levels = [float(i["FINAL"]) for i in group]
            check(r["D0_points"], levels[1]-levels[0])
            check(r["D1_points"], levels[2]-levels[1])
    print("SGX cache files checked:", len(files))


def main():
    mo = {r["date"]: r for r in rows(BASE / "jgb_marks.csv.gz")}
    fut = {r["date"]: r for r in rows(BASE / "jgb_extended.csv.gz")}
    fx = defaultdict(dict)
    for i in rows(BASE / "fx_daily.csv.gz"):
        if i["clock"] in ("NY17", "H10") and i["JPY"]:
            fx["usdjpy" if i["clock"] == "NY17" else "h10"][i["date"]] = float(i["JPY"])
    blocks, samples = defaultdict(dict), defaultdict(set)
    for sample in ("windows", "quarter_ends", "implementation"):
        for r in rows(DATA / ("jgb_" + sample + ".csv")):
            k, w = r["event_id"], r["window"]
            assert w not in blocks[k]
            blocks[k][w] = r
            samples[sample].add(k)
    release_rows = rows(BASE / "jp_events.csv")
    assert samples["windows"] == {r["event_id"] for r in release_rows}
    audit_marks(blocks, mo, fx, fut)
    audit_stats(blocks, samples, rows(DATA / "jgb_stats.csv"))
    audit_timing(blocks, release_rows, samples["quarter_ends"], samples["implementation"])
    audit_sgx(blocks)
    print("Verified event and control groups:", {k: len(v) for k, v in samples.items()})


if __name__ == "__main__":
    main()
