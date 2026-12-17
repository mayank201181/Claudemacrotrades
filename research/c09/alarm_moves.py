"""Reconcile the 15 A4 rows to their archived US windows, with no change in dates or weights.

Use integer basis points, scalar log returns, exact masses and the original
US market dates. Secondary copies are checked only at the same dates.
Do not consult cross-country data or the early US holdouts.
"""

from argparse import ArgumentParser
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
import json
from math import isclose, isfinite, log, sqrt
from pathlib import Path
from statistics import quantiles, stdev

from alarm_windows import ROOT, calendars, records, save
from path_check import checked, comparisons, direction, read

# The yield and curve windows begin strictly after May 1976. DXY starts in 1971.
ALLOWED = {
    "US2Y": ("L1", "bp", 1),
    "US10Y-US2Y": ("L1", "bp", 1),
    "SP500TR": ("L2", "pct", 1),
    "SPX_RV63": ("L2", "vol_points", -1),
    "DXY": ("L3", "pct", -1),
}


def rate(value):
    b = Decimal(value) * 100
    assert b == int(b)
    return int(b)


def yield_legs(two, ten):
    return {"US2Y": two, "US10Y-US2Y": {d: ten[d] - two[d] for d in two.keys() & ten.keys()}}


def archive(work):
    hashes = json.loads((ROOT / "grid.json").read_bytes())["input_hashes"]
    result = defaultdict(dict)
    for name, columns, lower in [
        ("cash.csv", ("US2Y", "US10Y", "SPX", "SP500TR"), "1976-06-01"),
        ("fx.csv", ("DXY",), "1971-01-01"),
    ]:
        for row in read(checked(work / "inputs" / name, hashes[name])):
            if row["date"] < lower:
                continue
            day = date.fromisoformat(row["date"])
            for symbol in columns:
                if row[symbol]:
                    assert day not in result[symbol]
                    result[symbol][day] = rate(row[symbol]) if symbol.startswith("US") else float(row[symbol])
    return dict(
        **yield_legs(result["US2Y"], result["US10Y"]),
        SP500TR=result["SP500TR"],
        SPX_RV63=result["SPX"],
        DXY=result["DXY"],
    )


def other_archives(work):
    sources = defaultdict(dict)
    for sym, source, series in comparisons(work):
        if sym in ("SPX", "DXY"):
            sources["SPX_RV63" if sym == "SPX" else sym][source] = series
    for r in records("alarm_tr.csv"):
        p = checked(work / "market-mirrors" / "bytes" / r["file"], r["sha256"])
        series = {date.fromisoformat(t["Date"][:10]): float(t["Close"]) for t in read(p)}
        assert (str(min(series)), str(max(series)), len(series)) == (r["first"], r["last"], int(r["days"]))
        sources["SP500TR"][p.stem] = series
    rates = defaultdict(dict)
    for r in records("market_inputs.csv"):
        code = r["series"]
        if code in ("DGS2", "DGS10"):
            for t in read(checked(work / "state-audit" / r["file"], r["sha256"])):
                if t["observation_date"] >= "1976-06-01" and t[code] not in ("", "."):
                    d = date.fromisoformat(t["observation_date"])
                    assert d not in rates[code]
                    rates[code][d] = rate(t[code])
    for leg, tape in yield_legs(rates["DGS2"], rates["DGS10"]).items():
        sources[leg]["H15"] = tape
    return sources


def change(values, unit):
    if unit == "bp":
        return values[-1] - values[0]
    if unit == "pct":
        return (values[-1] - values[0]) * 100 / values[0]
    assert unit == "vol_points" and len(values) >= 64

    def realised(x):
        return stdev(log(b / a) for a, b in pairwise(x)) * sqrt(252) * 100

    return realised(values[-64:]) - realised(values[:64])


def weighted(entries, sign):
    """Invert the empirical CDF with exact rational mass, averaging at a boundary."""
    ordered = sorted((x, Fraction(w)) for x, w in entries if w)
    total = sum(w for x, w in ordered)
    assert total > 0 and all(isfinite(x) and w > 0 for x, w in ordered)
    out = dict(n=len(ordered))
    running, quartile = 0, 1
    for i, (x, w) in enumerate(ordered):
        running += w
        while quartile < 4 and 4 * running >= total * quartile:
            boundary = 4 * running == total * quartile
            out[("p25", "median", "p75")[quartile - 1]] = (x + ordered[i + 1][0]) / 2 if boundary else x
            quartile += 1
    out["positive_share"] = float(sum(w for x, w in ordered if x > 0) / total)
    out["directional_share"] = float(sum(w for x, w in ordered if x * sign > 0) / total)
    return out


