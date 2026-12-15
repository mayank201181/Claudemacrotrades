"""Verify a later same-instrument Japan publication without changing the pinned cut.

Run from the assembled C05 tree with CACHE as in verify_pipeline.py. A single
request to the ordinary MOF current file is permitted only with --live. The
optional receipt and cached body live outside the checkout. No public levels.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from scripts.trendlabels import ratio_rows as rr, trendlabels as tl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    base = args.cache / "ratios"
    capture = args.cache / "mof-followup"
    if args.cache.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error("Use a directory outside Git")
    current = rr.MOF_ROOT + "jgbcme.csv"
    saved = {json.loads(p.with_suffix(".json").read_bytes())["url"]: p.read_bytes()
             for p in base.glob("mof_*.bin")}
    if args.live:
        body = rr._download(current)
        receipt = dict(source=current, retrieved=dt.datetime.now(dt.UTC).isoformat(),
                       sha256=hashlib.sha256(body).hexdigest())
        capture.mkdir(exist_ok=True)
        (capture / "current.bin").write_bytes(body)
        (capture / "receipt.json").write_text(json.dumps(receipt))
    receipt = json.loads((capture / "receipt.json").read_text())
    fresh = (capture / "current.bin").read_bytes()
    assert hashlib.sha256(fresh).hexdigest() == receipt["sha256"]
    now = dt.datetime.fromisoformat(receipt["retrieved"])
    labels = json.loads((args.cache / "tl1-fixed-v2/labels.json").read_text())
    docs = {r["asset"]: r for r in labels["rows"]}
    series = {}
    for key in ("UST2Y", "UST10Y"):
        path = args.cache / f"tl1-fixed-v2/{key}.csv"
        frame = pd.read_csv(path, index_col="date", parse_dates=True, float_precision="round_trip")
        series[key] = 100 * frame
        docs[key]["level"] = float(frame.close.iloc[-1])
    for version, raw in (("earlier_body", saved[current]), ("later_body", fresh)):
        bodies = saved | {current: raw}
        with patch.object(tl, "http", side_effect=bodies.__getitem__):
            cage = tl.mof(now)
        x = pd.Series({d: 100 * c for d, c, *_ in cage}, dtype=float)
        x.index = pd.to_datetime(x.index)
        series["JGB10Y"] = x.to_frame("close")
        docs["JGB10Y"].update(level=cage[-1][1], last_date=cage[-1][0].isoformat())
        receipt[version] = {"JGB10Y": docs["JGB10Y"]["last_date"]}
        for name in ("US_JP_2Y", "US_JP_10Y"):
            frame, expected = rr._synthetic(name, series, docs, now, bodies.__getitem__)
            info = dict(as_of=now.isoformat())
            row = rr._row(name, frame, expected, now, info)
            receipt[version][name] = dict(last_bar_date=row["last_date"], sessions_behind=row["sessions_behind"],
                                          expected=expected.isoformat(), common_sessions=len(frame))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
