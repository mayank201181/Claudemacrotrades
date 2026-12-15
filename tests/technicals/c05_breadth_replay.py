"""Reproduce E3 from the public captures collected for C05, without raw output.

From the code checkout, point --cache at the parent of the tl1/ and tech/
directories from the C05 collectors, and --data at the directory containing
the corresponding trend-data/ and technicals-data/ snapshots.

    PYTHONPATH=. python tests/technicals/c05_breadth_replay.py --cache CACHE --data DATA
"""
from collections import Counter, defaultdict
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import statistics
from zoneinfo import ZoneInfo

import pandas as pd

from scripts import freshness
from scripts.trendlabels import breadth, trendlabels

TARGETS = "USD EUR JPY GBP AUD NZD CAD CHF NOK SEK CNH KRW SGD INR".split()
CLASSES = "g10_fx asia_fx em_fx rates equities commodities".split()
FX = CLASSES[:3]
ASIA = set("CNH CNY HKD IDR INR KRW MYR PHP SGD THB TWD".split())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(cache, data):
    labels = json.loads((data / "trend-data/labels.json").read_bytes())
    catalog = json.loads((data / "technicals-data/index.json").read_bytes())
    files, classes, lags = {}, {}, {}
    for r in labels["rows"]:
        s = r["asset"]
        files[s] = cache / "tl1" / (s + ".csv")
        classes[s], lags[s] = r["cls"], r["sessions_behind"]
        if r["cls"] == "fx":
            classes[s] = "asia_fx" if r["asia_fx"] else "em_fx" if s in ("USDMXN", "USDBRL", "USDZAR") else "g10_fx"
    for item in catalog["assets"]:
        s = item["id"]
        if s in files or item["instrumentType"] != "spot_fx":
            continue
        files[s] = cache / "tech" / (s + ".csv")
        classes[s] = ("g10_fx" if item["group"] == "FX G10" else
                      "asia_fx" if ASIA.intersection((s[:3], s[3:])) else "em_fx")
    frames = {s: pd.read_csv(p, parse_dates=["date"], index_col="date", float_precision="round_trip")
              for s, p in files.items()}
    inputs = hashlib.sha256("".join(digest(files[s]) for s in sorted(files)).encode()).hexdigest()
    return labels["generated_utc"], frames, classes, lags, inputs


def observations(frame, name, cls):
    bars = [(x.Index.date(), x.close, None if pd.isna(x.high) else x.high,
             None if pd.isna(x.low) else x.low) for x in frame.itertuples()]
    history = trendlabels.compute({"id": name, "cls": "fx" if cls in FX else cls}, bars)[0]
    # Reference from the same input signs. Track a set of weeks with an event.
    dates = {}
    weeks = set()
    for i, r in enumerate(history):
        date = r["date"]
        week = date.isocalendar()[:2]
        prev = history[i-1] if i else None
        if prev and r["mom"] != prev["mom"] and r["short"] * r["mom"] == -2:
            weeks.add(week)
        dates[date] = dict(primary_up=None if r["primary"] is None else r["primary"] > 0,
                           short_up=r["short"] == 1,
                           turned_week=week in weeks if week != history[0]["date"].isocalendar()[:2] else None)
    return history, dates


def rank(shares, index, weekly):
    d = index[-1]
    prior = [shares[p] for p in index[-1261:-1] if p in shares and (not weekly or p.weekday() == d.weekday())]
    if d not in shares or len(prior) < (52 if weekly else 252):
        return None, len(prior)
    score = sum((x < shares[d]) + 0.5*(x == shares[d]) for x in prior)
    return round(100*score/len(prior), 2), len(prior)