def reconcile(windows, days):
    leg = windows[0]["leg"]
    lead, unit, sign = ALLOWED[leg]
    fresh = [r for r in windows if r["fresh"] == "1"]
    alarms = Counter(r["alarm"] for r in fresh)
    hits, missed = alarms["hit"], alarms["false"]
    lags = [
        (date.fromisoformat(r["target"]) - date.fromisoformat(r["release"])).days
        for r in fresh
        if r["alarm"] == "hit"
    ]
    lo, middle, hi = quantiles(lags, n=4, method="inclusive")
    out = dict(
        lead=lead,
        leg=leg,
        sessions=windows[0]["sessions"],
        unit=unit,
        expected_direction="up" if sign == 1 else "down",
        first_session=str(days[0]),
        last_session=str(days[-1]),
        n_turns=sum(int(r["required_turn"]) for r in windows),
        n_fresh=len(fresh),
        n_no_phase=alarms["no_phase"],
        n_no_support_after_phase=alarms["incomplete"],
        n_alarms=hits + missed,
        n_alarm_hits=hits,
        n_false_alarms=missed,
        false_alarm_rate=missed / (hits + missed),
        lag_p25_days=lo,
        lag_median_days=middle,
        lag_p75_days=hi,
        n_missing_market=sum(not r["first"] for r in fresh),
        n_unmatched=sum(bool(r["first"]) and r["eligible"] == "1" and r["role"] != "case" for r in fresh),
    )
    samples = defaultdict(list)
    for r in windows:
        if r["role"] == "control":
            for key in ("", "false_"):
                samples[key + "control"].append((r["move"], Fraction(r[key + "weight"])))
        elif r["fresh"] == "1" and r["first"]:
            samples["all"].append((r["move"], 1))
            if r["eligible"] == "1":
                samples["eligible"].append((r["move"], 1))
                if r["alarm"] == "false":
                    samples["false"].append((r["move"], 1))
            if r["role"] == "case":
                samples["matched"].append((r["move"], 1))
                if r["alarm"] == "false":
                    samples["false_matched"].append((r["move"], 1))
    for group, sample in samples.items():
        for field, value in weighted(sample, sign).items():
            out["n_" + group if field == "n" else group + "_" + field] = value
    for prefix in ("", "false_"):
        for field in ("median", "positive_share", "directional_share"):
            delta = out[prefix + "matched_" + field] - out[prefix + "control_" + field]
            if field == "median":
                out[prefix + "median_delta"] = delta
            else:
                out[prefix + field.replace("_share", "_delta_pp")] = 100 * delta
    return out


def month_phase(r):
    return r["release"][5:7], r["phase"]


