"""Aggregate nullable diffs. Verify every public table join without importing publisher logic."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import talib

from compare import ROOT, DAYS, SEED, Diff, catalogue, dump, load, sha, votes

FIELDS = ["checked", "paired", "missing_mismatch", "different", "max_abs", "first_difference"]


def grade_from_statistics(row):
    """Apply the registered gates to frozen statistics. Refuse to infer a placebo."""
    def n(column):
        return float(row.get(column) or "nan")
    if n("is_mean") > 0 and n("oos_mean") > 0:
        if n("q") < .1 and n("oos_n") >= 30 and n("oos_net") > 0:
            raise ValueError("PASS needs original matched placebo data")
        if n("q") < .1 and 0 < n("oos_n") < 30 or .1 <= n("q") < .2:
            return "WATCH"
    return "NO EDGE"


def verify_snapshot(snapshot, idx, book):
    # These published references are static, independent of the trailing candles.
    # Recheck the exact frozen lookup and its suppression when not assessed.
    stats = ROOT / "technicals/base_rates.csv"
    with stats.open(encoding="utf8") as f:
        frozen = {(r["asset"], r["signal"], r["timeframe"], r["direction"]):r for r in csv.DictReader(f)}
    diff = Diff()
    lookups = Counter()
    unfrozen = set()
    tables = {s["id"]:load(snapshot/"indicator-studies"/(s["id"]+".json")) for s in book["studies"]}
    live, ended = [], []
    for item in idx["assets"]:
        asset = item["id"]
        full = load(snapshot/"assets"/(asset+".json"))
        cert = load(snapshot/"indicator-assets"/(asset+".json"))
        diff.where = asset
        diff.add("A49.build_id", idx["build_id"], full["build_id"])
        diff.add("A51.build_id", book["build_id"], cert["build_id"])
        kind = item["instrumentType"]
        if kind == "spot_fx":
            diff.add("FX.quote/base", f"{asset[3:]}/{asset[:3]}", item["unit"])
        if kind in {"yield", "fitted_yield", "curve_spread", "par_swap_rate", "sdr_print_median"}:
            diff.add("yield.bp", "bp", item["unit"])
        for sid, sheet in tables.items():
            diff.add("A51.transposed", cert["rows"][sid], sheet["rows"][asset])
        for tf in ("D","W"):
            scored = votes({k:v[tf] for k,v in cert["rows"].items()}, book["studies"])
            for field, value in scored.items():
                diff.add("confluence."+field, value, book["confluence"][tf][asset][field])
            status = item["status" if tf == "D" else "weeklyStatus"]
            for i, code, kind, _, direction in catalogue(tf):
                line = full["rows"][i]
                cat = idx["catalog"][i]
                diff.add("A49.catalogue", (i, direction, tf), (line[0], cat["direction"], cat["timeframe"]))
                frozen_row = frozen.get((asset, code, tf, direction), {})
                if not frozen_row:
                    unfrozen.add(asset)
                lookups["frozen" if frozen_row else "unassessed"] += 1
                for n, col in enumerate(("is_n", "is_hit", "is_mean", "q", "oos_n", "oos_hit", "oos_mean"), 3):
                    x = frozen_row.get(col)
                    diff.add("frozen."+col, float(x) if x else None, line[n])
                diff.add("frozen.label", grade_from_statistics(frozen_row), line[10])
                if frozen_row:
                    diff.add("frozen.lookup_label", frozen_row["label"], line[10])
                if status != "fresh":
                    diff.add("A49.stale_live_age_marker", (None, None, None), (line[1],line[2],line[-1]))
                if line[1] or line[-1] == "ended":
                    group = live if line[1] else ended
                    group.append([asset, i, line[2], *line[7:]])
    def sorted_rows(rows):
        return sorted(rows, key=lambda r:(r[5] is None, -(r[5] or 0), r[0], r[1]))
    diff.where = "index"
    diff.add("A49.live", sorted_rows(live), idx["live"])
    diff.add("A49.ended", sorted_rows(ended), idx["ended"])
    brief = load(snapshot/"brief.json")
    diff.add("brief.build_id", idx["build_id"], brief["build_id"])
    diff.add("brief.as_of", idx["as_of"], brief["as_of"])
    for grade, limit in (("PASS",15),("WATCH",5)):
        wanted = []
        for row in sorted_rows(live):
            if row[6] != grade:
                continue
            cat = idx["catalog"][row[1]]
            wanted.append(dict(asset=row[0], signal=cat["name"], timeframe=cat["timeframe"],
                               direction=cat["direction"], bars_since=row[2], oos_n=row[3], hit=row[4],
                               mean_r=row[5], stop_atr=row[7], target_atr=row[8], label=grade))
        actual = [{k:v for k,v in entry.items() if k != "reading"} for entry in brief[grade.lower()]]
        diff.add("brief."+grade, wanted[:limit], actual)
    for tf, status in (("D", "status"),("W", "weeklyStatus")):
        eligible = [a["id"] for a in book["assets"] if a[status] == "fresh"]
        for key in book["leaders"][tf]:
            def score(asset):
                r = book["confluence"][tf][asset]
                s = r[key] if key.startswith("fresh") else r["net"] * (1 if key == "bull" else -1)
                return -s, -r["fresh"], -abs(r["net"]), asset
            top = sorted((a for a in eligible if score(a)[0] < 0), key=score)[:20]
            diff.add("A51.leaders."+key, top, book["leaders"][tf][key])
    return dict(frozen_hash=sha(stats), lookup_rows=lookups, no_frozen_lookup=sorted(unfrozen),
                min_q=min(float(r["q"]) for r in frozen.values() if r["q"]),
                assets=len(idx["assets"]), studies=len(tables), signal_rows_per_asset=len(idx["catalog"]),
                fields={k:dict(zip(FIELDS,v)) for k,v in sorted(diff.rows.items())})


def add_counts(store, key, obs):
    acc = store.setdefault(key, [0,0,0,0,None,""])
    for i in range(4):
        acc[i] += obs[i]
    if obs[4] is not None:
        acc[4] = max(acc[4] or 0, obs[4])
    if obs[-1] and not acc[-1]:
        acc[-1] = obs[-1]


def aggregate(snapshot, raw, tmp, out):
    out.mkdir(exist_ok=True, parents=True)
    idx, book = load(snapshot/"index.json"), load(snapshot/"indicators.json")
    receipts = load(tmp/"_receipt.json")
    assert receipts["steps"] == DAYS and receipts["snapshot"] == idx["build_id"]
    assert receipts["indicators"] == book["build_id"]
    source = {}
    for file in (raw.parent/"native/acquired.csv", raw.parent/"official/coverage.csv"):
        if file.exists():
            source.update({r["asset"]:r.get("source", "") for r in csv.DictReader(file.open())})
    base = verify_snapshot(snapshot, idx, book)
    counts = Counter()
    grouped, diagnostics, rows = {}, {}, []
    discrepancies, changes = [], []
    for meta in sorted(book["assets"], key=lambda r:r["id"]):
        asset = meta["id"]
        record = {"asset":asset, "group":meta["group"], "source":source.get(asset,""),
                  "branch_D":meta["daily"], "branch_W":meta["weekly"]}
        file = tmp/(asset+".json")
        feed = raw/(asset+".csv")
        if not file.exists():
            if not feed.exists():
                record["status"] = "no_retrieval"
            elif not meta["daily"]:
                record["status"] = "no_release_bar"
            elif len(pd.read_csv(feed)) < DAYS:
                record["status"] = "short_history"
            else:
                raise ValueError("missing replay: "+asset)
            rows.append(record)
            continue
        tested = load(file)
        assert tested["sha256"] == sha(feed), asset+" changed input"
        record.update(status="replayed", input_sha256=tested["sha256"])
        if "calendar" in tested:
            record.update({"W_"+k:v for k,v in tested["calendar"].items()})
        for tf, frame in tested["frames"].items():
            for k in ("first","last","bars","cuts"):
                record[tf+"_"+k] = frame[k]
            counts[tf+"_assets"] += 1
            counts[tf+"_full_windows"] += int(frame["cuts"] == DAYS)
            counts[tf+"_cuts"] += frame["cuts"]
            for scope in ("replay","snapshot"):
                parts = frame[scope]
                if not parts:
                    continue
                prefix = tf+"_"+scope
                counts[prefix+"_assets"] += 1
                record[prefix+"_checked"] = sum(z[0] for z in parts.values())
                record[prefix+"_different"] = sum(z[3] for z in parts.values())
                counts[scope+"_checked"] += record[prefix+"_checked"]
                counts[scope+"_different"] += record[prefix+"_different"]
                counts[scope+"_paired"] += sum(z[1] for z in parts.values())
                counts[scope+"_missing_mismatch"] += sum(z[2] for z in parts.values())
                for key, vals in parts.items():
                    add_counts(grouped, (key,prefix), vals)
                    group = key.split(".")[0]
                    if group == "A51":
                        group += "."+key.split(".")[2]
                    elif key.startswith("A49.signal"):
                        group = "A49.signal"
                    add_counts(diagnostics, prefix+"."+group, vals[:4]+[None,vals[-1]])
                    if scope=="snapshot" and vals[3] and (
                        key.endswith((".state",".flags",".net")) or key.startswith("A49.signal.")):
                        changes.append({"asset":asset,"frame":tf,"date":frame["last"],"field":key,
                                        "different":vals[3],"missing_mismatch":vals[2]})
                    if scope=="replay" and vals[3]:
                        discrepancies.append({"frame":tf, "field":key, **dict(zip(FIELDS, vals))})
        rows.append(record)
    merged = defaultdict(dict)
    for (field, prefix), vals in sorted(grouped.items()):
        merged[field].update({prefix+"_"+k:v for k,v in zip(FIELDS, vals)})
    checks = base.pop("fields")
    counts["static_checked"] = sum(v["checked"] for v in checks.values())
    counts["static_different"] = sum(v["different"] for v in checks.values())
    pd.DataFrame.from_dict(checks, orient="index").rename_axis("field").to_csv(out/"static_checks.csv")
    pd.DataFrame.from_dict(diagnostics, orient="index", columns=FIELDS).sort_index().drop(
        columns="max_abs").rename_axis("group").to_csv(out/"by_group.csv")
    pd.DataFrame(changes).to_csv(out/"direction_exceptions.csv", index=False)
    summary = {"seed":SEED,"technical_release":idx["snapshot_utc"],"ta_lib":talib.__version__,
               "inputs":receipts, "static_checks":base, "totals":counts, "replay_differences":discrepancies}
    dump(out/"summary.json", summary)
    table = pd.DataFrame.from_dict(merged, orient="index").sort_index().rename_axis("field")
    table.to_csv(out/"max_diffs.csv", float_format="%.9g")
    pd.DataFrame(rows).to_csv(out/"coverage.csv", index=False, float_format="%.12g")
    print(dict(counts))
    print("Replay discrepancies", discrepancies[:15])
    print("Static mismatches", {k:v["different"] for k,v in checks.items() if v["different"]})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("snapshot", "bars", "scratch", "out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    aggregate(args.snapshot, args.bars, args.scratch, args.out)
