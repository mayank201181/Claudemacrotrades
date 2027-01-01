"""Compare the owner-requested correction with the already committed experiment.

Use --capture only to re-extract the immutable audit inputs from commit 4778297.
A normal rebuild needs just the small before_correction files alongside the code.
"""
from __future__ import annotations

import argparse
import csv
import gzip
from hashlib import sha256
from io import BytesIO
import json
import subprocess

import numpy as np
import pandas as pd

from panel import ROOT, WORK
from switches import RAW_FRONT, large_dates, touches

BEFORE = ROOT / "before_correction"
ORIGINAL = "4778297ddc7a40207b5a729ccc56be8eac90caad"
MARGINS = (("", ROOT), ("one_atr_", ROOT / "one_atr"))
GZIP = {"method": "gzip", "mtime": 0, "compresslevel": 6}


def original(folder, name):
    path = (folder/name).relative_to(ROOT.parents[1])
    return subprocess.check_output(["git", "show", f"{ORIGINAL}:{path}"], cwd=ROOT)


def ledger_hash(rows):
    # All identifying and non-return columns through first45, including end,
    # confirmation, censoring, proxy flags, records and first eligible dates.
    digest = sha256()
    for item in rows:
        digest.update((",".join(item)+"\n").encode())
    return digest.hexdigest()


def capture():
    snapshot = dict(commit=ORIGINAL, panels={})
    for prefix, folder in MARGINS:
        assert original(folder, "primary.csv") == (BEFORE/(prefix+"primary.csv")).read_bytes()
        panel = snapshot["panels"][prefix] = {}
        for name in ("rarity.csv", "class_rarity.csv", "sensitivity_rarity.csv.gz", "hazard.csv"):
            panel[name] = sha256(original(folder, name)).hexdigest()
        f = pd.read_csv(BytesIO(original(folder, "stays.csv")), dtype=str, na_filter=False)
        constant = f.loc[:, :"first45"]
        panel["fixed_fields"] = list(constant)
        panel["fixed_sha256"] = ledger_hash(constant.itertuples(index=False, name=None))
        panel["n"] = len(f)
        panel["outcomes"] = list(f.loc[:, "start_s2":])
        metals = f[f.market.isin(RAW_FRONT)]
        metals.to_csv(BEFORE/(prefix+"metal_stays.csv.gz"), index=False, compression=GZIP)
        b = pd.read_csv(BytesIO(gzip.decompress(original(folder, "market_bounce.csv.gz"))),
                        dtype=str, na_filter=False)
        b[b.market.isin(RAW_FRONT)].to_csv(BEFORE/(prefix+"metal_bounce.csv.gz"),
                                          index=False, compression=GZIP)
    old = json.loads(original(ROOT, "today.json"))
    snapshot["coverage"] = old["coverage"]
    snapshot["ages"] = age_summary(old)
    # Preserve the return-dependent old evidence alongside the old card outcomes.
    for r in old["markets"]:
        if r["market"] in RAW_FRONT:
            snapshot[r["market"]] = {k: r[k] for k in ("seasonality", "analogs", "momentum", "volatility")}
    (BEFORE/"fingerprints.json").write_text(json.dumps(snapshot, indent=2, sort_keys=True)+"\n")


def age_summary(doc):
    def line(s):
        keys = ("side", "age", "closes_outside", "start", "rank", "prior_n", "prior_reached")
        return {key: [z[k] for k in keys] for key, z in s["zones"].items()}
    return {r["market"]: [r["interesting"], r["list_rank"], line(r), line(r["one_margin"]),
                          line(r["reference"])] for r in doc["markets"]}


