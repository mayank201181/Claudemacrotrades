"""Reconstruct US prior-day control labels and check their dated source comparisons.

Only the original C08 label enters a match. A second reading of the same
publication checks the effects of revisions at the input level, with no
new dates, controls, outcomes, ranking or holdout observations.
"""
from __future__ import annotations

from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from run_history import encode, phase_calendar
from turn_attribution import CUT, DAY, HERE, rows

ORDER = ("CLI", "IP", "PMI", "EQ")
START = date(1970, 1, 1)


def reader(file):
    with (gzip.open if file.suffix == ".gz" else open)(file, "rt", newline="") as f:
        yield from csv.DictReader(f)


def checked(path, expected):
    assert sha256(path.read_bytes()).hexdigest() == expected, path.name
    return path


def month(d):
    return d.year*12+d.month


def sign(a, b):
    return int(a > b)-int(a < b)


@dataclass(frozen=True)
class Point:
    ref: date
    issue: date
    prior: date | None
    prior_issue: date | None
    direction: int | None


def monthly(ledger):
    """Exact reference gap. Keep the last reference in each joint publication."""
    result = {}
    for m, (d, pub, v) in sorted(ledger.items()):
        assert m == month(d) and d <= pub
        a, b, prev = ledger.get(m-3, (None, None, None))
        if b:
            assert b <= pub
        result[pub] = Point(d, pub, a, b, sign(v, prev) if prev is not None else None)
    return result


def market(path):
    # No earlier quotes, even for warming up the 126-session difference.
    prices = [(date.fromisoformat(r["date"]), Decimal(r["SPX"])) for r in reader(path)
              if r["date"] >= str(START) and r["SPX"]]
    assert [d for d, _ in prices] == sorted({d for d, _ in prices})
    return {d: Point(d, d, prev, prev, sign(v, x))
            for (prev, x), (d, v) in zip(prices, prices[126:]) if (d-prev).days <= 220}


def histories(work):
    hashes = json.loads((HERE/"grid.json").read_text())["input_hashes"]
    paths = {k: checked(work/"inputs"/k, hashes[k]) for k in ("oecd.csv", "usmacro.csv", "cash.csv")}
    expected = json.loads((HERE/"manifest.json").read_text())["c08_sha256"]
    public = checked(work/"research"/"c08"/"macro_dates.csv.gz", expected["macro_dates.csv.gz"])
    names = {k+"_USA": k for k in ORDER[:-1]}
    clocks = {(r["series"], r["date"]): r["available"] for r in reader(public)
              if r["eligible"] == "1" and r["series"] in names}
    ledger = defaultdict(dict)
    for file in ("oecd.csv", "usmacro.csv"):
        for r in reader(paths[file]):
            if r["series"] not in names or r["eligible"] != "1":
                continue
            assert clocks.pop((r["series"], r["date"])) == r["available"]
            d, issue = (date.fromisoformat(r[k]) for k in ("date", "available"))
            kind = names[r["series"]]
            assert month(d) not in ledger[kind]
            ledger[kind][month(d)] = d, issue, Decimal(r["value"])
    assert not clocks
    q = {k: monthly(path) for k, path in ledger.items()}
    q["EQ"] = market(paths["cash.csv"])
    return {k: (sorted(tape), tape) for k, tape in q.items()}


def pick(history, d):
    """Inspect only the latest issue of each kind. A tie triggers fallback."""
    skipped = []
    for k in ORDER:
        stamps, events = history[k]
        i = bisect_right(stamps, d)-1
        if i < 0:
            skipped.append(k+"_absent")
            continue
        point = events[stamps[i]]
        if (d-point.issue).days > (10 if k == "EQ" else 75):
            skipped.append(k+"_expired")
        elif point.direction is None:
            skipped.append(k+"_no_prior")
        elif not point.direction:
            skipped.append(k+"_tie")
        else:
            return k+("+" if point.direction > 0 else "-"), point, "|".join(skipped)
    return "", None, "|".join(skipped)


def cli_editions(work):
    """The OECD edition clock in C08 is the first day of the next month."""
    tape = defaultdict(dict)
    for src in rows("oecd_sources.csv"):
        if not re.fullmatch(r"revision_\d{4}", src["file"]):
            continue
        path = checked(work/"oecd"/"raw"/src["file"], src["sha256"])
        for r in reader(path):
            if (r["REF_AREA"], r["MEASURE"], r["FREQ"]) != ("USA", "LI_AA", "M") or not r["OBS_VALUE"]:
                continue
            edition = date.fromisoformat(r["EDITION"]+"01")
            pub = (edition.replace(day=28)+4*DAY).replace(day=1)
            k = month(date.fromisoformat(r["TIME_PERIOD"]+"-01"))
            assert k not in tape[pub]
            tape[pub][k] = Decimal(r["OBS_VALUE"])
    return tape


