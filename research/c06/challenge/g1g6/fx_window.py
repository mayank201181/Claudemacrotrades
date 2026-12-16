"""Identify different FX window bases using only public dates and derived returns.
Run from the audit checkout with C06_CACHE set to the pinned snapshot directory.
The builder publishes the last five fits immediately before model.to. A full
set rules out a skipped rank-deficient fit. Every fit date implies a print
for its target and all its input factors. A gap with all factors positively
witnessed elsewhere in that same build is therefore a target gap.
"""
import csv
from datetime import date, timedelta
import hashlib
import json
from math import log1p
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = Path(os.environ.get("C06_CACHE", ROOT.parents[2] / "data"))
with (ROOT / "snapshot.csv").open() as stream:
    EXPECTED = {(x["branch"], x["path"]): x["sha256"] for x in csv.DictReader(stream)}


def doc(path):
    raw = (CACHE / "drivers" / path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED["drivers", path]
    return json.loads(raw)


def shift(day, count):
    while count:
        day -= timedelta(days=1)
        count -= int(day.weekday() < 5)
    return day


def observed(model):
    return {date.fromisoformat(d) for d in [*model["prior_fits"], model["to"]]}


def compare():
    drivers, lag = doc("drivers.json"), doc("laggards.json")
    out = {"drivers_build": drivers["built_at"], "scan_build": lag["built_at"], "assets": {}}
    models = {t["key"]: t["model"] for t in drivers["targets"] if t["model"]}
    targets = {t["key"]: t for t in drivers["targets"]}
    scan = {t["key"]: t for t in lag["fx"]}
    for key in ("USDINR", "USDIDR"):
        model = models[key]
        assert len(model["prior_fits"]) == 5 and model["to"] == targets[key]["last_date"]
        fit = observed(model)
        end, start = max(fit), min(fit)
        gaps = sorted({shift(end, n) for n in range((end - start).days) if shift(end, n) >= start} - fit)
        assert len(gaps) > 1
        # Same-build control panels must independently witness every factor.
        witnesses = {}
        for d in gaps:
            seen = {}
            for factor in model["drivers"]:
                controls = [k for k in ("USDSGD", "USDCAD")
                            if d in observed(models[k]) and factor in models[k]["drivers"]]
                assert controls
                seen[factor] = controls[0]
            witnesses[d.isoformat()] = seen
        detail = out["assets"][key] = {"observed_tail": [d.isoformat() for d in sorted(fit)],
                                      "target_gaps_and_factor_witnesses": witnesses, "moves": {}}
        for h, n in (("1w", 5), ("1m", 21), ("3m", 63)):
            v = scan[key]["h"][h]
            assert v["carried_sessions"] == 0 and date.fromisoformat(v["date"]) == end
            # As-of series is a weekday panel with a one-row FX carry.
            grid = shift(end, n)
            earliest = shift(grid, 1)
            # At least these gaps are known inside every observed-close window.
            latest = shift(end, n + len(gaps))
            assert latest < earliest and (n != 5 or start == latest)
            delta = v["move"] - 100 * log1p(targets[key]["moves"][h] / 100)
            detail["moves"][h] = {"driver_base" if n == 5 else "driver_base_no_later_than": latest.isoformat(),
                                  "scan_grid_date": grid.isoformat(), "scan_base_no_earlier_than": earliest.isoformat(),
                                  "residual_pp_after_log_conversion": round(delta, 6),
                                  "within_rounding": abs(delta) <= .0056}
    return out


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
