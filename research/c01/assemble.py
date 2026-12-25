"""Rebuild one research input tree solely from private source bytes and receipts."""
from __future__ import annotations

import argparse
from functools import lru_cache
from pathlib import Path
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import exchange_calendars as xc
import numpy as np
import pandas as pd

from design import (ASSETS, FX, HERE, INPUTS, NOW, REPO, RATES, csv, digest,
                    load_json, read, save_json, tree, utc, validate)
from technicals import data

MACRO = ("growth_us", "growth_oecd", "inflation", "fed")
MARKETS = ("DXY", "VIX")
MARKET_INPUTS = ("cash", "fx", "yields")
RAW_CLI = {group: group + ".py" for group in INPUTS}


def source_hashes(source):
    """Cover sidecars, release tapes and every raw byte that could influence the study."""
    result = {}
    for group in INPUTS:
        result.update({group + "/raw/" + k: v for k, v in tree(source / group / "raw").items()})
        if group in ("cot", "macro", "policy"):
            result[group + "/sources.csv"] = digest(source / group / "sources.csv")
    return result


def acquisition(root, mode, jobs=3):
    def collect(group):
        command = [sys.executable, str(HERE / RAW_CLI[group]), "--root", str(root / group),
                   "--mode", mode]
        env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
        with (root / (group + ".log")).open("w") as log:
            subprocess.run(command, cwd=REPO, stdout=log, stderr=subprocess.STDOUT,
                           check=True, env=env)
        return group
    # Policy uses the dated Fed changes. Macro must complete first.
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks = [pool.submit(collect, name) for name in ("macro", "fx", "cot", "yields", "cash")]
        tasks[0].result()
        tasks.append(pool.submit(collect, "policy"))
        for task in tasks:
            print(utc(), mode, task.result(), flush=True)


@lru_cache(None)
def schedule(exchange):
    return xc.get_calendar(exchange, start="2000-01-01", end=NOW.date().isoformat()).closes


def information_cut(asset, dates):
    """Earlier of exchange-calendar close and A49 cut, plus explicit exceptions."""
    idx = pd.DatetimeIndex(dates)
    ny = "America/New_York"
    if asset in RATES:
        _, zone, hour = data.yield_feed.BONDS[asset]
        minute = 0
        if asset == "US10Y":
            hour = 15
    elif asset in ASSETS["Commodities"]:
        zone, hour, minute = ny, 12, 0
    else:
        default = (ny, 17 if asset in FX or asset in MARKETS else 16, 0)
        zone, hour, minute = data.CLOCKS.get(asset, default)
    cut = (idx + pd.Timedelta(hours=hour, minutes=minute)).tz_localize(zone).tz_convert("UTC")
    cal = "XNYS" if asset == "US10Y" else data.EXCHANGES.get(asset)
    if cal and asset not in MARKETS:
        expiry = pd.DatetimeIndex(schedule(cal).reindex(idx))
        cut = cut.where(expiry.isna() | (cut <= expiry), expiry)
    assert cut.is_monotonic_increasing and cut.is_unique and (cut <= NOW).all(), asset
    return cut


