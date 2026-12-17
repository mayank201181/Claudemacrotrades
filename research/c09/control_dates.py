"""Rebuild the US comparison pools for the 20 frozen questions from public signs.

This is a readback of existing odds_splits and redteam_b comparisons. No raw
prices, alternate triggers or validation outcomes enter. Conditional inclusion
weights describe the existing controls, they do not change any rates.
"""
from __future__ import annotations

from argparse import ArgumentParser
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
from fractions import Fraction
import gzip
import io
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY = timedelta(days=1)
REGIMES = ("bull", "bear", "hiking", "cutting", "pause", "high_vix", "low_vix")
ERAS = ("pre2000", "2000_17", "2018plus")
POOLS = ("all", "same_state", "same_transition")


def rows(name):
    with (gzip.open if name.endswith(".gz") else open)(HERE/name, "rt", newline="") as f:
        yield from csv.DictReader(f)


def encode(table):
    stream = io.StringIO()
    w = csv.DictWriter(stream, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return stream.getvalue().encode()


def source_data(roster):
    needed = {q[k] for q in roster for k in ("signal", "confirm")} - {"-1"}
    starts = {r["signal"]: int(r["discovery_start"][:4]) for r in rows("signals.csv") if r["signal"] in needed}
    tapes, flags = defaultdict(list), defaultdict(dict)
    for name in ("discovery_clocks.csv.gz", "common_clocks.csv.gz"):
        with gzip.open(HERE/name, "rt") as stream:
            header = next(stream).strip()
            assert header in ("signal,month,available,direction,eligible", "signal,year,month,available,direction,eligible")
            for line in stream:
                k, fields = line.split(",", 1)
                if k not in needed:
                    continue
                *later, _, pub, side, _ = fields.split(",")
                y = int(later[0]) if later else starts[k]
                tapes[k, y].append((date.fromisoformat(pub), int(side)))
    for seq in tapes.values():
        assert [d for d, side in seq] == sorted({d for d, side in seq})
    for r in rows("state_clocks.csv.gz"):
        group = int(r["start"]), r["symbol"], r["state"]
        flags[group][date.fromisoformat(r["date"])] = int(r["value"])
    targets = {(r["instrument"], r["horizon"]): r["target"] for r in rows("targets.csv")
               if r["mode"] == "forward" and r["sign"] == "1" and r["economy"] == "USA"}
    paths = {targets[q["market"], q["horizon"]]: {} for q in roster}
    for r in rows("market_signs.csv.gz"):
        if r["target"] in paths:
            paths[r["target"]][date.fromisoformat(r["date"])] = (
                date.fromisoformat(r["end"]) if r["end"] else None, int(r["sign"]))
    phase = {date.fromisoformat(r["date"]): r for r in rows("phase_review.csv")
             if r["decision"] == "1" and r["partial"] == "0"}
    return starts, tapes, flags, targets, paths, phase


def reports(seq, stamp, low, high, side):
    a = bisect_left(seq, (stamp-high*DAY, -2))
    b = bisect_right(seq, (stamp-low*DAY, 2))
    return b-a, next((d for d, value in reversed(seq[a:b]) if value == side), None)


def regime(flags, year, d, alternatives):
    choices = [k for k in alternatives if flags[year, "USA", k][d] == 1]
    assert len(choices) <= 1
    return choices[0] if choices else "unknown"


def dates(q, source):
    starts, tapes, flags, targets, paths, phase = source
    legs = [(q["signal"], int(q["side"]))]
    if q["confirm"] != "-1":
        legs.append((q["confirm"], int(q["side2"])))
    state = q["state"]
    symbol = q["market"] if state in ("above_ma", "high_rv") else "USA"
    first = max([1976 if state == "slope_pos" else 1970]+[starts[i] for i, _ in legs])
    low, high = int(q["from_days"]), int(q["to_days"])
    required = 5 if q["window"] == "0" else 7
    gap = max(270, high-low)
    path = paths[targets[q["market"], q["horizon"]]]
    previous, last, prior = False, None, -1
    for d in sorted(d for d in phase if d.year >= first):
        y = phase[d]
        x = 1 if state == "all" else flags[first, symbol, state][d]
        checks = [reports(tapes[i, first], d, low, high, side) for i, side in legs]
        eligible = all(count >= required for count, _ in checks) and x >= 0
        fired = all(t is not None for _, t in checks)
        active = eligible and fired and x == 1
        status = "off"
        if active:
            if previous:
                status = "continuing"
            elif last is not None and (d-last).days <= gap:
                status = "cooldown"
            else:
                status, last = "fresh", d
        # Establish the entire run before checking terminal data or including a date in the pool.
        stop, value = path.get(d, (None, -9))
        if eligible and y["phase"] and stop:
            assert value in (-1, 0, 1) and stop > d
            yield dict(id=q["id"], date=d, end=stop, hit=int(value == int(q["target_sign"])),
                       phase=y["phase"], phase_conflict=int(y["same_issue_agrees"] == "0"),
                       trend=regime(flags, first, d, ("bull", "bear")),
                       fed=regime(flags, first, d, ("hiking", "cutting", "pause")),
                       vix=regime(flags, first, d, ("high_vix", "low_vix")),
                       state=x, prior_state=prior, releases=int(fired), status=status)
        previous, prior = active, x


def inside(r, sample):
    if sample == "all":
        return True
    if sample == "pre2000":
        return r["end"].year < 2000
    if sample == "2000_17":
        return r["date"].year >= 2000 and r["end"].year < 2018
    if sample == "2018plus":
        return r["date"].year >= 2018
    if sample in ("same_state", "same_transition"):
        return r["state"] == 1
    assert sample in REGIMES
    return sample in (r["trend"], r["fed"], r["vix"])


def groups(panel, sample):
    pooled = defaultdict(list)
    for r in panel:
        if inside(r, sample):
            key = r["date"].month, r["phase"], r["prior_state"] if sample == "same_transition" else None
            pooled[key].append(r)
    return list(pooled.values())


def verify(stats, reference):
    for k, v in stats.items():
        if v is None:
            assert not reference[k], (reference["id"], k, reference[k])
        else:
            assert math.isclose(float(v), float(reference[k]), abs_tol=2e-10, rel_tol=2e-11), (reference["id"], k, v, reference[k])


def margins(panel, sample):
    """Every stratum can be read as four counts, including the cases in their own pool."""
    acc = Counter()
    expected = Fraction()
    for grp in groups(panel, sample):
        cases = [r for r in grp if r["status"] == "fresh"]
        n, k = len(grp), len(cases)
        h, j = sum(r["hit"] for r in grp), sum(r["hit"] for r in cases)
        acc.update(n_events=sum(r["status"] != "off" for r in grp), n_episodes=k, hits=j,
                   n_base=n, base_hits=h, free=k if k < n else 0, multiyear=k if k < n else 0)
        expected += Fraction(k*h, n)
        if sample in POOLS:
            for r in grp:
                for field, value in zip(("n", "hits", "cases", "case_hits"), (n, h, k, j)):
                    r[sample+"_"+field] = value
    n, b = acc["n_episodes"], acc["n_base"]
    return dict(n_events=acc["n_events"], n_episodes=n, hits=acc["hits"], n_base=b,
                base_hits=acc["base_hits"], expected=expected, free=acc["free"], multiyear=acc["multiyear"],
                hit_rate=Fraction(acc["hits"], n) if n else None, matched=expected/n if n else None,
                base=Fraction(acc["base_hits"], b) if b else None,
                lift_pp=100*(acc["hits"]-expected)/n if n else None)


def check(q, panel, splits, original, red):
    stats = {}
    for name in (*ERAS, *REGIMES, *POOLS):
        stats[name] = margins(panel, name)
        if name == "same_state" and q["state"] == "all":
            assert stats[name] == stats["all"]
        elif name != "same_transition":
            verify(stats[name], splits.pop((q["id"], name)))
    verify(stats["all"], q)
    verify({"same_transition_lift_pp": stats["same_transition"]["lift_pp"],
            "same_transition_free": stats["same_transition"]["free"],
            "in_state_free": stats["same_state"]["free"],
            "in_state_lift_pp": stats["same_state"]["lift_pp"]}, red[q["id"]])
    for r in panel:
        for name in POOLS[1:]:
            for field in ("n", "hits", "cases", "case_hits"):
                r.setdefault(name+"_"+field, "")
        if r["status"] == "fresh":
            a = original.pop((q["id"], str(r["date"])))
            assert r["phase"] == a["phase"] and r["end"].isoformat() == a["end"]
            assert a["hit"] == str(bool(r["hit"])) and a["trend"] == r["trend"] and a["fed"] == r["fed"]
            assert r["vix"].removesuffix("_vix") == a["vix"]
            verify({"matched": Fraction(r["all_hits"], r["all_n"])}, a)


def describe(panel):
    """Decompose existing matched weight without changing a pool or measuring a new hit rate."""
    cases = [r for r in panel if r["status"] == "fresh"]
    n = len(cases)

    def mass(key):
        return sum(Fraction(r["all_cases"], r["all_n"]) for r in panel if key(r))

    result = dict(id=panel[0]["id"], eligible=len(panel), cases=n, weighted_dates=sum(r["all_cases"] > 0 for r in panel))
    weights = dict(state=mass(lambda r: r["state"] == 1),
                   release=mass(lambda r: r["releases"] == 1),
                   active=mass(lambda r: r["status"] != "off"),
                   case=mass(lambda r: r["status"] == "fresh"),
                   phase_conflict=mass(lambda r: r["phase_conflict"] == 1))
    # For an individual case, the chance of the same transition is the number
    # of dates sharing its present and prior state divided by the original pool.
    weights["transition"] = sum(Fraction(r["same_transition_n"], r["all_n"]) for r in cases)
    assert mass(lambda _: True) == n
    assert 0 <= weights["case"] <= weights["active"] <= weights["state"] <= n
    # Another case in the pool can have a different prior state.
    assert 0 <= weights["transition"] <= weights["state"]
    result.update({k+"_weight_pct": float(100*v/n) for k, v in weights.items()})
    for x in POOLS:
        support = Counter()
        for r in cases:
            N, H, K, J = (r[x+"_"+k] for k in ("n", "hits", "cases", "case_hits"))
            assert 0 < K <= N and 0 <= J <= K and 0 <= H-J <= N-K
            support["free"] += N > K
            support["variable"] += N > K and 0 < H < N
            support["both_outside_cases"] += 0 < H-J < N-K
        result.update({x+"_"+k: v for k, v in support.items()})
    return result


def contributions(panel):
    """Attribute each existing spread to its original cases. Keep the full denominator."""
    cases = [r for r in panel if r["status"] == "fresh"]
    n = len(cases)
    output = []
    for prior in sorted({r["prior_state"] for r in cases}):
        subset = [r for r in cases if r["prior_state"] == prior]
        strata = groups(subset, "same_transition")
        counts = Counter()
        for group in strata:
            r = group[0]
            N, H, K, J = (r["same_transition_"+k] for k in ("n", "hits", "cases", "case_hits"))
            assert len(group) == K and sum(g["hit"] for g in group) == J
            counts.update(outside_dates=N-K, free_strata=int(N > K), free=K*int(N > K),
                          variable_strata=int(N > K and 0 < H < N), variable=K*int(N > K and 0 < H < N),
                          both_outside_cases=K*int(0 < H-J < N-K))
        out = dict(id=cases[0]["id"], prior_state=prior, cases=len(subset), strata=len(strata), **counts)
        for pool in POOLS:
            total = Fraction()
            for r in subset:
                contribution = 100*(r["hit"]-Fraction(r[pool+"_hits"], r[pool+"_n"]))/n
                r[pool+"_contribution_pp"] = float(contribution)
                total += contribution
            out[pool+"_contribution_pp"] = float(total)
        output.append(out)
    for r in panel:
        for pool in POOLS:
            r.setdefault(pool+"_contribution_pp", "")
    return output


def build():
    roster = list(rows("shortlist.csv"))
    source = source_data(roster)
    splits = {(r["id"], r["sample"]): r for r in rows("odds_splits.csv")}
    episodes = {(r["id"], r["decision"]): r for r in rows("odds_episodes.csv") if r["sample"] == "discovery"}
    red = {r["id"]: r for r in rows("redteam_b.csv")}
    match = {r["id"]: r for r in rows("matching.csv") if r["id"].startswith("Q")}
    assert len(splits) == 235 and len(episodes) == 486
    eligible, summary, detail = [], [], []
    for q in roster:
        panel = list(dates(q, source))
        check(q, panel, splits, episodes, red)
        out = describe(panel)
        verify({"expected_case_overlap": out["case_weight_pct"]*out["cases"]/100,
                "variable": out["all_variable"]}, match[q["id"]])
        parts = contributions(panel)
        verify({field: math.fsum(v[pool+"_contribution_pp"] for v in parts)
                for pool, field in zip(POOLS, ("lift_pp", "in_state_lift_pp", "same_transition_lift_pp"))}, red[q["id"]])
        for k in ("free", "variable", "both_outside_cases"):
            assert sum(v[k] for v in parts) == out["same_transition_"+k]
        eligible.extend(panel)
        summary.append(out)
        detail.extend(parts)
    assert not episodes and not splits and len(eligible) == 10734
    return eligible, summary, detail


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    eligible, summary, detail = build()
    print("Eligible rows", len(eligible), "onsets", sum(r["cases"] for r in summary))
    for name, records in (("control_dates.csv.gz", eligible), ("control_support.csv", summary),
                          ("transition_support.csv", detail)):
        path = HERE/name
        if args.check:
            content = gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes()
            assert content == encode(records)
        else:
            data = encode(records)
            path.write_bytes(gzip.compress(data, mtime=0) if name.endswith(".gz") else data)
    for k in POOLS:
        print(k, *[sum(r[k+"_"+j] for r in summary) for j in ("free", "variable", "both_outside_cases")])


if __name__ == "__main__":
    main()
