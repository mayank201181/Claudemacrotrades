"""Audit an evaluation using only saved predictions, specifications and summaries."""
from __future__ import annotations

import argparse
from datetime import datetime
from math import ceil
from unittest import defaultTestLoader, TextTestRunner
from pathlib import Path

import numpy as np
import pandas as pd

from evaluate import json_file, read_rows, read_lock
from inputs import ROOT, digest, verify_registry
from verify_metric import audit
from verify_development import check_development
import test_protocol


def inspect(work, cache):
    manifest = verify_registry()
    receipt, seal = json_file(work / "receipt.json"), read_lock(work)
    grid = pd.read_csv(ROOT / "candidates.csv")
    scores = pd.read_csv(work / "scores.csv", float_precision="round_trip")
    hold = scores[scores.split.eq("holdout")]
    now = pd.DataFrame(json_file(work / "nowcast.json")).set_index("target")
    detail = json_file(work / "details.json")
    parts = pd.read_csv(work / "components.csv", dtype={"coicop": str})
    variants = pd.read_csv(work / "variants.csv")
    cp = parts[parts.coicop.ne("Residual")]
    checks = []

    def check(name, ok, evidence, limitation=False):
        if not ok and not limitation:
            raise ValueError(f"{name} failed. {evidence}")
        checks.append((name, "PASS" if ok else "FAIL", evidence))

    times = [manifest["registered_utc"], *[receipt[k + "_utc"] for k in (
        "development_started", "development_completed", "holdout_started", "holdout_completed")]]
    check("frozen registry", len(grid) == manifest["grid_rows"] and
          grid.role.ne("benchmark").sum() == manifest["non_benchmarks"],
          f"{len(grid)} model-target rows. Definitions, candidates and both maps byte-verified against manifest.json.")
    check("registration precedes scoring", all(datetime.fromisoformat(a) < datetime.fromisoformat(b)
          for a, b in zip(times, times[1:])), " < ".join(times))
    check("development lock", all(receipt[k] == v for k, v in seal.items()) and
          seal["development_winners"] == json_file(ROOT / "development_lock.json")["development_winners"],
          "Verified code and development ledger digests. Winners fixed before holdout.")
    check("holdout ledger", all(digest(work / f) == h for f, h in receipt["holdout_files"].items()) and
          (work / "holdout.started").read_text().strip() == receipt["holdout_started_utc"] and
          (work / "development.started").read_text().strip() == receipt["development_started_utc"],
          "Single exclusive start marker. One forward pass. Immutable ledger digest " +
          receipt["holdout_files"]["holdout.csv"])
    check("input provenance", len(manifest["inputs"]) == 76 and all(
          digest(cache / name) == pin["sha256"] for name, pin in manifest["inputs"].items()),
          "All 76 public downloads, including the staging README, checked at ingestion. MM22 stops in January 2025.")
    tests = TextTestRunner().run(defaultTestLoader.loadTestsFromModule(test_protocol))
    check("synthetic protocol checks", tests.wasSuccessful() and tests.testsRun == 5,
          "Five tests using fabricated data including 41 calendar origins.")
    count, blanks, fallbacks, gap = check_development(cache, work / "development.csv", ROOT / "code")
    check("independent development reconstruction", count == receipt["development_rows"] and gap < 1e-9,
          f"{count-blanks} numeric forecasts and {blanks} unavailable seasonal payroll comparisons. "
          f"{fallbacks} AR fallbacks. Maximum absolute discrepancy {gap:.3g}. Development only.")
    past, future = (read_rows(work / f"{part}.csv") for part in ("development", "holdout"))
    check("date separation", len(past) == count and len(future) == receipt["holdout_rows"] and
          str(past.origin.max()) == "2023-12" and str(future.origin.min()) == "2024-01" and
          str(future.origin.max()) == "2026-10",
          f"Last development month 2023-12. First test month 2024-01. {len(future)} test rows before pairing.")
    check("complete release grid", set(now.index) == set(grid.target[grid.role.eq("primary")]) and
          len(now) == 16 and len(variants) == len(grid) and len(scores) == 5*len(grid),
          f"{len(now)} release forecasts. {len(variants)} live rows. {len(scores)} model-sample rows.")
    verified = audit(work, work / "scores.csv", ROOT / "candidates.csv")
    check("independent metric replication", verified == len(scores),
          f"All {verified} rows checked from saved ledgers. Alternate Bartlett moving sums, "
          "incomplete beta probabilities and direct BH calculation. Tolerance 1e-8.")
    lengths = hold[hold.role.eq("primary")].set_index("target").n
    check("holdout endpoints", all(lengths[k] == (33 if k.startswith("awe_") or k == "unemployment" else 34)
          for k in lengths.index if k not in ("paye_flash", "paye_revision")),
          "33 pay and unemployment windows, 34 CPI and claimant prints. PAYE coverage reported separately.")
    check("pandemic exclusion", all(
        int(scores.loc[(scores.target == "cpi_yoy") & (scores.model == "drivers") &
                       (scores.split == split), "n"].iloc[0]) == n for split, n in
        [("development", 144), ("development_ex", 124), ("holdout", 34), ("full", 178), ("full_ex", 158)]),
        "20 scored months removed from the long windows. Holdout is unaffected.")
    check("class coverage", len(cp) == 85 and cp.coicop.is_unique and
          abs(cp.weight.sum()-1000) < .01 and abs(cp.share.sum()-1) < 1e-9,
          "85 disjoint classes in 12 divisions. Every annual basket passed division and special aggregate checks.")
    reconciled = []
    for sector, a in detail["cpi"]["anchors"].items():
        col = ("" if sector == "cpi" else sector + "_") + "delta_pp"
        reconciled.append(abs(a["prior_yoy"] + parts[col].sum() - now.at[sector + "_yoy", "value"]))
    check("annual bridges", max(reconciled) < 1e-8, f"Max difference after rounding exports {max(reconciled):.3g} pp.")
    check("monthly bridge", abs(cp.monthly_pp.sum() - now.at["cpi_mom", "value"]) < 1e-8,
          "Sum of class MoM contributions equals headline NSA monthly forecast.")
    pump = detail["cpi"]["fuel"]
    check("price timing", [pump["prior_quote"], pump["quote"]] == ["2026-10-12", "2026-11-16"],
          "Last weekly prices through the assumed October 13 and November 17 Tuesdays. December is excluded.")
    for key in ("awe_whole", "awe_private"):
        b = detail[key]
        check(key + " bridge", all(abs(b[f"forecast_{n}m"] - now.at[f"{key}_{n}m", "value"]) < 1e-8
              for n in (1, 3)), "Three-month and incoming single-month pay forecasts agree with saved wage bridge.")
    rt = detail["payroll"]
    g = sum(rt["components_k"].values())
    check("RTI forecast identities", abs(now.at["paye_flash", "value"] - g + rt["bias_k"]) < 1e-8 and
          abs(2*now.at["paye_revision", "value"] - g + rt["last_flash"] - rt["bias_k"]) < 1e-8,
          "Region sum, bias shrinkage and revision to the prior change reconcile.")
    check("bands", ((now.lo68 < now.value) & (now.value < now.hi68)).all() and
          np.allclose(now.value, (now.lo68+now.hi68)/2, rtol=0, atol=1e-8),
          "Trailing bands centred on 16 forecasts. Two short PAYE series use prespecified scenario bands.")
    pool = pd.concat([past, future], ignore_index=True)
    pool = pool[~pool.origin.astype(str).between("2020-05", "2021-12")]
    for target, line in now.iterrows():
        if line.interval_method == "payroll_noise_scenario":
            w = rt["flash_width"] * (0.5 if target == "paye_revision" else 1.0)
        else:
            a = pool[pool.target.eq(target) & pool.model.eq(line.model)].sort_values("origin")
            e = sorted(abs(a.error.tail(60)))
            w = e[ceil(.68*(len(e)+1))-1]
        if abs(line.hi68 - line.value - w) > 1e-8:
            raise ValueError(f"Live band differs for {target}")
    check("live interval replication", len(now) == 16,
          "All live widths independently reconciled to saved prior errors or the two stated PAYE scenarios.")
    check("holdout labels", all(
          now.at[r.target, "label"] == ("NO EDGE" if r.rmse >= r.best_rmse else
                                        "EDGE" if r.dm_p < .1 else "WATCH")
          for r in hold[hold.role.eq("primary")].itertuples()),
          "Each label compares the original primary with the minimum paired holdout RMSE including extra benchmarks.")
    check("benchmark and OOS release consistency", all(
          abs(now.at[r.target, "benchmark_forecast"] - variants.loc[
              variants.target.eq(r.target) & variants.model.eq(r.best), "forecast"].item()) < 1e-8
          and abs(now.at[r.target, "holdout_rmse"] - r.rmse) < 1e-8
          and abs(now.at[r.target, "benchmark_rmse"] - r.best_rmse) < 1e-8
          for r in hold[hold.role.eq("primary")].itertuples()),
          "Nowcast comparisons agree with live variants and summary errors.")
    check("full real-time vintage coverage", False,
          "Single-vintage AWE monthly levels, some pay targets, LFS, vacancies and regional PAYE predictors. "
          "Secondary historical calendars can be corrected. See the revision and source notes.", True)
    check("2012 onward direct RTI coverage", False, f"Only {rt['flash_available']} early changes and "
          f"{rt['revisions_available']} estimated revisions. Complete-menu holdout n={lengths['paye_flash']} "
          f"and {lengths['paye_revision']}. Proxy is scored separately.", True)
    check("exact historical CPI collection dates and policy vintages", False,
          "Tuesday and half-term dates approximated. Effective tariff and duty dates reconstructed. "
          "Complete original announcement timestamps and unit-rate mixes unavailable.", True)
    return pd.DataFrame(checks, columns=["check", "status", "evidence"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    args = parser.parse_args()
    table = inspect(args.work, args.cache)
    table.to_csv(args.work / "checks.csv", index=False)
    print(table[["check", "status"]].to_string(index=False))