def amend_stays(prefix, folder, audit):
    for name in ("rarity.csv", "class_rarity.csv", "sensitivity_rarity.csv.gz", "hazard.csv"):
        assert sha256((folder/name).read_bytes()).hexdigest() == audit[name], name
    check = pd.read_csv(BEFORE/(prefix+"metal_stays.csv.gz"), dtype=str, na_filter=False)
    fixed, outcomes = audit["fixed_fields"], audit["outcomes"]
    # Use strings to keep every original result's published precision unchanged.
    path = folder/"stays.csv"
    s = pd.read_csv(path, na_filter=False, dtype=str)[fixed+outcomes]
    assert len(s) == audit["n"]
    assert ledger_hash(s[fixed].itertuples(index=False, name=None)) == audit["fixed_sha256"]
    ix = s.market.isin(RAW_FRONT)
    pd.testing.assert_frame_equal(s.loc[ix, fixed].reset_index(drop=True), check[fixed])
    for key in outcomes:
        s["adjusted_check_"+key] = ""
        s.loc[ix, "adjusted_check_"+key] = check[key].to_numpy()
    days = pd.read_csv(WORK/"bars"/"BRENT.csv", usecols=["date"]).date.tolist()
    calendar = {day: i for i, day in enumerate(days)}
    large = large_dates()

    def risks(row):
        dates = set()
        for key in ("start", "end", "confirmed_on", "first5", "first10", "first20",
                    "first21", "first41", "first45"):
            stamp = row[key]
            if stamp:
                i = calendar[stamp]
                # This column is a conservative index to all displayed and
                # background windows. Precise fields are in the card archive.
                dates.update(touches(large, days[max(0, i-60)], days[min(i+60, len(days)-1)]))
        dates.update(touches(large, row.start, row.last_inside))
        return " ".join(sorted(dates))

    s["brent_switch_dates"] = ""
    use = s.market == "BRENT"
    s.loc[use, "brent_switch_dates"] = s[use].apply(risks, axis=1)
    s.to_csv(path, index=False)
    print(folder.name, len(s), "all fixed stay fields match,", len(check), "metal cases compared")

    # Align native and scaled raw and adjusted estimates on identical case dates.
    check = pd.read_csv(BEFORE/(prefix+"metal_bounce.csv.gz"), dtype=str, na_filter=False)
    key = ["market", "side", "period", "k", "h"]
    now = pd.read_csv(folder/"market_bounce.csv.gz", dtype=str, na_filter=False)
    now = now[now.market.isin(RAW_FRONT)].copy()
    pd.testing.assert_frame_equal(now[key+["n"]].reset_index(drop=True), check[key+["n"]])
    compare = now.merge(check, how="inner", on=key, suffixes=("", "_adjusted_check"), validate="one_to_one")
    compare.to_csv(folder/"metal_bounce_check.csv.gz", index=False, compression=GZIP)


def case_checks(folder, details):
    path = folder/"primary_dates.csv.gz"
    df = pd.read_csv(path, dtype=str, na_filter=False)
    # Running the check more than once must produce the same columns.
    df = df.drop(columns=[k for k in df if k.startswith(("adjusted_check_", "brent_"))])
    metals = df.market.isin(RAW_FRONT)
    idx = pd.MultiIndex.from_frame(df.loc[metals, ["market", "entry"]])
    matched = details.loc[idx]
    for h in (2, 5, 10):
        for key, field in [(f"move{h}", f"move{h}_pct"), (f"s{h}", f"s{h}")]:
            np.testing.assert_allclose(pd.to_numeric(df.loc[metals, key]), matched["raw_"+field],
                                       rtol=1e-6, atol=1e-7, equal_nan=True)
            df["adjusted_check_"+key] = ""
            df.loc[metals, "adjusted_check_"+key] = matched["adjusted_check_"+field].map(
                lambda z: "" if pd.isna(z) else format(z, ".8g")).to_numpy()
    days = pd.read_csv(WORK/"bars"/"BRENT.csv", usecols=["date"]).date.tolist()
    calendar = {day: i for i, day in enumerate(days)}
    large = large_dates()
    for field in ("scale60", "move2", "move5", "move10"):
        df["brent_"+field] = ""
    for j in df.index[df.market == "BRENT"]:
        d = df.at[j, "entry"]
        i = calendar[d]
        if i >= 60:
            df.at[j, "brent_scale60"] = " ".join(touches(large, days[i-60], d))
        for h in (2, 5, 10):
            if i+h < len(days):
                df.at[j, f"brent_move{h}"] = " ".join(touches(large, d, days[i+h]))
    df.to_csv(path, index=False, compression=GZIP)


