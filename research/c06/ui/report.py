"""Re-run with two local source trees, offline. Emit counts and public field names only."""
import base64
import csv
import gzip
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("C06_CACHE", HERE.parents[3] / "data"))


def emit(name, records):
    with (HERE / name).open("w", newline="") as file:
        writer = csv.DictWriter(file, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read(name):
    return json.loads((CACHE / name).read_bytes())


def sweep(tree):
    env = {k: v for k, v in os.environ.items() if k not in ("PILOT", "MODES", "ONLY")}
    return json.loads(subprocess.check_output(["node", HERE / "sweep.cjs", tree, "--json"], env=env))


def countries(rows):
    """Join only rendered fields. Label candidates, never assume every missing rank is a raw level."""
    source = {r["c"] + "|" + r["i"]: r for r in read("countries/countries.json")["rows"]}
    counts = defaultdict(list)
    for view in rows:
        if view["mode"] != "economies":
            continue
        undated = view.pop("undated_keys")
        assert len(undated) == view["selected_rows"] - view["dated_in_width"]
        for key in undated:
            r = source[key]
            assert r["d"] is None and r["v"] is None and r["st"] == "unavailable", key
        keys = view.pop("no_comparison_keys")
        assert len(keys) == view["unpaired_fields"]
        for key in keys:
            r = source[key]
            assert isinstance(r["v"], (float, int)) and r["chg"] is None, key
            default = r["pcts"].get("10") if r.get("pcts") else r.get("pct")
            assert default is None, key
            # Same screen as g4/ledger.py, after independently checking the real DOM.
            if r.get("pcts"):
                kind = "other percentile window"
            elif re.search("y/y|q/q|m/m|mom|yoy|change|less|growth|spread|3m ann|4 w", r["u"], re.I):
                kind = "transformed unit"
            else:
                kind = "inspect"
            counts[kind, r["i"]].append(view["subview"])
    print("Country fields", {kind: sum(len(v) for (k, _), v in counts.items() if k == kind)
                             for kind in sorted({k for k, _ in counts})})
    return [dict(screen=k, field=i, count=len(codes), economies=" ".join(sorted(codes)))
            for (k, i), codes in sorted(counts.items())]


def volatility(rows):
    """Check that a displayed dash really corresponds to no rank in the public snapshot."""
    data = read("vol/snap/21.json")
    classes = {x["symbol"]: x["asset_class"] for x in read("vol/vol.json")["universe"]}
    payload = json.loads(gzip.decompress(base64.b64decode(data["data"])))
    observations = [dict(zip(data["columns"], row, strict=True)) for row in payload]
    full = data["histories"].index("full")
    out = []
    for name, scope in [("open", {"fx", "metals"}), ("cross", set(classes.values()) - {"fx"})]:
        selected = [r for r in observations if r["mark"] == "completed" and classes[r["symbol"]] in scope]
        ui = next(r for r in rows if r["mode"] == "baseline" and r["tab"] == "vol" and r["subview"] == name)
        assert ui["selected_rows"] == len(selected)
        checks = []
        for j, label in enumerate(data["fields"]):
            present = [r for r in selected if r["values"][j] is not None]
            no_rank = [r for r in present if r["ranks"][full][j] is None]
            checks.append(dict(view=name, field=label, populated=len(present), missing_rank=len(no_rank),
                               zero_sample=sum(r["counts"][full][j] == 0 for r in no_rank),
                               another_rank=sum(any(y[j] is not None for y in r["ranks"]) for r in no_rank)))
        assert sum(x["populated"] for x in checks) == ui["checked_fields"]
        assert sum(x["missing_rank"] for x in checks) == ui["unpaired_fields"]
        out.extend(checks)
    return out


def releases():
    """Count matching fields in the pinned public material, irrespective of the renderer."""
    out = []

    def compare(group, label, pair, values):
        present = [row for row in values if row.get(label) is not None]
        out.append(dict(series=group, field=label, comparator=pair,
                        populated=len(present), paired=sum(row.get(pair) is not None for row in present)))

    alt = read("alt/alt.json")["series"]
    for kind, pair in [("daily", "day_yoy"), ("weekly", "wk_yoy"), ("level", "yoy_diff")]:
        compare("alt " + kind, "value", pair, [p["latest"] for p in alt if p["kind"] == kind])
    flows = read("asiaflows/asiaflows.json")["series"]
    for label, pair in [("last", "pct_last"), ("sum_short", "pct_short"), ("sum_mid", "pct_mid"),
                        ("sum_long", "pct_long"), ("ytd", "ytd_prev")]:
        compare("Asia flows", label, pair, flows)
    return out


def summarize(name, rows):
    print(name, Counter(r["mode"] for r in rows))
    for mode in ["baseline", "late", "missing", "delayed", "history-only"]:
        focus = [r for r in rows if r["mode"] == mode and
                 (r["subview"] == "open" or mode == "delayed")]
        print(mode, "warnings", Counter(r["tab_alert"] for r in focus))
    print("Exceptions", sum(x["exceptions"] for x in rows),
          "overflow", Counter(r["tab"] for r in rows if r["overflow_px"]),
          "invalid", Counter(r["tab"] for r in rows if r["invalid_text"]))
    print("All economies", {k: sum(x[k] for x in rows if x["mode"] == "economies")
                             for k in ["selected_rows", "dated_in_width", "checked_fields", "visible_clipped_units"]})


def check(review, pairs):
    tabs = {r["tab"] for r in review if r["mode"] == "baseline"}
    monitored = {r["tab"] for r in review if r["mode"] == "delayed"}
    assert monitored and monitored < tabs
    flows = {e["field"]: e for e in pairs if e["series"] == "Asia flows"}
    once = sum(p["n_short"] == 1 and p.get("pct_last") is not None
               for p in read("asiaflows/asiaflows.json")["series"])
    for state in ["fail", "missing", "expired"]:
        assert {r["tab"] for r in review if r["mode"] == "delayed" and r["subview"] == state} == monitored
    for mode in ["baseline", "missing", "late"]:
        assert {r["tab"] for r in review if r["mode"] == mode and r["subview"] == "open"} == tabs
    for r in review:
        assert not (r["overflow_px"] or r["exceptions"] or r["invalid_text"] or r["bad_refresh"]), r
        if r["mode"] == "missing":
            assert r["read_error_text"] == "in width", r
        if r["mode"] in ("delayed", "history-only") or r["mode"].startswith("slow-") or (
                r["mode"] in ("late", "missing") and r["tab"] in monitored):
            assert r["tab_alert"] == "in width", r
        if r["mode"] == "economies":
            assert not r["visible_clipped_units"], r
        if r["mode"] == "baseline" and r["tab"] in ("positioning", "cftc", "hybrid", "analogs") and r["subview"] != "method":
            assert r["selected_rows"] and r["dated_in_width"] == r["selected_rows"], r
        if r["mode"] == "baseline" and r["tab"] == "vol" and r["subview"] in ("open", "cross"):
            assert r["checked_fields"] and r["missing_rank_labels"] == r["unpaired_fields"], r
        if r["mode"] == "baseline" and r["tab"] == "asiaflows" and r["subview"] == "detail":
            assert r["no_prior_ytd"] and not r["legacy_ytd_fields"], r
            assert r["latest_flow_ranks"] == flows["last"]["paired"], r
            assert r["short_flow_ranks"] == once, r
            assert r["short_flow_prev"] + r["short_flow_ranks"] == flows["sum_short"]["populated"], r


def report(base, review):
    by_case = []
    gaps = []
    inputs = {}
    for name, result in [("base", base), ("review", review)]:
        rows = result["records"]
        summarize(name, rows)
        for f in result["files"]:
            key = (f["branch"], f["path"])
            assert inputs.setdefault(key, f) == f
        gaps.extend(dict(tree=name, **r) for r in countries(rows))
        by_case.extend(dict(tree=name, **r) for r in rows)
    vol = volatility(base["records"])
    assert vol == volatility(review["records"])
    assert {(r["mode"], r["tab"], r["subview"]) for r in base["records"]} == {
        (r["mode"], r["tab"], r["subview"]) for r in review["records"]}
    pairs = releases()
    check(review["records"], pairs)
    emit("coverage.csv", by_case)
    emit("country_gaps.csv", gaps)
    emit("vol_check.csv", vol)
    emit("release_checks.csv", pairs)
    emit("inputs.csv", [inputs[k] for k in sorted(inputs)])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python research/c06/ui/report.py BASE_TREE REVIEW_TREE")
    report(sweep(sys.argv[1]), sweep(sys.argv[2]))
