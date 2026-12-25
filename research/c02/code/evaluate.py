"""One development pass, then one sealed holdout pass and the live forecast.

Save ledgers before deriving statistics. The summariser accepts only the stored
rows and current diagnostics. Editing a report never requires another holdout.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

import cpi
from engine import Study
from inputs import ROOT, digest, verify_registry
from metrics import START, TEST, THIN, add_widths, is_pause, robustness, scores, width
import paye
import regular

CODE = Path(__file__).resolve().parent
SEALED = ("inputs.py", "regular.py", "calendar_gb.py", "cpi.py", "drivers.py", "labour.py",
          "paye.py", "engine.py", "metrics.py", "evaluate.py")


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return "standalone"


def code_sha():
    hashes = {p: digest(CODE / p) for p in SEALED}
    hashes["manifest.json"] = digest(ROOT / "manifest.json")
    return hashes


def plain(x):
    if isinstance(x, (np.integer, np.floating, np.bool_)):
        return x.item()
    if isinstance(x, (pd.Period, pd.Timestamp)):
        return str(x)
    raise TypeError(type(x).__name__)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=plain, allow_nan=False) + "\n")


def json_file(path):
    return json.loads(path.read_text())


def read_rows(path):
    df = pd.read_csv(path, float_precision="round_trip")
    df["origin"] = pd.PeriodIndex(df.origin, freq="M")
    if df.duplicated(["target", "origin", "model"]).any():
        raise ValueError(f"Duplicate records in {path.name}")
    return df


def guard(work, filename):
    # Exclusive creation protects this experiment from accidental repeated execution.
    work.mkdir(parents=True, exist_ok=True)
    with (work / filename).open("x") as f:
        f.write(stamp() + "\n")


def development(work, study):
    guard(work, "development.started")
    registry = study.registry
    data = study.evaluate(START, TEST - 1)
    if data.origin.max() >= TEST:
        raise ValueError("Holdout observation in development")
    data.to_csv(work / "development.csv", index=False)
    write_json(work / "revisions.json", study.revisions())
    rows = add_widths(data)
    full = scores(rows, registry, "development")
    without = scores(rows[~is_pause(rows.origin)], registry, "development_ex")
    full.to_csv(work / "dev_scores.csv", index=False, float_format="%.15g")
    without.to_csv(work / "dev_ex_scores.csv", index=False, float_format="%.15g")
    leaders = full.drop_duplicates("target").set_index("target").best.to_dict()
    verify = ("development.csv", "revisions.json", "dev_scores.csv", "dev_ex_scores.csv")
    lock = {
        "development_started_utc": (work / "development.started").read_text().strip(),
        "development_completed_utc": stamp(), "development_commit": commit(),
        "development_rows": len(data), "development_files": {name: digest(work / name) for name in verify},
        "development_winners": leaders, "code": code_sha(),
    }
    write_json(work / "lock.json", lock)
    print(f"Development saved. {len(data)} registered rows through {data.origin.max()}.", flush=True)


def read_lock(work):
    lock = json_file(work / "lock.json")
    if code_sha() != lock["code"]:
        raise ValueError("Scoring code or pinned manifest changed after development")
    for name, value in lock["development_files"].items():
        if digest(work / name) != value:
            raise ValueError(f"Changed development artifact {name}")
    return lock


def live_metadata(study, work):
    wage = study.live["unemployment"]
    now = study.live["cpi_yoy"]
    report = study._labour(wage, claims=False)
    report.update(study._labour(now, claims=True))
    panel = study.rti
    report["payroll"] = {
        "components_k": paye.decomposition(panel, now),
        "recent_revision_count": len(panel.revision.loc[:now-1].tail(6)),
        "flash_available": len(panel.flash), "revisions_available": len(panel.revision),
        "last_flash": panel.flash[now-1], "previous_revision": panel.revision[now-1],
    }
    components = study.cpi.components(now, "drivers")
    report["cpi"] = study.cpi.diagnostics(now)
    report["cpi"]["reconciliation"] = components.attrs.copy()
    report["cpi"]["anchors"] = {}
    for key, (price, annual, monthly) in cpi.BASKETS.items():
        mm = study.cpi.mm
        report["cpi"]["anchors"][key] = dict(
            prior_index=mm.at[now - 1, price], base_index=mm.at[now - 12, price],
            prior_base_index=mm.at[now - 13, price], prior_yoy=mm.at[now - 1, annual],
            prior_mom=mm.at[now - 1, monthly], base_mom=mm.at[now - 12, monthly])
    components.to_csv(work / "components.csv", index=False, float_format="%.12g")
    secondary = regular.secondary_regular(study.cache)
    report["vintage"] = {}
    for key, other in [("awe_whole", secondary), ("awe_private", regular.read_private(study.cache))]:
        first = study.firsts[key]
        published = study.private_archive if key == "awe_private" else first
        overlap = other.index.intersection(published.index)
        disagreement = other.loc[overlap] - published.loc[overlap]
        target = first.loc[TEST:]
        gap = study.actuals[key + "_latest"].loc[target.index] - target
        report["vintage"][key] = {
            "first_archive": first.index.min(), "n_archive": len(first),
            "n_crosscheck": len(overlap), "n_different": int((disagreement.abs() > 1e-9).sum()),
            "difference_months": [str(x) for x in overlap[disagreement.abs() > 1e-9]],
            "test_n": len(target), "latest_minus_first_bias": gap.mean(),
            "latest_minus_first_rms": float(np.sqrt((gap**2).mean())),
            "latest_minus_first_mae": gap.abs().mean(),
            "first_months": [str(x) for x in target.index],
        }
    return report


def holdout(work, study):
    lock = read_lock(work)
    guard(work, "holdout.started")
    latest = max(study.live.values()) - 1
    sample = study.evaluate(TEST, latest)
    if sample.origin.min() != TEST or sample.origin.max() != latest:
        raise ValueError("Invalid final sample")
    sample.to_csv(work / "holdout.csv", index=False)
    live = study.current()
    live.to_csv(work / "points.csv", index=False)
    print(f"One final pass saved. {len(sample)} rows from {TEST} through {latest}.", flush=True)
    meta = live_metadata(study, work)
    # S for the two live PAYE approximations comes from earlier one-step proxy errors only.
    all_rows = pd.concat([read_rows(work / "development.csv"), sample], ignore_index=True)
    proxy = all_rows[(all_rows.model == "RG6") & ~is_pause(all_rows.origin)].sort_values("origin")
    s = width(proxy.error.to_numpy())
    bias, var, band = paye.uncertainty(study.rti, study.live["paye_flash"], s)
    meta["payroll"].update({"bias_k": bias, "proxy_width": s, "variance": var, "flash_width": band})
    write_json(work / "details.json", meta)
    receipt = {**lock, "holdout_started_utc": (work / "holdout.started").read_text().strip(),
               "holdout_completed_utc": stamp(), "holdout_commit": commit(), "holdout_rows": len(sample),
               "holdout_files": {x: digest(work / x) for x in
                                 ("holdout.csv", "points.csv", "details.json", "components.csv")},
               "versions": {"python": platform.python_version(), "numpy": np.__version__,
                            "pandas": pd.__version__, "scipy": scipy.__version__}}
    write_json(work / "receipt.json", receipt)


def common(panel):
    """All forecasts, including the seasonal lag, must be present in a main comparison."""
    ok = panel.error.notna().groupby([panel.target, panel.origin]).transform("all")
    if not set(panel.loc[~ok, "target"]).issubset(THIN):
        raise ValueError("Unexpected absence outside PAYE")
    return panel[ok]


def summary(work):
    """Read saved errors, never call a model. Can also resume after a reporting interruption."""
    receipt = json_file(work / "receipt.json")
    manifest = verify_registry()
    read_lock(work)
    for name, value in receipt["holdout_files"].items():
        if digest(work / name) != value:
            raise ValueError(f"Changed holdout artifact {name}")
    grid = pd.read_csv(ROOT / "candidates.csv")
    leaders = receipt["development_winners"]
    raw = pd.concat([read_rows(work / f"{k}.csv") for k in ("development", "holdout")], ignore_index=True)
    all_rows = add_widths(raw)
    test_rows = all_rows[all_rows.origin >= TEST]
    hold = scores(common(test_rows), grid, "holdout", leaders)
    pooled = scores(common(all_rows), grid, "full", leaders)
    ex = scores(common(all_rows[~is_pause(all_rows.origin)]), grid, "full_ex", leaders)
    dev = [pd.read_csv(work / p, float_precision="round_trip")
           for p in ("dev_scores.csv", "dev_ex_scores.csv")]
    combined = pd.concat([*dev, pooled, ex, hold], ignore_index=True)
    if len(combined) != 5 * len(grid):
        raise ValueError("A scored row is missing")
    combined.to_csv(work / "scores.csv", index=False, float_format="%.12g")
    robustness(all_rows, grid, leaders).to_csv(work / "cpi_slices.csv", index=False, float_format="%.12g")
    payroll = grid[grid.target.isin(THIN)]
    snapshots = test_rows[((test_rows.target == "paye_flash") & (test_rows.origin >= pd.Period("2026-04")))
                          | ((test_rows.target == "paye_revision") & (test_rows.origin >= pd.Period("2026-05")))]
    pd.concat([scores(rows, payroll, key, leaders) for key, rows in [
        ("all_adjacent", all_rows), ("holdout_adjacent", test_rows), ("table_1", snapshots)]
    ], ignore_index=True).to_csv(work / "paye_slices.csv", index=False, float_format="%.12g")

    live = read_rows(work / "points.csv")
    meta = json_file(work / "details.json")
    notes = []
    for target in ("awe_whole", "awe_private"):
        months = meta["vintage"][target]["first_months"]
        for suffix in ("_3m", "_latest"):
            compared = test_rows[(test_rows.target == target + suffix) &
                                 test_rows.origin.astype(str).isin(months)]
            for model, group in compared.groupby("model"):
                notes.append(dict(series=target + suffix, n=len(group), model=model,
                                  rmse=np.sqrt(np.mean(group.error**2)), mae=group.error.abs().mean()))
    pd.DataFrame(notes).to_csv(work / "wage_slices.csv", index=False, float_format="%.12g")

    records = []
    merged = grid.merge(live, on=["target", "model"], validate="1:1")
    if len(merged) != len(grid):
        raise ValueError("Live coverage")
    merged.to_csv(work / "variants.csv", index=False,
                  columns=["target", "model", "role", "purpose", "unit", "reference_end", "forecast"],
                  float_format="%.12g")
    for item in merged.loc[merged.role == "primary"].itertuples():
        key, model = item.target, item.model
        cells = hold[hold.target == key].set_index("model")
        point = float(item.forecast)
        matched = all_rows[(all_rows.target == key) & (all_rows.model == model) &
                           ~is_pause(all_rows.origin)].sort_values("origin")
        if key in THIN:
            half = meta["payroll"]["flash_width"] * (0.5 if key == "paye_revision" else 1.0)
        else:
            half = width(matched.error.to_numpy())
        winning = cells.at[model, "best"]
        available = merged.loc[merged.target.eq(key)].set_index("model").forecast
        record = {
            "target": key, "value": point, "lo68": point - half, "hi68": point + half,
            "label": cells.at[model, "label"], "as_of": manifest["as_of"], "unit": item.unit,
            "reference_end": str(item.origin - int(key == "paye_revision")), "model": model,
            "release_utc": "2026-12-15T07:00:00Z" if item.release == "labour" else "2026-12-16T07:00:00Z",
            "interval_method": "payroll_noise_scenario" if key in THIN else "rolling_absolute_error",
            "best_benchmark": winning, "benchmark_forecast": float(available[winning]),
            "holdout_n": int(cells.at[model, "n"]), "holdout_rmse": cells.at[model, "rmse"],
            "benchmark_rmse": cells.at[model, "best_rmse"], "dm_p": cells.at[model, "dm_p"],
            "bh_q": cells.at[model, "bh_q"],
        }
        if not (np.isfinite(half) and half > 0):
            raise ValueError(f"Invalid live band for {key}")
        records.append({k: (float(round(v, 10)) if np.isfinite(v) else None)
                        if isinstance(v, (float, np.floating)) else v for k, v in record.items()})
    write_json(work / "nowcast.json", records)
    print(f"Saved {len(records)} release forecasts and {len(combined)} score rows.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path, help="New external directory for this run")
    p.add_argument("--cache", type=Path, help="External directory for fixed public inputs")
    p.add_argument("--offline", action="store_true", help="Use and verify the existing cache")
    p.add_argument("--stage", choices=("all", "development", "holdout", "summary"), default="all")
    args = p.parse_args()
    work = args.work.resolve()
    if work == ROOT or ROOT in work.parents:
        p.error("Keep the evaluation workspace outside research/c02")
    if args.stage != "summary":
        if not args.cache:
            p.error("--cache required to run forecasts")
        study = Study(args.cache.resolve(), args.offline)
        if args.stage in ("all", "development"):
            development(work, study)
        if args.stage in ("all", "holdout"):
            holdout(work, study)
    if args.stage != "development":
        summary(work)


if __name__ == "__main__":
    main()
