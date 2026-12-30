"""Reprice the frozen week without network access or refitting.

    python code/update_week.py us_chicago --dallas 6.5 --survey 55.9
    python code/update_week.py kr_exports --survey 100

User-entered numbers are scenarios. They do not update the archived forecasts,
model history, timestamps or reference order. The general engine is lean_engine.py.
"""
import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = {s["release"]:s["rules"] for s in json.loads((ROOT/"code/rules.json").read_text())}


def lookup(filename, **filters):
    with (ROOT / "tables" / (filename + ".csv")).open() as f:
        return [r for r in csv.DictReader(f) if all(r[k] == str(v) for k,v in filters.items())]


def number(s):
    if s is None or s == "":
        return None
    result = float(s)
    if not math.isfinite(result):
        raise ValueError("Use a finite number")
    return result


def chicago(dallas):
    rows = lookup("regional_inputs", release="us_chicago", model="late")
    ds, = [r for r in rows if r["series"]=="dallas"]
    pulse = [float(r["input_z"]) for r in rows if r["input_z"]]
    assert len(pulse) == 5
    if dallas is not None:
        z = (dallas - float(ds["past_mean"])) / float(ds["past_sd"])
        pulse.append(min(3., max(-3., z)))
    return float(ds["target_mean"]) + float(ds["target_sd"]) * sum(pulse) / len(pulse)


def update(release, survey=None, dallas=None):
    if dallas is not None and release != "us_chicago":
        raise ValueError("Dallas is a pending input only for Chicago")
    row, = lookup("calendar", release=release)
    quote = number(row["consensus"]) if survey is None else number(survey)
    result = {"release":release, "survey":quote, "dallas_input":number(dallas),
              "scenario":survey is not None or dallas is not None, "rules":[]}
    for rule in SPECS[release]:
        name = rule["name"]
        sel = dict(release=release, model=name, benchmark="consensus")
        b, = lookup("breakpoints", **sel)
        v, = lookup("live_models", **sel)
        gate, measure = number(b["gate"]), number(b["measure_now"])
        if release == "us_chicago" and name=="late":
            measure = chicago(number(dallas))
        raw = None
        if quote is not None and measure is not None and gate is not None:
            if b["measure"] == "benchmark in release units":
                raw = (measure - quote) / 4
            elif rule["kind"] in ("flag","value","surprise"):
                raw = measure * number(v["sd"]) / 4
            elif rule["kind"] == "season":
                raw = measure
            else:
                raise ValueError("Unknown rule")
        active = raw is not None and gate > 0 and abs(raw)>gate
        direction = "above" if active and raw > 0 else "below" if active else (
            "none" if raw is not None else "not tested")
        p = hits = n = None
        if active:
            hist = lookup("directions", **sel, side=1 if raw > 0 else -1)
            hits = int(hist[0]["hits"]) if hist else 0
            n = int(hist[0]["n"]) if hist else 0
            p = (hits+1)/(n+2)
        result["rules"].append(dict(model=name, grade=v["grade"], direction=direction,
            raw=round(raw,6) if raw is not None else None, gate=gate,
            adjusted=round(quote + raw,6) if active else quote, side_hits=hits, side_n=n, p=p))
    ref = result["rules"][0]
    result["lean"] = ("not tested" if quote is None else
                      ref["direction"] if ref["grade"]=="A" else "none")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release",choices=SPECS)
    parser.add_argument("--survey",type=float,help="scenario in the same units as calendar.csv")
    parser.add_argument("--dallas",type=float,help="scenario for Chicago's final input")
    args = parser.parse_args()
    print(json.dumps(update(**vars(args)), allow_nan=False, indent=2))
