"""Two-stage run with a one-use holdout marker. Work files stay outside the repository."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from experiment import (HORIZONS, PAIRS, PRIMARY, SPLIT, day, endpoints, features_audit, ledger,
                        summarize, verdict)
from inference import adjust
from panel import DEVELOPMENT_END, build_panel
from sources import ROOT, UTC, sha

CODE = Path(__file__).resolve().parent
PROTOCOL = "48986261e3c110bd947b9f28c26aa3b9c3a6a117"
DEFINITION = "3eb12b2fbb2dcf38d44e2dae3c07faba2eec6ed0da45fe7ea879859578e8247a"
HOUR_DIGEST = "126cfadd4bfb90f444a3d66c9853e121ecf49f87455d945fd6f09ca8c766886e"
FILES = ["sources.py", "panel.py", "inference.py", "experiment.py", "run.py"]


def encode(obj):
    if isinstance(obj, np.generic):
        return obj.item()
    raise TypeError(repr(obj))


def save(name, obj):
    raw = (json.dumps(obj, ensure_ascii=False, allow_nan=False, default=encode) + "\n").encode()
    (ROOT / name).write_bytes(raw)
    return sha(raw)


def checksum():
    return {n: sha((CODE / n).read_bytes()) for n in FILES}


def guard():
    if sha((CODE.parent / "definitions.md").read_bytes()) != DEFINITION:
        raise RuntimeError("Protocol hash changed")
    if (ROOT / "holdout.opened").exists():
        raise RuntimeError("Already opened. Use the existing result.")


def coverage(f, hours):
    return dict(sessions=len(f), first=day(f.index[0]), last=day(f.index[-1]),
                blocked_entries=[day(d) for d in f.index[~f.entry_ok]],
                equity_sources=f.eq_source.value_counts().to_dict(),
                fx_sources=f.fx_source.value_counts().to_dict(),
                intraday_cuts={day(i): r.cut_utc.isoformat() for i, r in
                               f[~f.fx_source.str.startswith("ECOS")].iterrows()},
                hourly_n=len(hours),
                first_hour=hours.index[0].isoformat() if len(hours) else None,
                last_hour=hours.index[-1].isoformat() if len(hours) else None)


def development():
    guard()
    panel, hours = build_panel(False)
    assert panel.index.max() < SPLIT and hours.empty
    panel.to_csv(ROOT / "dev_panel.csv")
    hours.to_csv(ROOT / "dev_hourly.csv")
    f = endpoints(panel, hours, False)
    f.to_csv(ROOT / "development.csv")
    dev = dict(definition_sha256=DEFINITION, development=summarize(f),
               development_no_0809=summarize(f, exclude=True), events=ledger(f),
               signals=features_audit(f), coverage=coverage(f, hours))
    seal = dict(code=checksum(), completed_utc=dt.datetime.now(UTC).isoformat(),
                panels={s: sha((ROOT / s).read_bytes()) for s in
                        ["dev_panel.csv", "dev_hourly.csv", "development.csv"]},
                scores=save("development.json", dev))
    save("seal.json", seal)
    print("Development sealed", seal["scores"])


def summary_rows(f):
    """Sufficient derived observations to audit controls after the hourly window rolls."""
    rows = []
    for i, r in f.iterrows():
        returns = [r[f"return{h}"] if r[f"ok{h}"] else None for h in HORIZONS]
        safe = [h for h in HORIZONS if r[f"ok{h}"] and r[f"x{h}"]]
        paths = ([int(r.mixed), int(r.daily), int(r.hourly_count)] if r.ok20 else [None] * 3)
        rows.append([day(i), int(r.decile), *returns, *paths, max(safe, default=0)])
    return dict(columns=["date", "decile", "r5_pct", "r10_pct", "r20_pct",
                         "mixed_side", "daily_side", "extra_hours", "max_ex_crisis_h"],
                sides={"1": "up", "-1": "down", "0": "neither"}, rows=rows)


def combine(f_dev, f_hold, dev):
    """Summarise holdout once and combine **already realised** paths for descriptive pooling."""
    hold = summarize(f_hold)
    original = dev["development"]
    adjust(list(original["cells"].values()) + list(hold["cells"].values()), "q36")
    total = pd.concat([f_dev, f_hold])
    samples = dict(development=original, holdout=hold, pooled=summarize(total),
                   development_no_0809=dev["development_no_0809"],
                   pooled_no_0809=summarize(total, exclude=True))
    return dict(verdict=verdict(original, hold), primary=PRIMARY, samples=samples,
                signals=dict(development=dev["signals"], holdout=features_audit(f_hold)),
                events=dev["events"] + ledger(f_hold), observations=summary_rows(total))


def holdout():
    guard()
    seal = json.loads((ROOT / "seal.json").read_bytes())
    if seal["code"] != checksum():
        raise RuntimeError("Code changed since development")
    for name, digest in {**seal["panels"], "development.json": seal["scores"]}.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise RuntimeError(f"Changed intermediate {name}")
    dev = json.loads((ROOT / "development.json").read_bytes())
    f_dev = pd.read_csv(ROOT / "development.csv", index_col="date", parse_dates=["date", "cut_utc"],
                        float_precision="round_trip")
    # Exclusive creation comes before loading any held-out price panel.
    with (ROOT / "holdout.opened").open("x") as marker:
        marker.write(dt.datetime.now(UTC).isoformat())
    panel, hours = build_panel(True)
    if sha(panel.loc[:DEVELOPMENT_END].to_csv().encode()) != seal["panels"]["dev_panel.csv"]:
        raise RuntimeError("Development prefix mismatch")
    if sha(hours.to_csv().encode()) != HOUR_DIGEST:
        raise RuntimeError("Rolling hourly window changed. Use the archived derived observations.")
    digests = {"panel": sha(panel.to_csv().encode()), "hourly": HOUR_DIGEST}
    published = CODE.parent / "results.json"
    if published.is_file() and json.loads(published.read_bytes())["run"]["effective"] != digests:
        raise RuntimeError("Effective inputs changed. See the archived derived observations.")
    f_hold = endpoints(panel, hours, True)
    f_hold.to_csv(ROOT / "holdout.csv")
    scores = combine(f_dev, f_hold, dev)
    scores["coverage"] = dict(development=dev["coverage"], holdout=coverage(f_hold, hours))
    scores["run"] = dict(definition_commit=PROTOCOL, definition_sha256=DEFINITION, seal=seal,
                         opened_utc=(ROOT / "holdout.opened").read_text(), effective=digests,
                         completed_utc=dt.datetime.now(UTC).isoformat())
    print("Study sealed", save("scores.json", scores))
    print(scores["verdict"], scores["samples"]["holdout"]["cells"][PRIMARY])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["development", "holdout"])
    stage = parser.parse_args().stage
    development() if stage == "development" else holdout()
