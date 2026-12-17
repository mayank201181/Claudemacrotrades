"""Render the CPI month table and scorecards using only saved comparison files."""
from __future__ import annotations

import argparse
from decimal import Decimal as D, ROUND_HALF_UP
import json
import re
import xml.etree.ElementTree as ET

from chart import render
from common import ROOT, expect, read_csv, registry, sha

NAMES = {"cpi_yoy": "Headline CPI", "core_yoy": "Core CPI", "services_yoy": "Services CPI",
         "awe_whole_3m": "Regular pay 3m", "unemployment": "LFS unemployment",
         "claimant_change": "Claimant change"}
SPLIT = {"dev": "Dev", "holdout": "Holdout", "full": "Full"}


def value(x, places=3, signed=False):
    if x == "":
        return "—"
    num = D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP)
    if not num:
        return format(abs(num), "f")
    return (("+" if signed and num > 0 else "")+format(num, "f")).replace("-", "−")


def prob(x):
    return "<0.001" if x and D(x) < D("0.001") else value(x)


def pct(x):
    return "—" if x == "" else value(D(x)*100, 1)+"%"


def paired(r, what):
    if not int(r["n"]):
        return "—"
    fmt = pct if what == "accuracy" else value
    return " / ".join(fmt(r[v+"_"+what]) for v in ("model", "consensus"))


def hits(r, prefix=""):
    total = int(r[prefix+"n"])
    return f'{r[prefix+"hits"]}/{total} ({pct(r[prefix+"rate"])})' if total else "—"


def table(lines):
    lines = list(lines)
    n = len(lines[0])
    expect(all(len(r) == n for r in lines), "Misaligned table")
    lines.insert(1, ["---"]+["---:"]*(n-1))
    return "\n".join("| "+" | ".join(x)+" |" for x in lines)


def forecast_table(values, detailed=False):
    first = ["Target", "n", "Pre", "MAE", "RMSE", "DM p", "Exact", "Direction"]
    if detailed:
        first[5:5] = ["DM"]
    result = [first]
    for r in values:
        fields = [NAMES[r["target"]], r["n"], r["pre_release_n"], paired(r,"mae"), paired(r,"rmse"),
                  prob(r["dm_p"]), paired(r,"accuracy"), hits(r,"gap005_")]
        if detailed:
            fields[5:5] = [value(r["dm"], 2)]
        result.append(fields)
    return table(result)


def gap_table(values):
    rows = [["Target", "Gap ≥", "n", "Hits / n", "Flat", "Mean surprise", "Binomial p"]]
    for r in values:
        for cut, key in [("0.10", "gap010_"), ("0.20", "gap020_")]:
            rows.append([NAMES[r["target"]], cut, r[key+"n"], hits(r, key), r[key+"flats"],
                         value(r[key+"mean_surprise"], 3, True), prob(r[key+"binom_p"])])
    return table(rows)


def scorecard(scores, timing, claims):
    out = ["# C02b · Paired comparisons",
           "[Takeaways](results.md) · [Month by month](monthly.csv) · [CPI holdout](holdout.svg) · "
           "[All primary numbers](scores.csv) · [Timing and source tests](timing_sensitivity.csv)",
           "Read each pair as **model / consensus**. MAE, RMSE and surprise are in percentage points, "
           "except claimant change in thousands. **Pre** is the number of selected pre-release quotes. "
           "DM is positive when C02 has lower squared error. All p-values are two-sided. "
           "Exact is the percentage matching the print to one decimal.",
           "Direction uses an absolute unrounded gap ≥ 0.05. The two larger cutoffs below are also "
           "inclusive. A flat print relative to consensus counts as a miss. Mean surprise is signed "
           "actual minus consensus. A dash means undefined. Every n counts matched reference months.",
           "The exclusion removes May 2020 through December 2021. April 2020 stays in both samples. "
           "That month claimant change printed +856.5k versus +675.0k expected. "
           "The two holdout windows coincide and appear separately in the CSV.",
           "## Holdout by snapshot time",
           "CPI only has pre-release quotes for part of the period. The same-lead rows match the "
           "December forecast horizon, 16:06 UTC two calendar days before CPI and one before labour. "
           "The latest quotes can be minutes from release. The full historical archive comparison "
           "uses the same backfile priorities for all months. All five alternative panels appear "
           "in [timing_sensitivity.csv](timing_sensitivity.csv)."]
    for panel, name in [("same_lead", "Same lead as C02"), ("pre_only", "Latest before release"),
                        ("archive", "Historical archives")]:
        out.extend(["### "+name, forecast_table([x for x in timing if x["panel"] == panel
                    and x["split"] == "holdout" and x["window"] == "all"], True)])
    for split, name in [("holdout", "Holdout · January 2024 onward"), ("dev", "Development · 2012–23"),
                        ("full", "Full · January 2012 onward")]:
        out.append("## "+name)
        for window, subtitle in [("all", "All eligible months"), ("ex_pandemic", "Excluding the pandemic window")]:
            values = [r for r in scores if r["split"] == split and r["window"] == window]
            expect(len(values) == len(NAMES), "Missing scores")
            out.extend(["### "+subtitle, forecast_table(values, True), gap_table(values)])
    out.extend(["## Claimant change at wider thresholds",
                "The common numerical thresholds above are tiny for a series in thousands. "
                "The table below measures disagreement at 5k, 10k and 20k. "
                "See [claimant_thresholds.csv](claimant_thresholds.csv) for flat exclusions."])
    rows = [["Split", "Window", "Gap ≥", "n", "Hits / n", "Mean surprise (k)", "Binomial p"]]
    for r in claims:
        rows.append([SPLIT[r["split"]], "All" if r["window"] == "all" else "Ex pandemic",
                     r["threshold_k"]+"k", r["n"], hits(r), value(r["mean_surprise"], 2, True),
                     prob(r["binom_p"])])
    out.append(table(rows))
    return "\n\n".join(out)+"\n"


def replace(body, key, block):
    start, end = f"<!-- begin {key} -->", f"<!-- end {key} -->"
    pattern = re.escape(start)+".*?"+re.escape(end)
    updated, count = re.subn(pattern, lambda _: start+"\n"+block+"\n"+end, body, flags=re.S)
    expect(count == 1, f"Missing or duplicate marker {key}")
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    registry()
    receipt = json.loads((ROOT/"receipt.json").read_bytes())
    for filename, spec in receipt["outputs"].items():
        expect(sha((ROOT/filename).read_bytes()) == spec["sha256"], f"Output changed {filename}")
    scores, timing, claims, history = (read_csv(ROOT/(k+".csv"))
                                      for k in ("scores", "timing_sensitivity", "claimant_thresholds", "monthly"))
    hold = [r for r in scores if r["split"] == "holdout" and r["window"] == "all"]
    cpi = [r for r in hold if r["target"].endswith("_yoy")]
    result = replace((ROOT/"results.md").read_text(), "holdout", forecast_table(hold))
    result = replace(result, "gaps", gap_table(cpi))
    chart = render(history, scores)
    ET.fromstring(chart)
    for file, content in [("results.md", result), ("scorecard.md", scorecard(scores, timing, claims)),
                          ("holdout.svg", chart)]:
        if args.check:
            expect((ROOT/file).read_bytes() == content.encode(), f"Changed report {file}")
        else:
            (ROOT/file).write_bytes(content.encode())
        print(file, sha(content.encode()))


if __name__ == "__main__":
    main()
