"""Verify A4 date selection and attribute the published directional shares.

No path or return is computed. --extract uses only presence flags from cash
and FX captures, plus the original C08 release and phase clocks. --check works
from the signed date inputs in a checkout. No validation inputs are needed.
"""
from __future__ import annotations

import argparse
from base64 import b64decode
from bisect import bisect_left, bisect_right
from collections import defaultdict
import csv
from datetime import date, timedelta
from fractions import Fraction
import gzip
from hashlib import sha256
import io
import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
CUT = date(2026, 12, 16)
SIGNALS = {
    "L1": ("PMI_USA", "1", "USA|macro|IP_USA|trough|0"),
    "L2": ("curve2", "1", "USA|equity10|SPX|stabilisation|0"),
    "L3": ("IP_USA", "-1", "USA|fx|DXY|peak|0"),
}
SYMBOLS = {"cash": ("US2Y", "US10Y", "SPX", "SP500TR"), "fx": ("DXY",)}
LEGS = {"US2Y": ("US2Y",), "US10Y-US2Y": ("US10Y", "US2Y"), "DXY": ("DXY",),
        "SP500TR": ("SP500TR",), "SPX_RV63": ("SPX",)}


def records(name):
    path = ROOT/name
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def save(table, filename, check):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    data = buf.getvalue().encode()
    path = ROOT/filename
    if check:
        actual = path.read_bytes()
        assert (gzip.decompress(actual) if filename.endswith(".gz") else actual) == data
    else:
        path.write_bytes(gzip.compress(data, mtime=0) if filename.endswith(".gz") else data)


def extract(work):
    """Extract only dates and C08 release signs. No market observations are retained."""
    ref = work/"research"/"c08"
    pins = json.loads((ROOT/"manifest.json").read_bytes())["c08_sha256"]
    for name in ("phase_changes.csv.gz", "lead_calendar.csv.gz"):
        assert sha256((ref/name).read_bytes()).hexdigest() == pins[name]
    phases = [(r["date"], r["phase"]) for r in records(ref/"phase_changes.csv.gz") if r["economy"] == "USA"]
    changes, labels = zip(*phases)
    assert changes[0] == "1900-01-01" and list(changes) == sorted(set(changes))
    by_day = defaultdict(dict)
    names = {v[0] for v in SIGNALS.values()}
    for r in records(ref/"lead_calendar.csv.gz"):
        if r["series"] in names:
            t = r["available"]
            assert r["series"] not in by_day[t] and r["direction"] in ("-1", "0", "1")
            by_day[t][r["series"]] = r["direction"]
            by_day[t]["prior_phase"] = labels[bisect_left(changes, t)-1]
    for source, symbols in SYMBOLS.items():
        for r in records(work/"inputs"/(source+".csv")):
            if r["date"] <= str(CUT):
                for symbol in symbols:
                    if r[symbol]:
                        by_day[r["date"]][symbol] = "1"
    fields = ["prior_phase", *sorted(names), *sorted(k for s in SYMBOLS.values() for k in s)]
    return [dict(date=d, **{k: v.get(k, "") for k in fields}) for d, v in sorted(by_day.items())]


def calendars(panel):
    dates = [r["date"] for r in panel]
    assert dates == sorted(set(dates)) and dates[-1] == str(CUT)
    clocks = {}
    for source, symbols in SYMBOLS.items():
        meta = {r["instrument"]: r for r in records(source+"_sources.csv")}
        for symbol in symbols:
            assert all(r[symbol] in ("1", "") for r in panel)
            seq = [r["date"] for r in panel if r[symbol]]
            assert len(seq) == int(meta[symbol]["n"])
            assert sha256(("\n".join(seq)+"\n").encode()).hexdigest() == meta[symbol]["dates_sha256"]
            clocks[symbol] = set(map(date.fromisoformat, seq))
    return {leg: sorted(set.intersection(*(clocks[k] for k in ids))) for leg, ids in LEGS.items()}