def trace(windows, dates, base, copies):
    leg, h = windows[0]["leg"], int(windows[0]["sessions"])
    lead, unit, sign = ALLOWED[leg]
    controls = defaultdict(list)
    comparison = defaultdict(list)
    control_signs = []
    for r in windows:
        if not (r["role"] == "control" or (r["fresh"] == "1" and r["first"])):
            continue
        # Restrict access to the exact sessions of each recorded measurement.
        n = 63 if leg == "SPX_RV63" else 0
        i = bisect_left(dates, date.fromisoformat(r["from_date"]))
        grid = dates[i : i + n + h + 1]
        assert str(grid[0]) == r["from_date"] and str(grid[n]) == r["first"] and str(grid[-1]) == r["end"]
        assert len(grid) == h + n + 1 and str(grid[0]) >= ("1971-01-01" if lead == "L3" else "1976-06-01")
        r["move"] = x = change([base[t] for t in grid], unit)
        r["directional"] = int(x * sign > 0)
        role = "control" if r["role"] == "control" else "alarm"
        if role == "control":
            controls[month_phase(r)].append(r["directional"])
        checks, disagreements = [], []
        for name, tape in copies.items():
            checks_for_role = comparison[role, name]
            if all(t in tape for t in grid):
                y = change([tape[t] for t in grid], unit)
                result = (direction(y) == direction(x), abs(y - x))
                checks.append(result)
                checks_for_role.append(result)
                if not result[0]:
                    disagreements.append(f"{name} {render(y)}")
        r["checks"] = len(checks)
        r["agree"] = sum(a for a, _ in checks)
        r["max_difference"] = max((v for _, v in checks), default=None)
        if role == "control":
            control_signs.append(
                dict(
                    lead=lead,
                    leg=leg,
                    sessions=h,
                    release=r["release"],
                    first=r["first"],
                    end=r["end"],
                    unit=unit,
                    move_sign=direction(x),
                    comparisons=len(checks),
                    agree=r["agree"],
                    max_difference=distance(r["max_difference"]),
                    disputed_move=render(x) if disagreements else "",
                    alternatives=" | ".join(disagreements),
                )
            )
    labels = []
    for r in windows:
        if r["fresh"] != "1":
            continue
        matched = r["role"] == "case"
        group = controls[month_phase(r)] if matched else []
        if matched:
            assert len(group) == int(r["controls"]) > 0
        labels.append(
            dict(
                lead=lead,
                release=r["release"],
                phase=r["phase"],
                leg=leg,
                sessions=h,
                unit=unit,
                direction="up" if sign == 1 else "down",
                first=r["first"],
                end=r["end"],
                role=r["role"],
                alarm=r["alarm"],
                target=r["target"],
                known=r["known"],
                move=render(r.get("move")),
                in_direction=r.get("directional"),
                matched_controls=len(group) if matched else None,
                controls_in_direction=sum(group) if matched else None,
                comparisons=r.get("checks"),
                agree=r.get("agree"),
                max_difference=distance(r.get("max_difference")),
            )
        )
    evidence = []
    for (role, name), pairs in sorted(comparison.items()):
        evidence.append(
            dict(
                lead=lead,
                leg=leg,
                sessions=h,
                unit=unit,
                sample=role,
                archive=name,
                total=sum(r["role"] == "control" for r in windows)
                if role == "control"
                else sum(bool(r["first"]) for r in labels),
                covered=len(pairs),
                agree=sum(a for a, _ in pairs),
                largest_difference=distance(max((v for _, v in pairs), default=None)),
            )
        )
    return labels, evidence, control_signs


def render(number):
    return "" if number is None else format(number, ".10f").rstrip("0").rstrip(".")


def distance(number):
    return "" if number is None else format(number, ".8f").rstrip("0").rstrip(".")


def run(work, check):
    seal = json.loads((ROOT / "opening_receipt.json").read_bytes())["phases"]["A4"]
    checked(ROOT / "forward.csv", seal["sha256"]["forward.csv"])
    market, copies = archive(work), other_archives(work)
    dates = calendars(list(records("alarm_inputs.csv.gz")))
    groups = defaultdict(list)
    for r in records("alarm_windows.csv.gz"):
        groups[r["leg"], r["sessions"]].append(r)
    rows, evidence, control_signs, fields = [], [], [], 0
    for ref in records("forward.csv"):
        leg, h = ref["leg"], ref["sessions"]
        windows = groups.pop((leg, h))
        labels, support, signs = trace(windows, dates[leg], market[leg], copies[leg])
        out = reconcile(windows, dates[leg])
        assert out.keys() == ref.keys()
        for k, v in out.items():
            if isinstance(v, str):
                assert v == ref[k], (leg, h, k)
            else:
                assert isclose(v, float(ref[k]), abs_tol=1e-10, rel_tol=1e-12), (leg, h, k, v, ref[k])
        fields += len(ref)
        rows.extend(labels)
        evidence.extend(support)
        control_signs.extend(signs)
    assert not groups and len(rows) == 639 and sum(bool(r["first"]) for r in rows) == 432
    save(rows, "alarm_moves.csv", check)
    save(evidence, "alarm_archives.csv", check)
    assert len(control_signs) == 2337
    save(control_signs, "alarm_control_signs.csv.gz", check)
    print(f"{fields:,} A4 fields agree for 432 measured and 207 unavailable first-fire windows.")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    run(args.work, args.check)
