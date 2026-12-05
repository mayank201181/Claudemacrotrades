"""Compare private exported price fields with A51 native frames. The report contains only differences."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import random
from pathlib import Path

import numpy as np

from technicals.publish import load_frames
from technicals.feeds import assets

SEED = 20261205


def verify(root, release):
    manifest = json.loads((release / "manifest.json").read_bytes())
    with (root / "coverage.csv").open() as handle:
        rows = {r["asset"]: r for r in csv.DictReader(handle)}
    assert set(manifest["assets"]) == set(rows) == set(assets())
    rng = random.Random(SEED)
    candidates = {"D": {}, "W": {}}
    matched_rows = 0
    max_error = 0.0
    for symbol, row in sorted(rows.items()):
        blob = (release / (symbol + ".json.gz")).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == manifest["assets"][symbol]
        payload = json.loads(gzip.decompress(blob))
        for frame, canonical in load_frames(root, row).items():
            bars = payload["bars"][frame]
            if canonical is None:
                # This A51 replay has no retained-from-outage asset; stale retention has separate regression tests.
                assert not bars
                continue
            assert [r[0] for r in bars] == [d.date().isoformat() for d in canonical.index]
            source = canonical[["open", "high", "low", "close"]].to_numpy(dtype=float)
            served = np.asarray([r[1:] for r in bars], dtype=float)
            np.testing.assert_allclose(served, source, rtol=0, atol=1e-9, equal_nan=True)
            diff = np.abs(served - source)
            max_error = max(max_error, float(np.nanmax(diff)))
            matched_rows += len(bars)
            widest = payload["available"][frame][-1]
            first = payload["starts"][frame][widest][0]
            complete = np.flatnonzero(np.isfinite(source).all(axis=1))
            complete = complete[complete >= first]
            if len(complete):
                candidates[frame][symbol] = (complete.tolist(), canonical.index, diff, widest)
    sample = []
    used = set()
    for frame in ("D", "W"):
        chosen = rng.sample(sorted(set(candidates[frame]) - used), 5)
        used.update(chosen)
        for symbol in chosen:
            options, dates, differences, horizon = candidates[frame][symbol]
            i = rng.choice(options)
            sample.append({"asset": symbol, "frame": frame, "horizon": horizon, "date": dates[i].date().isoformat(),
                           "max_abs_ohlc_error": float(differences[i].max())})
    return {"seed": SEED, "build": manifest["build"], "all_assets": len(rows), "observations_checked": matched_rows,
            "max_abs_error": max_error, "sample": sample}


def compare_http(report, root, page_url, storage, chromium):
    from playwright.sync_api import sync_playwright

    with (root / "coverage.csv").open() as handle:
        rows = {r["asset"]: r for r in csv.DictReader(handle)}
    with sync_playwright() as tools:
        browser = tools.chromium.launch(executable_path=chromium)
        context = browser.new_context(storage_state=str(storage))
        page = context.new_page()
        page.goto(page_url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_function("!!window.MacroDeskChartData && !!document.querySelector('#app:not([hidden])')")
        for sample in report["sample"]:
            selected = page.evaluate("""async ({sample, build}) => {
              const result = await window.MacroDeskChartData.load(sample.asset, sample.frame, sample.horizon, undefined, build);
              if (result.build !== build || result.frame !== sample.frame || result.horizon !== sample.horizon) {
                throw Error('The hosted chart selected a different release, interval, or horizon');
              }
              return result.bars.find(row => row[0] === sample.date)?.slice(1);
            }""", {"sample": sample, "build": report["build"]})
            src = load_frames(root, rows[sample["asset"]])[sample["frame"]].loc[sample["date"]]
            expected = src[["open", "high", "low", "close"]].to_numpy(dtype=float)
            np.testing.assert_allclose(selected, expected, rtol=0, atol=1e-9)
            sample["http_max_abs_ohlc_error"] = float(np.abs(np.asarray(selected) - expected).max())
        browser.close()
    report["hosted_observations_checked"] = len(report["sample"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--page", help="Optional signed-in app URL for testing the hosted reader")
    parser.add_argument("--storage-state", type=Path, help="Private Playwright storage state for --page")
    parser.add_argument("--chromium", default=os.getenv("CHROMIUM"))
    args = parser.parse_args()
    report = verify(args.root, args.release)
    if args.page:
        if not args.storage_state:
            parser.error("--page requires --storage-state")
        compare_http(report, args.root, args.page, args.storage_state, args.chromium)
    print(json.dumps(report, indent=2))
