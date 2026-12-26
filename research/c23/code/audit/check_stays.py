"""Cross-check detailed cards against independent episode ledger."""

import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def same(got, want, label):
    assert got == want, (label, got, want)


count = Counter()


def validate(rows, ledger, m):
    for row in rows:
        market = row["market"]
        item = row if m == 0.5 else row["one_margin"]
        for key, z in item["zones"].items():
            if not z["age"]:
                continue
            side = z["side"]
            N = z["age"]
            name = f"{m} {market} {key} {side}"
            spells = ledger[market, key, side]
            open_now = [s for s in spells if s["end_type"] == "open" and s["last_inside"] == row["as_of"]]
            same(len(open_now), 1, name + " current")
            current = open_now[0]
            for k in ("start", "age", "closes_outside"):
                same(str(z[k]), current[k], name + " " + k)
            same(int(z["proxy_used"]), int(current["proxy_atr"]), name + " proxy today")
            count["live"] += 1
            target = item if item["past_signal"] == key else z
            for start, scope in (("0000", target), ("2000", target["since_2000"])):
                cases = [s for s in spells if s["confirmed_on"] and s["start"] >= start]
                same(scope["groups"]["completed"], len(cases), name + " n")
                same(
                    scope["groups"]["using_proxy"],
                    sum(int(s["proxy_atr"]) for s in cases),
                    name + " proxy count",
                )
                reached = [s for s in cases if int(s["age"]) >= N]
                same(scope["groups"]["reached"]["n"], len(reached), name + " reached")
                by = {(s["start"], s["end"]): s for s in cases}
                for c in scope["past"]:
                    s = by[c["start"], c["end"]]
                    for k in ("confirmed_on", "closes_outside"):
                        same(str(c[k]), s[k], name + " " + k)
                    same(c["length"], int(s["age"]), name + " length")
                    same(c["proxy_used"], bool(int(s["proxy_atr"])), name + " proxy")
                    if "first" + str(N) in s:
                        same(c["entry"] or "", s["first" + str(N)], name + " entry")
                        count["fixed_threshold"] += 1
                    same(
                        c["record_held_60"],
                        None if s["lasting60"] == "" else bool(float(s["lasting60"])),
                        name + " record",
                    )
                    same(c["first_new_record"] or "", s["new_record_date60"], name + " date")
                    count["prior"] += 1
                count["windows"] += 1


def run(doc):
    for m, folder in ((0.5, ROOT), (1, ROOT / "one_atr")):
        led = defaultdict(list)
        with (folder / "stays.csv").open() as f:
            for s in csv.DictReader(f):
                led[s["market"], s["L"], s["side"]].append(s)
        validate(doc["markets"], led, m)
        print("Verified", m, dict(count), flush=True)
        led.clear()


def regimes(doc):
    keys = {}
    for row in doc["markets"]:
        for panel in (row, row["one_margin"]):
            for name, clock in list(panel["zones"].items()) + [
                (k, panel[k]) for k in ("rsi", "macd") if k in panel
            ]:
                if not clock.get("age"):
                    continue
                key = (row["market"], name, panel["margin"] if name.isdigit() else None)
                target = panel if panel["past_signal"] == name else clock
                assert (
                    key not in keys and target["groups"]["signal"] == name and target["age"] == clock["age"]
                )
                keys[key] = target
    count["regime_clocks"] = len(keys)
    count["oscillator_clocks"] = sum(k[-1] is None for k in keys)
    print(
        "Distinct market by signal and margin",
        len(keys),
        count["oscillator_clocks"],
        "oscillators",
        flush=True,
    )
    assert len(keys) == 362
    full = {}
    for k, item in keys.items():
        full[("market", *k, item["side"], str(item["age"]))] = (
            item["regime_views"],
            item["since_2000"]["regime_views"],
        )
    for cls, panels in doc["regime_classes"].items():
        for panel in panels:
            key = ("class", cls, "252", panel["margin"], panel["side"], str(panel["age"]))
            full[key] = (panel["all"], panel["since_2000"])
    count["regime_combinations"] = len(full)

    def signature(r):
        return (
            r["scope"],
            r["population"],
            r["signal"],
            float(r["margin"]) if r["margin"] else None,
            r["side"],
            r["N"],
        )

    h = Counter()
    states = {k: doc["regime_now"][k]["state"] for k in ("vix", "dollar", "curve_level")}
    with gzip.open(ROOT / "regime_cases.csv.gz", "rt") as f:
        for rec in csv.DictReader(f):
            all_three = all(rec[k] == v for k, v in states.items())
            same(int(rec["all_three"]), int(all_three), rec["population"] + rec["date"])
            count["regime_cases"] += 1
            if rec["dollar_difference"] in ("crossing", "opposite"):
                count["dollar_differences"] += 1
            key = signature(rec)
            assert key in full, key
            for k in ("vix", "dollar", "dxy", "curve_level", "curve_slope"):
                assert rec[k + "_date"] <= rec["date"]
                if not rec[k].startswith("no "):
                    assert rec[k + "_source"] and rec[k + "_date"], (key, k)
            if rec["anchor"] == "reached":
                assert rec["start"] <= rec["date"] <= rec["end"] < rec["confirmed"]
            if rec["anchor"] == "last_inside":
                assert rec["date"] == rec["end"]
            if rec["anchor"] == "confirmation":
                assert rec["date"] == rec["confirmed"]
            for cutoff in ["0000", "2000"]:
                if rec["start"] < cutoff:
                    continue
                views = ["unfiltered"] + [k for k, v in states.items() if rec[k] == v]
                if all_three:
                    views.append("all_three")
                for v in views:
                    h[key, cutoff, rec["anchor"], v] += 1
    with gzip.open(ROOT / "dollar_case_differences.csv.gz", "rt") as f:
        same(sum(1 for _ in csv.DictReader(f)), count["dollar_differences"], "all basket differences")
    for key, panels in full.items():
        for cutoff, b in zip(("0000", "2000"), panels):
            for anchor, record in b["views"].items():
                for v, summary in record.items():
                    if v == "missing":
                        continue
                    lbl = str((key, cutoff, anchor, v))
                    same(summary["n"], h[key, cutoff, anchor, v], lbl)
                    same(summary["fewer_than_ten"], summary["n"] < 10, lbl + " thin")
                    if v == "all_three":
                        same(len(summary["cases"]), summary["n"], lbl + " case n")
                    count["regime_views"] += 1
    with gzip.open(ROOT / "regime_views.csv.gz", "rt") as f:
        for rec in csv.DictReader(f):
            key = signature(rec)
            cutoff = "0000" if rec["period"] == "all" else "2000"
            same(int(rec["n"]), h[key, cutoff, rec["anchor"], rec["view"]], str(key))
            count["csv_views"] += 1
    same(count["csv_views"], count["regime_views"], "view row counts")
    print("Regime audit", dict(count), flush=True)


if __name__ == "__main__":
    doc = json.loads((ROOT / "today.json").read_text())
    run(doc)
    regimes(doc)