def run(as_of, frames, classes, known):
    day = dt.datetime.fromisoformat(as_of).astimezone(ZoneInfo("America/New_York")).date()
    fx = [d.date() for d in pd.bdate_range(end=day, periods=1360)
          if freshness.is_session("FX", d.date())][-1262:]
    end = {s: frame.index[-1].date() for s, frame in frames.items()}
    lag = {s: known.get(s, sum(d > end[s] for d in fx)) for s in frames}
    states, obs = {}, {}
    for s in frames:
        states[s], obs[s] = observations(frames[s], s, classes[s])
    candidate = breadth.build_breadth(frames, classes, as_of, states=states, behind=lag)
    json.dumps(candidate, allow_nan=False)
    errors, checked = defaultdict(float), Counter()

    def check(key, got, expected, limit=0):
        checked[key] += 1
        if got is None or expected is None or not isinstance(expected, (float, int)):
            assert got == expected, key
        else:
            difference = abs(got - expected)
            assert difference <= limit, (key, difference)
            errors[key] = max(errors[key], difference)

    for cls in CLASSES:
        members = [s for s in frames if classes[s] == cls]
        if not members:
            continue
        result = candidate["breadth"][cls]
        dates = fx if cls in FX else sorted({day for s in members for day in frames[s].index.date})
        current = dates[-1]
        fresh = {s for s in members if end[s] == current and not lag[s]}
        check("as_of", result["as_of"], as_of)
        check("last_bar_date", result["last_bar_date"], current.isoformat())
        check("sessions_behind", result["sessions_behind"], 0)
        check("n_members", result["n_members"], len(members))
        check("n_fresh", result["n_fresh"], len(fresh))
        check("partial", result["partial"], len(fresh) < len(members))
        for metric in ("primary_up", "short_up", "turned_week"):
            weekly = metric == "turned_week"
            panel, shares = {}, {}
            for d in dates[-1262:]:
                names = fresh if d == current else members
                values = {s: obs[s][d][metric] for s in names if d in obs[s] and obs[s][d][metric] is not None}
                panel[d] = values
                if values:
                    shares[d] = sum(values.values()) / len(values)
            actual = result[metric]
            check("n", actual["n"], len(panel[current]))
            key = "n_turned" if weekly else "n_up"
            check(key, actual[key], sum(panel[current].values()))
            check("share_pct", actual["share_pct"], 100*shares[current], .005001)
            pct, count = rank(shares, dates, weekly)
            prior, previous = rank(shares, dates[:-1], weekly)
            delta = round(pct - prior, 2) if pct is not None and prior is not None else None
            for k, v in (("pct5y", pct), ("n5y", count), ("prior_pct5y", prior), ("prior_n5y", previous),
                         ("delta_pctile_1d", delta), ("prior_n", len(panel[dates[-2]])),
                         ("prior_partial", len(panel[dates[-2]]) < len(members))):
                check(k, actual[k], v)
            check("prior_date", result["prior_date"], dates[-2].isoformat())
            for h, suffix in [(5, "1w"), (20, "1m")]:
                baseline = dates[-1-h]
                common = panel[current].keys() & panel[baseline].keys()
                diff = sum(panel[current][s] - panel[baseline][s] for s in common)
                check("date_"+suffix, result["date_"+suffix], baseline.isoformat())
                check("n_"+suffix, actual["n_"+suffix], len(common))
                change = 100*diff/len(common) if common else None
                check("delta_"+suffix+"_pp", actual["delta_"+suffix+"_pp"], change, .005001)

    quotes = {s: dict(zip(f.index.date, f.close)) for s, f in frames.items() if classes[s] in FX and len(s) == 6}
    computed = 0
    for ccy in TARGETS:
        row = candidate["strength"][ccy]
        pairs = sorted(s for s in quotes if ccy in (s[:3], s[3:]))
        assert len({frozenset((s[:3], s[3:])) for s in pairs}) == len(pairs)
        last = max(end[s] for s in pairs)
        check("as_of", row["as_of"], as_of)
        check("last_bar_date", row["last_bar_date"], last.isoformat())
        check("sessions_behind", row["sessions_behind"], sum(d > last for d in fx))
        check("n_pairs", row["n_pairs"], len(pairs))
        partial = False
        for horizon in (5, 20, 60):
            got = row["windows"][str(horizon)]
            start = fx[-1-horizon]
            used = [s for s in pairs if not lag[s] and fx[-1] in quotes[s] and start in quotes[s]]
            partial |= len(used) < len(pairs)
            check("pairs", got["pairs"], used)
            check("n", got["n"], len(used))
            check("start", got["start"], start.isoformat() if last == fx[-1] else None)
            if not used:
                assert got["log_pct"] is got["z2y"] is got["stronger_pct"] is None
                continue
            sample = []
            for j in range(len(fx)-505, len(fx)):
                d0, d1 = fx[j-horizon], fx[j]
                if all(d0 in quotes[s] and d1 in quotes[s] for s in used):
                    log_moves = [math.log(quotes[s][d1]/quotes[s][d0]) * (1 if ccy == s[:3] else -1)
                                 for s in used]
                    sample.append(100*statistics.mean(log_moves))
            past, value = sample[:-1], sample[-1]
            z = (value-statistics.mean(past))/statistics.stdev(past) if len(past) >= 126 else None
            check("log_pct", got["log_pct"], value, .0000005001)
            check("stronger_pct", got["stronger_pct"], 100*sum(x > 0 for x in log_moves)/len(used), .005001)
            check("n2y", got["n2y"], len(past))
            check("z2y", got["z2y"], z, .00005001)
            computed += 1
        check("partial", row["partial"], partial)
    return dict(as_of=as_of, assets=len(frames), classes=len({classes[s] for s in frames}), currencies=len(TARGETS),
                strength_windows=computed, checks=checked, max_abs_diff=errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    now, frames, classes, lag, checksum = load(args.cache, args.data)
    current = run(now, frames, classes, lag)
    # Repeat on the latest calendar date shared by the USD legs of all
    # requested currencies. This gives full coverage even on a delayed pull.
    direct = [s for s in frames if classes[s] in FX and s[:3] in TARGETS and s[3:] in TARGETS
              and "USD" in (s[:3], s[3:])]
    cut = max(set.intersection(*(set(frames[s].index.date) for s in direct)))
    same = {s: f.loc[:cut] for s, f in frames.items() if classes[s] in FX}
    cutoff = dt.datetime.combine(cut, dt.time(hour=18), ZoneInfo("America/New_York")).astimezone(dt.UTC)
    previous = run(cutoff.isoformat(), same, classes, {})
    assert previous["strength_windows"] == len(TARGETS)*3
    print(json.dumps(dict(input_hash=checksum, candidate_sha256=digest(Path(breadth.__file__)),
                          verifier_sha256=digest(Path(__file__)), current=current, common_fx_date=previous,
                          verdict="All checks passed within display precision"), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
