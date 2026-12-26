# Independent raw-file replay. No imports from the study.
import csv
import json
import math
import re
import sys
from collections import Counter
from datetime import date
from os import environ
from pathlib import Path
from statistics import mean, median

import numpy as np

SRC = Path(__file__).resolve().parents[2]
WORK = Path(environ["C23_WORK"])
CUTOFF = "2026-12-24"
MISSING = dict(
    vix="no VIX reading",
    dollar="no dollar reading",
    dxy="no DXY reading",
    curve_level="no curve reading",
    curve_slope="no curve slope reading",
)
H = (2, 5, 10, 20)
FUTURES = set("WTI BRENT NATGAS COPPER GOLD_FUT SILVER_FUT".split())
count = Counter()


def csvs(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def eq(a, b, ctx=""):
    if b is None:
        assert a is None, (a, b, ctx)
    elif type(b) in (float, np.float64):
        assert a is not None and math.isclose(a, b, rel_tol=1e-7, abs_tol=1.2e-8), (a, b, ctx)
    else:
        assert a == b, (a, b, ctx)


def windows(c, w, gaps):
    x = np.lib.stride_tricks.sliding_window_view(np.asarray(c), w)
    hi = np.full(len(c), np.nan)
    lo = np.full(len(c), np.nan)
    lo[w - 1 :] = x.min(axis=1)
    hi[w - 1 :] = x.max(axis=1)
    for g in gaps:
        lo[g : g + w - 1] = np.nan
        hi[g : g + w - 1] = np.nan
    width = hi - lo
    width[width <= 0] = np.nan
    return lo, hi, width


def encode(c, lo, hi, width, atr, side, m):
    d = c - lo if side == "low" else hi - c
    thresh = width * 0.1
    inside = d <= thresh + 1e-12 * width
    clear = d > thresh + width * 1e-12 + (m * atr if m else 0)
    code = np.select([inside, clear, ~np.isfinite(width)], ["i", "x", "?"], "o")
    return "".join(code)


def all_runs(code, segments):
    # A maximal known run after a clearance consists of a first hit,
    # any number of middle observations lacking three x's, and the last i.
    results = []
    for left, right in segments:
        for segment in re.finditer("[ix]+[iox]*|o[iox]*", code[left:right]):
            begin = left + segment.start()
            end = left + segment.end()
            a = code.find("xxx", begin, end)
            if a < 0:
                continue
            while a >= 0:
                hit = code.find("i", a + 3, end)
                if hit < 0:
                    break
                a = code.find("xxx", hit, end)
                last = code.rfind("i", hit, end if a < 0 else a)
                if a >= 0:
                    results.append((hit, last, a + 2))
                elif end == len(code):
                    results.append((hit, last, None))
    return results


def record_agg(got, values, side, ctx):
    data = [v for v in values if v is not None]
    eq(got["n"], len(data), ctx)
    for key, func in [("mean", mean), ("median", median), ("worst", min if side == "low" else max)]:
        eq(got[key], func(data) if data else None, ctx + "|" + key)
    count["vectors"] += 1


def checkmarket(row, meta):
    market = row["market"]
    bars = csvs(WORK / "bars" / f"{market}.csv")
    days = [b["date"] for b in bars]
    closes = [float(b["close"]) for b in bars]
    values = [float(b["value"]) if b["value"] else None for b in bars]
    dates = [date.fromisoformat(d) for d in days]
    gaps = {i for i in range(1, len(dates)) if (dates[i] - dates[i - 1]).days > 30}
    cuts = (
        [0]
        + [i for i in range(1, len(dates)) if bars[i]["segment"] != bars[i - 1]["segment"] or i in gaps]
        + [len(dates)]
    )
    blocks = [k for k, (a, b) in enumerate(zip(cuts, cuts[1:])) for _ in range(a, b)]
    ranges = list(zip(cuts, cuts[1:]))
    regs = csvs(WORK / "regimes" / f"{market}.csv")
    rows = csvs(WORK / "atr" / f"{market}.csv")
    atr = np.array([float(b["atr"]) if b["atr"] else np.nan for b in rows])
    proxy = np.array([int(b["is_proxy"]) for b in rows])
    # Independent 14-session TR reconstruction for the audit.
    for i in range(14, len(bars)):
        if blocks[i] != blocks[i - 14]:
            assert np.isnan(atr[i]), (market, days[i], "transition")
            continue
        source = bars[i - 13 : i + 1]
        if all(
            b["high"]
            and b["low"]
            and float(b["low"]) < float(b["high"])
            and float(b["low"]) <= float(b["close"]) <= float(b["high"])
            for b in source
        ):
            expected = (
                sum(
                    max(float(b["high"]), closes[j - 1]) - min(float(b["low"]), closes[j - 1])
                    for j, b in enumerate(source, start=i - 13)
                )
                / 14
            )
            eq(proxy[i], 0, market + days[i])
        else:
            expected = (
                sum(abs(closes[j] - closes[j - 1]) for j in range(i - 13, i + 1))
                * float(rows[i]["ratio"])
                / 14
            )
            eq(proxy[i], 1, market + days[i])
        eq(atr[i], float(expected), market + days[i])
        count["ATR_sessions"] += 1
    unit = "bp" if meta["unit"] == "bp" else "%"

    def move(i, j):
        if i is None or j >= len(days) or blocks[i] != blocks[j]:
            return None
        if values[i] is None or values[j] is None:
            return None
        d = values[j] - values[i]
        if unit == "bp":
            return d
        divisor = abs(closes[i] if market in FUTURES else values[i])
        return 100 * d / divisor if divisor else None

    def checkregime(got, i):
        if i is None:
            assert got is None
            return
        assert got and len(got) >= 15, (market, days[i], got)
        for key, v in got.items():
            expect = regs[i][key] or MISSING.get(key)
            eq(v, expect, market + days[i] + key)
        count["regimes"] += 1

    def checkhist(rec, run, entry, side, code, m, ctx):
        a, b, c = run
        for key, v in (
            ("start", days[a]),
            ("end", days[b]),
            ("confirmed_on", days[c]),
            ("length", b - a + 1),
            ("entry", days[entry] if entry is not None else None),
            ("entry_age", entry - a + 1 if entry is not None else None),
            ("source", bars[a]["segment"]),
            ("unit", unit),
            ("closes_outside", b - a + 1 - code[a : b + 1].count("i")),
            ("proxy_used", bool(m) and bool(proxy[a : c + 1].any())),
        ):
            eq(rec[key], v, ctx + key)
        checkregime(rec["regime"], entry)
        if entry is None:
            checkregime(rec["last_inside_regime"], b)
            checkregime(rec["confirmation_regime"], c)
            count["fallbacks"] += 1
        for h in H:
            expected = move(entry, entry + h) if entry is not None else None
            eq(rec["moves"][str(h)], expected, ctx + "move " + str(h))
            if expected is not None:
                eq(rec["move_dates"][str(h)], days[entry + h], ctx)
            count["past_moves"] += 1
        count["prior_records"] += 1

    def checkgroups(target, code, history, side, N, m, ctx):
        gs = target["groups"]
        by_early = [(a, b, c) for a, b, c in history if b - a + 1 < N]
        by_reached = [(a, b, c) for a, b, c in history if b - a + 1 >= N]
        eq(gs["completed"], len(history), ctx)
        for label, events in [("ended_before", by_early), ("reached", by_reached)]:
            eq(gs[label]["n"], len(events), ctx + label)
            eq(gs[label]["share"], len(events) / len(history) if history else None, ctx + label)
            eq(gs[label]["using_proxy"], sum(bool(proxy[a : c + 1].any()) for a, b, c in events), ctx)
        anchors = [code.index("i", a + N - 1, b + 1) for a, b, c in by_reached]
        show = by_reached or sorted(history, key=lambda r: (-(r[1] - r[0] + 1), -r[0]))[:5]
        eq(len(target["past"]), len(show), ctx)
        for j, (rec, run) in enumerate(zip(target["past"], show)):
            i = anchors[j] if by_reached else None
            checkhist(rec, run, i, side, code, m, ctx + str(j))
        for h in H:
            for label, k in [("from_last_inside_ex_post", 1), ("from_third_outside", 2)]:
                record_agg(
                    gs["ended_before"][label][str(h)], [move(r[k], r[k] + h) for r in by_early], side, ctx
                )
            record_agg(gs["reached"]["from_age"][str(h)], [move(i, i + h) for i in anchors], side, ctx)
        further = []
        for i, (a, b, c) in zip(anchors, by_reached):
            sub = closes[i : b + 1]
            dest = i + sub.index((min if side == "low" else max)(sub))
            further.append(move(i, dest))
        record_agg(gs["reached"]["further_to_extreme"], further, side, ctx)
        all_extremes = []
        for t, (a, b, c) in zip(anchors, by_reached):
            sub = closes[a : b + 1]
            j = a + sub.index((min if side == "low" else max)(sub))
            all_extremes.append(move(t, j))
        record_agg(gs["reached"]["whole_stay_extreme"], all_extremes, side, ctx)
        s = 1 if side == "low" else -1
        odds = gs["conditional_on_reaching"]

        def vol(t):
            if t < 60 or blocks[t - 60] != blocks[t] or None in values[t - 60 : t + 1]:
                return None
            dx = [values[k] - values[k - 1] for k in range(t - 59, t + 1)]
            avg = sum(dx) / 60
            return math.sqrt(sum((d - avg) ** 2 for d in dx) / 59) or None

        scales = [vol(t) for t in anchors]
        for h in H:
            valid = [
                (move(t, t + h), (values[t + h] - values[t]) / (std * math.sqrt(h)))
                for std, t in zip(scales, anchors)
                if std and move(t, t + h) is not None
            ]
            v = odds[str(h)]
            n = len(valid)
            eq(v["n"], n, ctx + "odd n")
            for label, direction in [("bounce", 1), ("continuation", -1), ("flat", 0)]:
                wins = [(x, z) for x, z in valid if (int(s * x > 0) - int(s * x < 0)) == direction]
                eq(v[label + "_share"], len(wins) / n if n else None, ctx + label + " share")
                if direction:
                    record_agg(v[label], [x for x, z in wins], side, ctx + label)
                    record_agg(v[label + "_sigma"], [z for x, z in wins], side, ctx + label + " sigma")
            for label, j in [("", 0), ("_sigma", 1)]:
                x = sorted([row[j] for row in valid], reverse=side == "high")
                eq(v["mean" + label], mean(x) if n else None, ctx + " mean" + label)
                eq(
                    v["worst_tenth_mean" + label],
                    mean(x[: math.ceil(n / 10)]) if n else None,
                    ctx + " tenth" + label,
                )
            if h in (5, 10):
                record = []
                for t, (a, b, c) in zip(anchors, by_reached):
                    if t + h >= len(days) or blocks[t + h] != blocks[t]:
                        continue
                    old = min(s * x for x in closes[a : t + 1])
                    record.append(any(s * x < old for x in closes[t + 1 : t + h + 1]))
                for label, sample in [
                    ("ended", [b - t <= h for t, (_, b, c) in zip(anchors, by_reached)]),
                    ("confirmed", [c - t <= h for t, (_, b, c) in zip(anchors, by_reached)]),
                    ("new_record", record),
                ]:
                    eq(v[label]["n"], len(sample), ctx + label + " n")
                    eq(v[label]["count"], sum(sample), ctx + label + " count")
            count["odds_rows"] += 1
        for h in (10, 60):
            v = odds["first_hit_" + str(h)]
            result = []
            for std, t in zip(scales, anchors):
                if (
                    not std
                    or t + h >= len(days)
                    or blocks[t + h] != blocks[t]
                    or None in values[t : t + h + 1]
                ):
                    continue
                hits = [
                    x - values[t]
                    for x in values[t + 1 : t + h + 1]
                    if abs(x - values[t]) >= std * math.sqrt(10)
                ]
                result.append((s if hits[0] > 0 else -s) if hits else 0)
            eq(v["n"], len(result), ctx + " hit n")
            for label, d in [("bounce_first", 1), ("continuation_first", -1), ("neither", 0)]:
                eq(v[label], result.count(d) / len(result) if result else None, ctx + " " + label)
            count["first_hit_rows"] += 1
        count["clock_windows"] += 1

    eq(days[-1], CUTOFF, market)
    for length in (63, 126, 252, 504, 1260):
        l = str(length)
        c = np.asarray(closes)
        lo, hi, width = windows(c, length, gaps)
        pct = float((c[-1] - lo[-1]) / width[-1]) if np.isfinite(width[-1]) else None
        eq(row["positions"][l], pct, market)
        side = (
            "low"
            if pct is not None and pct <= 0.1 + 1e-12
            else "high"
            if pct is not None and pct >= 0.9 - 1e-12
            else None
        )
        for m, body in ((0.5, row), (1, row["one_margin"]), (0, row["reference"])):
            eq(l in body["zones"], side is not None, market)
            if not side:
                continue
            code = encode(c, lo, hi, width, atr, side, m)
            episodes = all_runs(code, ranges)
            state = body["zones"][l]
            if not episodes or episodes[-1][-1] is not None:
                eq(state["age"], None, market + l)
                continue
            a, b, c0 = episodes[-1]
            past = episodes[:-1]
            N = b - a + 1
            ctx = f"{market}:{m}:{l}:"
            eq(state["side"], side, ctx)
            eq(state["start"], days[a], ctx)
            eq(state["closes_outside"], N - code[a:].count("i"), ctx)
            eq(state["proxy_used"], bool(m) and bool(proxy[a:].any()), ctx)
            eq(state["age"], N, ctx)
            eq(state["rank"], 1 + sum(y - x + 1 > N for x, y, z in past), ctx)
            eq(state["prior_n"], len(past), ctx)
            eq(state["prior_reached"], sum(y - x + 1 >= N for x, y, z in past), ctx)
            count["current_clocks"] += 1
            if not m:
                continue
            target = body if body["past_signal"] == l else state
            checkgroups(target, code, past, side, N, m, ctx)
            checkgroups(
                target["since_2000"],
                code,
                [r for r in past if days[r[0]] >= "2000-01-01"],
                side,
                N,
                m,
                ctx + "since",
            )
    count["markets"] += 1


def audit(path):
    doc = json.loads(path.read_text())
    metadata = {
        x["market"]: x for x in csvs(SRC / "data_sources.csv") if x["status"] in ("use", "range_only")
    }
    eq({x["market"] for x in doc["stale"]}, {k for k, m in metadata.items() if m["end"] < CUTOFF})
    yes = 0
    for i, row in enumerate(doc["markets"]):
        m = row["market"]
        checkmarket(row, metadata[m])
        z = row["zones"].get("252", {})
        n = z.get("prior_n", 0) or 0
        y = bool(n and (n - z["prior_reached"]) / n >= 0.8)
        eq(row["interesting"] == "yes", y, m)
        yes += y
        if i % 10 == 0:
            print(i, m, dict(count), flush=True)
    eq(yes, doc["coverage"]["interesting"])
    print("Verified", dict(count), flush=True)


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv) > 1 else SRC / "today.json")
