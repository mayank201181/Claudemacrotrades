"""Compare the complete May TS scanners and separately ported loops to hps on the same inputs."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests/reference"))
from hps.legacy import (Leg, best_direction, calibrate_move, classify_regimes,
                        co_mover_scan, dual_period_scan, hit_rate)
from scalar_port import compute_hit_rate, calibrate_move_size, get_best_direction

SEED = 20261202


def fixtures() -> list[dict]:
    """Synthetic PRNG series with known session labels and a separate regime panel."""
    rng = np.random.default_rng(SEED)
    dates = pd.bdate_range("2021-01-01", "2023-12-29")
    configs = [
        ("equity-up-equity", 21, False, False, "above", 1., "EQ1", "EQ2"),
        ("FX-down-rate", 42, False, True, "below", 2., "FX1", "YLD2"),
        ("rate-negative-and-zero", 63, True, True, "above", 15., "YLD1", "YLD2"),
        ("different-calendars", 84, False, False, "below", 1.5, "FX1", "EQ2"),
        ("two-of-two-regime-and-recent-shortage", 126, False, False, "above", 1.5, "EQ1", "FX2"),
    ]
    def as_rows(values: np.ndarray, ds: pd.DatetimeIndex = dates) -> list:
        return [{"date": str(d.date()), "close": float(v)} for d, v in zip(ds, values)]
    cases = []
    for i, (name, t, ar, cr, side, size, aid, cid) in enumerate(configs):
        x = rng.standard_normal(len(dates))
        y = .37 * x + rng.standard_normal(len(dates))
        a = (-.5 + np.cumsum(x * .07)) if ar else 100 * np.exp(np.cumsum(.008 * x))
        c = (-.9 + np.cumsum(.055 * y)) if cr else 80 * np.exp(np.cumsum(.007 * y))
        ii = np.arange(len(dates))
        if i == 2:
            a[::39] = 0
            c[::53] = 0
        if i == 4:
            # Identical DXY and SPX trends on every recent observation, two missing factors.
            c[ii > len(ii) - 210] = c[-211] * np.exp(-.0001 * np.arange(209))
        ai = (ii % 13 != 0) if i == 3 else np.ones(len(ii), dtype=bool)
        ci = (ii % 11 != 0) if i == 3 else np.ones(len(ii), dtype=bool)
        quotes = {
            aid: as_rows(a[ai], dates[ai]), cid: as_rows(c[ci], dates[ci]),
            "DXY.INDX": as_rows(100 + np.sin(ii / 31) + ii / 5200),
            "GSPC.INDX": as_rows(3000 + np.cos(ii / 29) + ii / 1210),
            "US10Y.GBOND": as_rows(3 + .2 * np.sin(ii / 57)),
            "US2Y.GBOND": as_rows(3.1 - .55 * np.cos(ii / 43)),
            "VIX.INDX": as_rows(np.resize([14.8, 15., 16., 20., 20.2, 22.], len(ii))),
        }
        if i == 4:
            quotes["US2Y.GBOND"] = []
            quotes["VIX.INDX"] = []
        cases.append(dict(name=name, tenor=t, anchor_rates=ar, candidate_rates=cr,
                          anchor_dir=side, anchor_move=size, years=2, as_of="2024-01-01",
                          assets=[{"id": k, "ticker": k, "display": k, "category": "Test",
                                   "assetClass": "rates" if r else "fx"}
                                  for k, r in [(aid, ar), (cid, cr)]], quotes=quotes))
    return cases


def check(cases: list[dict]) -> list[dict]:
    env = dict(os.environ, TZ="UTC")
    node = subprocess.run(["node", "--disable-warning=ExperimentalWarning",
                           str(ROOT / "tests/reference/run_scanners.mjs")],
                          input=json.dumps(cases), capture_output=True, text=True, env=env)
    if node.returncode:
        raise RuntimeError(node.stderr)
    reference = json.loads(node.stdout)
    rows = []
    for f, out in zip(cases, reference, strict=True):
        errors, categories = [], []
        def compare(label: str, x, y) -> None:
            categories.append(label)
            if isinstance(x, str) or isinstance(y, str):
                errors.append(0. if x == y else float("inf"))
            else:
                errors.append(abs(float(x) - float(y)))
        def series(ticker: str) -> pd.Series:
            points = f["quotes"][ticker]
            return pd.Series([r["close"] for r in points], dtype=float,
                             index=pd.to_datetime([r["date"] for r in points]))
        a, c = [row["id"] for row in f["assets"]]
        rates = [row["id"] for row in f["assets"] if row["assetClass"] == "rates"]
        prices = pd.concat({k: series(k) for k in [a, c]}, axis=1)
        start = pd.Timestamp(f["as_of"]) - pd.DateOffset(years=f["years"])
        raw_regimes = [series(k).loc[start:] for k in [
            "DXY.INDX", "VIX.INDX", "US10Y.GBOND", "US2Y.GBOND", "GSPC.INDX"]]
        regimes = classify_regimes(*raw_regimes)
        T = f["tenor"]
        args = (prices, Leg(a, f["anchor_dir"], f["anchor_move"], f["anchor_rates"]),
                T, f["years"], f["as_of"], rates)
        dual = dual_period_scan(*args)
        co = co_mover_scan(*args, regimes=regimes, snapshot_fallback=True)
        cls = f["assets"][1]["assetClass"]
        for tab, target in [("table1", "past1Y"), ("table2", "recent")]:
            ts, py = out["dual"][tab][cls], dual[tab]
            compare(tab + ":rows", len(ts), len(py))
            for j, src in enumerate(ts):
                q = py.iloc[j]
                for key, pykey in [("direction", "direction"), ("moveSize", "move"),
                                   ("divergencePP", "divergence_pp")]:
                    compare(tab+key, src[key], q[pykey])
                for stem, period in [("fullPeriod", "full"), (target, "recent")]:
                    for suffix, pykey in [("CondHR", "cond_hr"), ("IndHR", "individual_hr"),
                                         ("CondLift", "lift"), ("AnchorHits", "anchor_hits"),
                                         ("BothHits", "both_hits"), ("Windows", "windows")]:
                        compare(tab+stem+suffix, src[stem+suffix], q[period][pykey])
                for yr in src["yearBreakdown"]:
                    p = q["years"][yr["year"]]
                    for sk, pk in [("windows","windows"), ("bothHits","both_hits"),
                                   ("candHits","candidate_hits"),("anchorHits","anchor_hits"),
                                   ("condHR","cond_hr"), ("indHR","individual_hr"), ("condLift","lift")]:
                        compare(tab+"year"+sk, yr[sk], p[pk])
        co_ref = out["co"]["results"][cls]
        compare("co:rows", len(co_ref), len(co))
        if co.empty or dual["table1"].empty:
            raise AssertionError("Fixture failed to exercise both public scanner workflows")
        for j, src in enumerate(co_ref):
            q = co.iloc[j]
            for k, v in [("direction","direction"), ("moveSize","move"), ("individualHR","individual_hr"),
                         ("jointHR_uncond","joint_hr"), ("jointHR_regime","regime_hr"),
                         ("jointHR_1y","recent_hr"), ("regimeLift","regime_lift"),
                         ("recencyLift_1y","recent_lift"), ("regimeWindows","regime_windows"),
                         ("recentWindows_1y","recent_windows"), ("totalWindows","windows")]:
                compare("co"+k, src[k], q[v])
            for yr in src["yearBreakdown"]:
                p = q["years"][yr["year"]]
                for sk, pk in [("windows", "windows"), ("jointHR", "joint_hr"),
                               ("anchorHR", "anchor_hr"), ("candidateHR","candidate_hr"),
                               ("regimeWindows","regime_windows"), ("regimeJointHR","regime_joint_hr")]:
                    compare("coYear"+sk, yr[sk], p[pk])
        native = list(series(c))
        r = f["candidate_rates"]
        kind = "absolute" if r else "percent"
        side = get_best_direction(native, T, r)
        target = compute_hit_rate(native, T, "below", 25 if r else 5, kind, r)
        scalar = [side, target, *calibrate_move_size(native, T, side, target, r)]
        np_side = best_direction(native, T, r)
        np_target = hit_rate(native, T, "below", 25 if r else 5, r)
        cal = calibrate_move(native, T, np_side, np_target, r)
        for values in [scalar, [np_side, np_target, cal.move, cal.actual_hr]]:
            for j, value in enumerate(values):
                compare("direct"+str(j), value, out["direct"][j])
        err = max(errors)
        rows.append({"case": f["name"], "compared_fields": len(errors), "max_abs_error": err,
                     "tolerance": 1e-9, "status": "PASS" if err <= 1e-9 else "FAIL",
                     "first_failed_field": next((k for k,e in zip(categories,errors) if e>1e-9), "")})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "parity_checks.csv")
    opt = parser.parse_args()
    rows = check(fixtures())
    with opt.out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(opt.out.read_text(), end="")
    if any(row["status"] != "PASS" for row in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