def schedule(lead, panel, masks):
    """Use only the date eligibility mask and the already published alarm labels."""
    name, side, code = SIGNALS[lead]
    assert masks["fields"][1] == "alarm_support" and masks["cut"] == str(CUT)
    key = masks["routes"][code][1]
    data = masks["masks"][key]
    assert sha256(data.encode()).hexdigest() == key
    bits = b64decode(data, validate=True)
    origin = date.fromisoformat(masks["origin"])
    gaps = [origin+i*DAY for i in range((CUT-origin).days+1) if not (bits[i//8] & (128 >> (i%8)))]
    gaps.append(CUT+DAY)
    alarms = {r["first_release"]: r for r in records("alarm_dates.csv") if r["lead"] == lead}
    last = None
    for r in panel:
        if not r[name]:
            continue
        t = date.fromisoformat(r["date"])
        assert origin <= t <= CUT
        turn = r[name] == side
        fresh = turn and (last is None or t-last > 270*DAY)
        if turn:
            last = t
        phase = r["prior_phase"]
        full = gaps[bisect_left(gaps, min(t+30*DAY, CUT+DAY))] > t+270*DAY
        eligible = bool(phase) and full
        alarm = alarms.pop(r["date"], {})
        assert bool(alarm) == fresh
        if alarm:
            assert alarm["prior_phase"] == phase and bool(int(alarm["complete"])) == full
            assert (alarm["alarm"] in ("hit", "false")) == eligible
        yield dict(lead=lead, release=t, phase=phase, sign=int(r[name]), required_turn=int(turn),
                   fresh=int(fresh), eligible=int(eligible), alarm=alarm.get("alarm", ""),
                   target=alarm.get("first_target", ""), known=alarm.get("known", ""))
    assert not alarms


def covered(seq, a, b):
    """Inclusive observed-session window. Weekends contribute no weekday coverage."""
    if a < 0 or b >= len(seq):
        return False
    weekdays = sum((seq[a]+i*DAY).weekday() < 5 for i in range((seq[b]-seq[a]).days+1))
    present = sum(t.weekday() < 5 for t in seq[a:b+1])
    return 5*present >= 4*weekdays and all(seq[i]-seq[i-1] <= 7*DAY for i in range(a+1, b+1))


def span(seq, d, horizon, rv):
    a = bisect_right(seq, d)
    if a == len(seq) or seq[a] > d+7*DAY or not covered(seq, a, a+horizon):
        return None
    if rv and (not covered(seq, a-63, a) or not covered(seq, a+horizon-63, a+horizon)):
        return None
    return seq[a-(63 if rv else 0)], seq[a], seq[a+horizon]


def overlaps(x, y):
    # Adjacent return paths may share one endpoint. Volatility spans include the lookback.
    return x["end"] > y["from_date"] and y["end"] > x["from_date"]


def match(assessments, seq, leg, h):
    feasible, pools = [], defaultdict(list)
    for r in assessments:
        dates = span(seq, r["release"], h, leg == "SPX_RV63")
        start, first, end = dates or (None, None, None)
        item = dict(**r, leg=leg, sessions=h, from_date=start, first=first, end=end, role="missing",
                    cases="", false_cases="", controls="", weight="", false_weight="")
        feasible.append(item)
    measured = [r for r in feasible if r["fresh"] and r["end"]]
    for r in feasible:
        if not r["end"]:
            continue
        if not r["eligible"]:
            r["role"] = "unsupported"
        elif r["fresh"]:
            r["role"] = "case"
        elif r["required_turn"]:
            r["role"] = "turn"
        elif any(overlaps(r, case) for case in measured):
            r["role"] = "overlap"
        else:
            r["role"] = "candidate"
        if r["role"] in ("case", "candidate"):
            pools[r["release"].month, r["phase"]].append(r)
    for group in pools.values():
        n = sum(r["role"] == "case" for r in group)
        f = sum(r["alarm"] == "false" for r in group)
        k = len(group)-n
        for r in group:
            r.update(cases=n, false_cases=f, controls=k)
            if k < n:
                r["role"] = "insufficient"
            elif n == 0:
                r["role"] = "unused"
            elif r["role"] == "candidate":
                r.update(role="control", weight=Fraction(n, k), false_weight=Fraction(f, k))
    return feasible

def attribution(r):
    """An accounting identity from forward.csv. No new return sample or hypothesis."""
    n, f = (int(r[k]) for k in ("n_matched", "n_false_matched"))
    assert 0 < f < n

    def observed(prefix, size):
        count = size * float(r[prefix+"_directional_share"])
        assert isclose(count, round(count), abs_tol=1e-9, rel_tol=0)
        return round(count)

    count = observed("matched", n)
    misses = observed("false_matched", f)
    assert 0 <= misses <= f and 0 <= count-misses <= n-f
    base = n*float(r["control_directional_share"])
    false_base = f*float(r["false_control_directional_share"])
    assert 0 <= false_base <= f and 0 <= base-false_base <= n-f
    false_pp = 100*(misses-false_base)/n
    true_pp = 100*(count-misses-base+false_base)/n
    assert isclose(false_pp+true_pp, float(r["directional_delta_pp"]), abs_tol=1e-10)
    return dict(direction=r["expected_direction"], in_direction=count, control_expected=base,
                hits_in_direction=count-misses, hits_expected=base-false_base, hits_contribution_pp=true_pp,
                false_in_direction=misses, false_expected=false_base, false_contribution_pp=false_pp)


def summarize(r, data):
    cases = [x for x in data if x["role"] == "case"]
    controls = [x for x in data if x["role"] == "control"]
    measured = [x for x in data if x["fresh"] and x["end"]]
    eligible = [x for x in measured if x["eligible"]]
    success = [x for x in cases if x["alarm"] == "hit"]
    counts = dict(n_turns=sum(x["required_turn"] for x in data), n_fresh=sum(x["fresh"] for x in data),
                  n_missing_market=sum(x["fresh"] and not x["end"] for x in data),
                  n_all=len(measured), n_eligible=len(eligible), n_unmatched=len(eligible)-len(cases),
                  n_matched=len(cases), n_control=len(controls), n_false=sum(x["alarm"] == "false" for x in eligible),
                  n_false_matched=len(cases)-len(success), n_false_control=sum(x["false_weight"] > 0 for x in controls))
    assert all(counts[k] == int(r[k]) for k in counts), (r["leg"], r["sessions"], counts)
    assert sum(x["weight"] for x in controls) == len(cases)
    assert sum(x["false_weight"] for x in controls) == counts["n_false_matched"]
    assert all(not overlaps(y, x) for y in controls for x in measured)
    assert all(x["first"].isoformat() < x["target"] <= x["known"] for x in success)
    by_end = sum(x["target"] <= str(x["end"]) for x in success)
    known = sum(x["known"] <= str(x["end"]) for x in success)
    assert known <= by_end <= len(success)
    return dict(lead=r["lead"], leg=r["leg"], sessions=r["sessions"], **counts,
                matched_hits=len(success), target_by_end=by_end, known_by_end=known,
                overlapping_controls=sum(any(y is not x and overlaps(x, y) for y in controls) for x in controls),
                **attribution(r))


def build(inputs):
    for file, receipt in (("c08_support.json.gz", "primary_receipt"), ("forward.csv", "opening_receipt")):
        seal = json.loads((ROOT/(receipt+".json")).read_bytes())
        if receipt == "opening_receipt":
            seal = seal["phases"]["A4"]
        assert sha256((ROOT/file).read_bytes()).hexdigest() == seal["sha256"][file]
    masks = json.loads(gzip.decompress((ROOT/"c08_support.json.gz").read_bytes()))
    schedules = {lead: list(schedule(lead, inputs, masks)) for lead in SIGNALS}
    markets = calendars(inputs)
    windows, summary = [], []
    for r in records("forward.csv"):
        leg, h = r["leg"], int(r["sessions"])
        seq = markets[leg]
        assert str(seq[0]) == r["first_session"] and str(seq[-1]) == r["last_session"]
        data = match(schedules[r["lead"]], seq, leg, h)
        summary.append(summarize(r, data))
        windows.extend(data)
    assert len(summary) == 15
    return windows, summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extract", type=Path, help="Work directory with original C08 ledgers and market session dates")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    path = "alarm_inputs.csv.gz"
    panel = extract(args.extract) if args.extract else list(records(path))
    windows, summary = build(panel)
    if args.extract:
        save(panel, path, args.check)
    save(windows, "alarm_windows.csv.gz", args.check)
    save(summary, "alarm_support.csv", args.check)
    print(f"{len(windows):,} assessed windows and all {len(summary)} published comparisons agree.")


if __name__ == "__main__":
    main()