def compare_cli(tape, point):
    k = month(point.ref)
    edition = tape[point.issue]
    assert sign(edition[k], tape[point.prior_issue][k-3]) == point.direction
    return point.issue, sign(edition[k], edition[k-3])


def compare_ip(src, point, issues, proofs):
    """Compare annual changes within one INDPRO release. All four months must be there."""
    k = month(point.ref)
    issue = issues[k]
    name = f"vintages/{issue}.csv"
    file = checked(src/name, proofs[name])
    with file.open(newline="") as f:
        data = csv.reader(f)
        assert next(data) == ["observation_date", "INDPRO_"+issue.strftime("%Y%m%d")]
        obs = {month(date.fromisoformat(d)): Decimal(v) for d, v in data if v not in ("", ".")}
    # Cross-multiply positive denominators to preserve ties.
    assert obs[k-12] > 0 and obs[k-15] > 0
    return issue, sign(obs[k]*obs[k-15], obs[k-3]*obs[k-12])


def dated_uses():
    uses = defaultdict(lambda: defaultdict(list))
    for r in rows("state_review.csv"):
        uses[date.fromisoformat(r["date"])]["decision"].append(r["date"])
    for r in rows("odds_episodes.csv"):
        if r["sample"] == "discovery":
            uses[date.fromisoformat(r["decision"])]["mapped"].append((r["id"], r["phase"]))
    for r in rows("episodes.csv"):
        if r["sample"] == "all":
            uses[date.fromisoformat(r["event"])]["primary"].append((r["lead"], r["phase"]))
    for r in rows("alarm_dates.csv"):
        uses[date.fromisoformat(r["first_release"])]["alarm"].append((r["lead"], r["prior_phase"]))
    return uses


def reconstruct(work):
    history = histories(work)
    warm = min(history["EQ"][0])
    assert warm == date(1970, 7, 1)
    dates, labels = phase_calendar(work)
    day, checks = warm, Counter()
    while day <= CUT:
        label, _, _ = pick(history, day)
        assert label == labels[bisect_right(dates, day)-1] and label, day
        checks[label] += 1
        day += DAY
    print("Calendar days rebuilt", sum(checks.values()), checks)
    cli = cli_editions(work)
    ip = {month(date.fromisoformat(r["reference"])): date.fromisoformat(r["alfred"]) for r in rows("ip_months.csv")}
    hashes = {r["file"]: r["sha256"] for r in rows("realtime_sources.csv")}
    cache = {}
    for d, groups in sorted(dated_uses().items()):
        asof = d-DAY
        label = labels[bisect_right(dates, asof)-1]
        point, skip = None, ""
        if asof >= warm:
            actual, point, skip = pick(history, asof)
            assert actual == label
        for group in ("primary", "alarm", "mapped"):
            assert all(name == label for _, name in groups[group]), (d, group)
        def names(kind):
            return "|".join(sorted(k for k, _ in groups[kind]))
        kind = label[:-1]
        stamp = other = same = None
        if kind in ("CLI", "IP") and point is not None:
            if (kind, point) not in cache:
                cache[kind, point] = (compare_cli(cli, point) if kind == "CLI" else
                                      compare_ip(work/"usmacro", point, ip, hashes))
            stamp, other = cache[kind, point]
            if stamp > asof:
                other = None
            else:
                same = int(point.direction == other)
        yield dict(date=d, asof=asof, decision=int(bool(groups["decision"])), partial=int(d == CUT),
                   primary=names("primary"), first_alarm=names("alarm"), onsets=names("mapped"),
                   phase=label, reconstructed=int(point is not None), skipped=skip,
                   reference=point.ref if point else None, available=point.issue if point else None,
                   prior_reference=point.prior if point else None, prior_available=point.prior_issue if point else None,
                   age_days=(asof-point.issue).days if point else None,
                   same_issue_available=stamp, same_issue_direction=other, same_issue_agrees=same)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    records = list(reconstruct(args.work))
    for k in ("primary", "first_alarm", "onsets"):
        print(k, Counter((r["phase"][:-1], r["same_issue_agrees"])
                         for r in records for name in r[k].split("|") if name))
    dest = HERE/"phase_review.csv"
    if args.check:
        assert dest.read_bytes() == encode(records)
    else:
        dest.write_bytes(encode(records))


if __name__ == "__main__":
    main()
