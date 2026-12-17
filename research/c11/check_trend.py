"""Replay Trend at a public trend-data/labels.json cutoff, outside the checkout.

python -m research.c11.check_trend LABELS.json WORK --technicals TECHNICALS_ROOT --verify-tm1

Use an empty local WORK per cutoff. Live vendors can revise observations. The script
caches inputs for local reruns, reports omissions, and checks the leaders against
the published labels. TECHNICALS_ROOT can be prepared with check_technicals.
"""
import argparse
from datetime import date, datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import subprocess

import pandas as pd

from attention.score import write_report
from scripts.freshness import is_session
from scripts.trendlabels import attention_strip as strip, desk, ratio_rows, ta_sources, ta_summary, trendlabels as tl

REPO = Path(__file__).resolve().parents[2]


def verify_fx(rows, native):
    """Independently reconstruct FX distances, rank, MAD and changes in pandas."""
    verified = []
    for r in rows:
        a, metric = r["id"], r["x"]["metric"]
        if r["x"]["cls"] != "fx" or metric not in ("primary", "momentum"):
            continue
        frame = pd.DataFrame(native[a], columns=["date", "close", "high", "low"]).set_index("date")
        close = frame.close
        gap = (close.rolling(20).mean() - close.rolling(100).mean() if metric == "primary"
               else close - close.rolling(5).mean())
        cal = strip.ta_metrics.calendar_for(a)
        grid = [d.date() for d in pd.date_range(*frame.index[[0, -1]]) if is_session(cal, d.date())]
        # TL1 publishes no states until the 35-session mean is available.
        s = (gap / strip.ta_metrics.tr20(frame)).iloc[34:].reindex(grid[-1261:])
        prev, v = s.iloc[:-1].dropna(), s.iloc[-1]
        p = 100 * ((prev < v).sum() + .5 * (prev == v).sum()) / len(prev)
        assert abs(p - r["pctl"]) <= .0051 and len(prev) == r["x"]["n"]
        if r["z"] is not None:
            z = (v - prev.median()) / ((prev - prev.median()).abs().median() * 1.4826)
            assert abs(z - r["z"]) <= .00051
        for key, lag in (("chg_1w_sd", 5), ("chg_1m_sd", 21)):
            if r[key] is not None:
                diff = s.diff(lag)
                assert abs(diff.iloc[-1] / diff.iloc[:-1].std() - r[key]) <= .00051
        verified.append(a)
    print("FX primary and momentum distances checked", verified)


def verify_tm1(series, cutoff):
    # The independent TypeScript kernel has its own post-close buffer.
    # Restrict validation to sessions strictly before the UTC cutoff day.
    prior = {a: [(d.isoformat(), c) for d, c, *_ in series[a] if d < cutoff.date()] for a in strip.TM1}
    args = dict(series=prior, run_utc=cutoff.isoformat(), start=(cutoff.date() - timedelta(days=24)).isoformat())
    script = REPO / "research/c05/reconciliation/verify_tm1.mjs"
    ref = json.loads(subprocess.check_output(["node", script, REPO], input=json.dumps(args), text=True))
    assert ref.keys() == prior.keys()
    n = 0
    for asset, rows in ref.items():
        result = strip.tm1_ensemble(prior[asset], strip.NATIVE[asset]["cls"] == "rates")
        assert rows
        for d, state, _, _, _, value, _ in rows:
            assert strip._state(result[d]) == state and math.isclose(result[d], value, abs_tol=1e-12)
            n += 1
    print("TM1 score and state match the public kernel on", n, "observations across", len(ref), "assets")


def check(labels, work, technicals=None, test_tm=False):
    if work.resolve().is_relative_to(REPO):
        raise ValueError("Use storage outside the checkout")
    work.mkdir(parents=True, exist_ok=True)
    published = json.loads(labels.read_text())
    stamp = published["generated_utc"]
    now = datetime.fromisoformat(stamp)
    cache = work / "input.json"
    if not cache.exists():
        bars = {}
        doc = tl.build(now, bars_by_id=bars)
        retry = {}
        tl._collect([a for a in tl.ASSETS if a["id"] in doc["errors"]], now, retry, doc["errors"], bars)
        doc["rows"].extend(retry.values())
        cache.write_text(json.dumps([doc, bars], default=str, allow_nan=False))
    doc, raw = json.loads(cache.read_text())
    assert doc["generated_utc"] == stamp
    native = {a: [(date.fromisoformat(d), *rest) for d, *rest in rows] for a, rows in raw.items()}

    # The branch identifies the exact last 30 session dates. Drop later
    # backfills in that window, then recompute states before forming ratios.
    expected = {r["asset"]: r for r in published["rows"]}
    for r in doc["rows"]:
        a = r["asset"]
        if a not in expected:
            continue
        tail = {date.fromisoformat(h["d"]) for h in expected[a]["history"]}
        original = native[a]
        native[a] = [b for b in original if b[0] < min(tail) or b[0] in tail]
        if len(native[a]) != len(original):
            print(a, "excluded dates absent at cutoff", [b[0].isoformat() for b in original if b not in native[a]])
            r.update(tl.make_row(strip.NATIVE[a], native[a], r["source"], r.get("note"), now))

    def download(url):
        path = work / hashlib.sha256(url.encode()).hexdigest()
        if not path.exists():
            path.write_bytes(ratio_rows._download(url))
        return path.read_bytes()

    frames = ta_sources.histories(technicals, stamp, set(), live=False) if technicals else {}
    panel = ta_summary.Panel.from_inputs(doc, native, frames, {})
    desk.add_ratios(panel, read=download)
    scan = strip.build(doc, native, panel)
    inputs = {r["asset"]: r for r in doc["rows"]}
    fields = ("last_date", "sessions_behind", "primary", "short", "short_days", "mom_state", "spread_atr")
    changed = {a for a in inputs if any(inputs[a][k] != expected.get(a, {}).get(k) for k in fields)}
    print(stamp, "replayed", len(inputs), "missing", sorted(expected.keys() - inputs.keys()),
          "label differences", sorted(changed), "flags", scan["count"], scan["class_counts"])
    assert scan["rows"]
    for row in scan["rows"][:3]:
        assert row["id"] not in changed and row["obs_date"] == expected[row["id"]]["last_date"]
        print(row["obs_date"], row["label"], row["score"], row["reason"])
    verify_fx(scan["rows"], native)
    if test_tm:
        verify_tm1(native, now)
    write_report(work / "attention.json", scan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--technicals", type=Path)
    parser.add_argument("--verify-tm1", action="store_true")
    opts = parser.parse_args()
    check(opts.labels, opts.work, opts.technicals, opts.verify_tm1)
