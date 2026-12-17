"""Opt-in public replay. Run at repository root and keep downloads outside it."""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import requests

sys.path.insert(0, str(Path.cwd()))
from history import coverage, engine, extensions
from scripts import desk_health as h

SEED = 20261217
PIN = dict(health="c2fa4fc05a295f6ee85e7c79be9af6ed6b4b08d2", seasonality="e24a849a113fccc015479feafc791a21d14889ac")


def fetch(url):
    response = requests.get(url, timeout=40)
    response.raise_for_status()
    return response


def branch(name, file):
    if os.environ.get("C07_CACHE"):
        return json.loads((Path(os.environ["C07_CACHE"]) / name / file).read_text())
    return fetch(f"{h.RAW}/{PIN[name]}/{file}").json()


def health():
    meta = branch("seasonality", "meta.json")
    report = branch("health", "health.json")
    now = datetime.fromisoformat(report["checked_utc"])
    expected = next(r for r in report["tabs"] if r["branch"] == "history")
    # Two consecutive successful runs with the same New York session and
    # index size. Their affected sets cannot be inferred from the receipts.
    registry = extensions.universe()
    windows, tabs = [], []
    for run_id in (int(meta["history_run"].split("-")[0]), 49917482716):
        url = f"{h.API}/actions/runs/{run_id}"
        run, jobs = fetch(url).json(), fetch(url + "/jobs?filter=latest").json()
        with patch.object(h, "get", side_effect=[{"workflow_runs": [run]}, jobs]):
            tab = h.history_tab(None, h.expected_session(now), now, meta)
        assert "coverage" not in tab and tab["accepted_utc"]
        assert tab["as_of"] == meta["asof"] and tab["rows"] == len(registry) == meta["coverage"]["index"]
        tabs.append(tab)
        step, = [s for j in jobs["jobs"] for s in j["steps"] if s["name"].startswith("Publish to private Blob")]
        start = datetime.fromisoformat(step["started_at"])
        # Replay only publication deadlines at each public step start.
        due = [coverage._due(engine.freshness(engine.blank(r), *engine.observation(r, start), now=start))
               for r in registry]
        windows.append(due)
        print(tab["accepted_utc"], tab["as_of"], tab["affected"], "of", tab["rows"], "comparison unknown")
    assert all(tabs[1][key] == expected[key] for key in ("as_of", "stale", "failed", "rows", "affected", "top_sources"))
    assert tabs[0]["affected"] != tabs[1]["affected"]
    print(sum(a == b for a, b in zip(*windows)), "of", len(registry), "registry deadlines unchanged")


def treasury(out):
    if out.resolve().is_relative_to(Path.cwd()):
        raise ValueError("Choose a temporary directory outside the checkout")
    out.mkdir(parents=True, exist_ok=True)
    for y in [SEED // 10000 - 1, SEED // 10000]:
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")
        data = fetch(url).content
        assert b'"10 Yr"' in data.splitlines()[0] and len(data.splitlines()) > 200
        (out / f"{y}.csv").write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--treasury-dir", type=Path)
    args = parser.parse_args()
    if args.treasury_dir:
        treasury(args.treasury_dir)
    health()