def display():
    panels, lines = [], [
        "# The same 18 tests before and after the data correction", "",
        "The [dated correction](data_correction.md) changed the three metal futures return paths and their volatility scales after the first run. The [frozen definitions](frozen.md), grade gates, common shifts and all other histories stayed fixed. Each column below uses the [public panel from 1975](data_sources.csv) through 24 December 2026. Some exit ranges are estimated. A positive gap favours the first arm after each entry's own market drift is removed.", "",
        "**B** compares day 45 with day 1. **C** compares the five-day average with the previous bar, paired from age 21. **E** compares seasonal support with other observed stays from age 21. Numbers after each letter and side are sessions ahead. First entry years are in the full [before and after CSV](primary_before_after.csv).", "",
        "## Main · 0.5 ATR", "",
        "Before uses the estimated overnight splice. After uses raw metal fronts including carry. The gap is in percentage points. Changes use basis points of probability. Each p uses 2,000 common rotations, each q adjusts the same 18 comparisons. The two runs describe one experiment.", "",
        "| Test | Before n A / B | After n A / B | Before gap | After gap | Δ bp | Before p / q | After p / q | Grade before → after |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    idx = ["test", "side", "h"]
    for prefix, folder in MARGINS:
        old = pd.read_csv(BEFORE/(prefix+"primary.csv")).set_index(idx)
        new = pd.read_csv(folder/"primary.csv").set_index(idx)
        assert len(old) == len(new) == 18 and old.index.equals(new.index)
        frame = old.add_prefix("before_").join(new.add_prefix("after_"))
        frame["change_bp"] = 10000*(new.effect-old.effect)
        frame.insert(0, "margin", new.margin)
        panels.append(frame)
        if prefix:
            lines.extend(["", "## Check · 1 ATR", "",
                "The check is descriptive. It adds no p values or grades.", "",
                "| Comparison | Before n A / B | After n A / B | Before gap | After gap | Δ bp |",
                "|---|---:|---:|---:|---:|---:|"])
        for key, a in old.iterrows():
            b = new.loc[key]
            pair = lambda z: f"{z.n_a:,} / {z.n_b:,}"
            fields = [" · ".join(map(str, key)), pair(a), pair(b), f"{100*a.effect:+.3f}",
                      f"{100*b.effect:+.3f}", f"{10000*(b.effect-a.effect):+.2f}"]
            if not prefix:
                fields += [f"{a.p:.4f} / {a.q:.4f}", f"{b.p:.4f} / {b.q:.4f}", f"{a.grade} → {b.grade}"]
            lines.append("| "+" | ".join(fields).replace("-", "−")+" |")
    pd.concat(panels).to_csv(ROOT/"primary_before_after.csv", float_format="%.10g")
    lines.extend(["", "[Earlier main results](before_correction/primary.csv) · [Corrected main results](primary.csv) · [Earlier check](before_correction/one_atr_primary.csv) · [Corrected check](one_atr/primary.csv) · [Verdict](verdict.md)"])
    (ROOT/"primary_before_after.md").write_text("\n".join(lines)+"\n")


def compare():
    baseline = json.loads((BEFORE/"fingerprints.json").read_text())
    doc = json.loads((ROOT/"today.json").read_text())
    assert doc["coverage"] == baseline["coverage"]
    assert age_summary(doc) == baseline["ages"]
    details = pd.read_csv(ROOT/"metals_move_check.csv.gz").set_index(["market", "date"])
    for prefix, folder in MARGINS:
        amend_stays(prefix, folder, baseline["panels"][prefix])
        case_checks(folder, details)
    display()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--capture", action="store_true", help="Extract prior inputs once from immutable git commit")
    if p.parse_args().capture:
        capture()
    else:
        compare()