def normalize(root, registered):
    """Construct the strictly specified input API shared with both independent programs."""
    validate(load_json(registered / "manifest.json"), registered)
    inputs = root / "inputs"
    (inputs / "bars").mkdir(parents=True, exist_ok=False)
    shutil.copyfile(registered / "inventory.csv", inputs / "inventory.csv")
    inv = read(inputs / "inventory.csv")
    assert read(registered / "contracts.csv", dtype=str).equals(
        read(root / "cot/metadata.csv", dtype=str))
    for obj in [*MACRO, "released_not_usable"]:
        shutil.copyfile(root / "macro" / (obj + ".csv"), inputs / (obj + ".csv"))
    for name, ledger in [("policy", "rates.csv"), ("cot", "positions.csv")]:
        shutil.copyfile(root / name / ledger, inputs / ledger)
    prior = read(REPO / "technicals/coverage.csv").set_index("asset")
    joined, cleaning = [], []
    for group in MARKET_INPUTS:
        rows = read(root / group / "coverage.csv", keep_default_na=False).set_index("asset")
        audit = read(root / group / "cleaning_log.csv")
        cleaning.append(audit.groupby(["asset", "action", "reason"]).size().rename("count").reset_index())
        for a, row in rows.iterrows():
            if a in MARKETS:
                daily = read(root / group / "bars" / (a + ".csv"))[["date", "close"]]
                daily["available_utc"] = information_cut(a, daily.date).strftime("%Y-%m-%dT%H:%M:%SZ")
                csv(daily, inputs / (a + ".csv"))
                continue
            series = root / group / "bars" / (a + ".csv")
            frame = read(series) if series.exists() else pd.DataFrame(columns=["date", *data.OHLC])
            frame = frame[["date", *data.OHLC]]
            assert len(frame) == int(row.rows) and frame.date.is_monotonic_increasing and frame.date.is_unique
            kind = row.get("bar_type", "ohlc") if len(frame) else "unavailable"
            if len(frame):
                assert frame.date.min() >= "2000-01-01" and frame.date.max() <= row.expected
                assert np.isfinite(frame.close).all()
                assert ((kind == "ohlc" and np.isfinite(frame[data.OHLC]).all().all()) or
                        (kind == "close-only" and frame[["open", "high", "low"]].isna().all().all()))
                frame["cut_utc"] = information_cut(a, frame.date).strftime("%Y-%m-%dT%H:%M:%SZ")
            else:
                frame["cut_utc"] = pd.Series(dtype=str)
            csv(frame, inputs / "bars" / series.name)
            dates = pd.to_datetime(frame.date)
            gaps = dates.diff().dt.days
            by_split = {key: int(mask.sum()) for key, mask in [
                ("is_rows", dates.dt.year < 2015), ("validation_rows", dates.dt.year.between(2015, 2021)),
                ("holdout_rows", dates.dt.year >= 2022)]}
            matched = audit[audit.asset.eq(a)]
            joined.append(dict(asset=a, name=prior.at[a, "name"], source=row.source, bar_type=kind,
                               first=row["first"], last=row["last"], rows=len(frame), **by_split,
                               expected=row.expected, status=row.status,
                               stale_days=(pd.Timestamp(row.expected) - dates.iloc[-1]).days if len(frame) else None,
                               gaps_gt_7d=int(gaps.gt(7).sum()), max_gap_days=gaps.max(),
                               longest_segment=gaps.gt(7).cumsum().value_counts().max(),
                               logged_drops=int(matched.action.eq("drop").sum()),
                               logged_flags=int(matched.action.eq("flag").sum()),
                               a49_first=prior.at[a, "first"], a49_last=prior.at[a, "last"],
                               a49_rows=prior.at[a, "rows"], reason=row.reason))
    coverage = inv.merge(pd.DataFrame(joined), validate="one_to_one")
    assert len(coverage) == len(inv)
    csv(coverage, root / "coverage.csv")
    csv(pd.concat(cleaning, ignore_index=True).sort_values(["asset","action","reason"]),
        root / "cleaning.csv")
    files = []
    for group in INPUTS:
        sources = read(root / group / "sources.csv")
        for item in sources.itertuples():
            assert digest(root / group / item.path) == item.sha256, (group, item.path)
            files.append(dict(group=group, path=item.path, sha256=item.sha256, url=item.url))
    csv(pd.DataFrame(files).sort_values(["group","path"]), root / "sources.csv.gz")
    sig = tree(inputs)
    save_json(root / "inputs.json", sig)
    return sig


def rebuild(source, target, registered):
    """No bar file, transformed event or outcome is copied from the previous build."""
    target.mkdir(parents=True, exist_ok=False)
    hashes = source_hashes(source)
    for file in hashes:
        path = target / file
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / file, path)
    assert source_hashes(target) == hashes
    save_json(target / "raw.json", hashes)
    acquisition(target, "replay")
    assert source_hashes(target) == hashes
    manifest = normalize(target, registered)
    print(f"{len(hashes)} source paths → {len(manifest)} normalized inputs")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--target", type=Path)
    p.add_argument("--registered", type=Path, default=HERE)
    p.add_argument("--fetch", action="store_true")
    a = p.parse_args()
    if a.fetch:
        a.source.mkdir(parents=True, exist_ok=True)
        acquisition(a.source.resolve(), "fetch", jobs=1)
    elif a.target:
        rebuild(a.source.resolve(), a.target.resolve(), a.registered.resolve())
    else:
        p.error("choose a fresh --target for replay or --fetch")
