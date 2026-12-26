#!/usr/bin/env python3
"""Independent public-snapshot audit of US 30-year TIPS settlements, T to T+10."""
import argparse
import csv
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
from bisect import bisect_left
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from statistics import median

CUTOFF = date(2026, 12, 24)
SPLIT = date(2019, 1, 1)
COST = 2
CURVE = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
         "daily-treasury-rate-archives/par-real-yield-curve-rates-{}.csv")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load_curve(root, evidence):
    curve = {}
    for vintage in ("2003-2023", "2024", "2025", "2026"):
        url = CURVE.format(vintage)
        p = root / "source/raw/home.treasury.gov" / digest(url.encode())
        data = p.read_bytes()
        meta = json.loads(p.with_suffix(".json").read_bytes())
        check(meta["url"] == url and meta["sha256"] == digest(data), "curve metadata mismatch")
        evidence[url] = digest(data)
        table = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        for row in table:
            fields = {k.lower(): v for k, v in row.items()}
            day = datetime.strptime(fields["date"], "%m/%d/%Y").date()
            quote = fields["30 yr"]
            if day > CUTOFF or not re.fullmatch(r"-?\d+(\.\d+)?", quote):
                continue
            value = Decimal(quote) * 100
            check(value == int(value) and day not in curve, "unexpected precision or duplicate date")
            curve[day] = int(value)
    return curve


def calendar(root, sources, future, evidence):
    with (sources / "auctions_sources.csv").open(encoding="utf-8-sig") as f:
        urls = {r["key"]: r for r in csv.DictReader(f)}

    def payload(key):
        data = (root / "official" / key).read_bytes()
        check(digest(data) == urls[key]["sha256"], "Treasury calendar evidence mismatch")
        evidence[urls[key]["url"]] = digest(data)
        return data

    schedule = ET.fromstring(payload("usta2026q4"))
    qra = payload("qra2026q4").decode()
    release = re.search(r"<time datetime=[\x22']?(\d{4}-\d\d-\d\d)T", qra)[1]
    check(release == schedule.findtext("StartDate") == future["known_date"], "calendar date mismatch")
    row, = [node for node in schedule.findall("AuctionCalendarDate")
            if node.findtext("SecurityTermWeekYear") == "30-Year" and node.findtext("TIPS") == "Y"]
    terms = {item.tag: item.text for item in row}
    check(terms["SettlementDate"] == future["date"] and
          terms["MaturityDate"] in future["label"] and not future["amount"], "future terms mismatch")
    return {"calendar_start": release, "tentative_terms": terms}


def summary(group):
    # Daily yield changes telescope to the difference between the two closes.
    out = {"n": len(group), "first": min(group), "last": max(group)}
    ranked = sorted(group, key=group.get, reverse=True)
    check(len(ranked) > 3, "insufficient settlement count")
    out["worst_settlement_dates"] = sorted(d for d, v in group.items() if v == min(group.values()))
    out["three_largest_settlement_dates"] = ranked[:3]
    for name, cost in (("gross", 0), ("net", COST)):
        moves = [group[day] - cost for day in ranked]
        n = len(moves)
        wins = sum(x > 0 for x in moves)
        out[name] = dict(sum_bp=sum(moves), mean_bp=sum(moves)/n, median_bp=median(moves),
                         wins=wins, ties=moves.count(0), hit=wins/n, worst_bp=min(moves),
                         best_bp=max(moves), top_three_sum_bp=sum(moves[:3]),
                         excluding_largest_mean_bp=sum(moves[1:])/(n-1),
                         excluding_top_three_mean_bp=sum(moves[3:])/(n-3))
    return out


def audit(root, sources):
    evidence = {}
    curve = load_curve(root, evidence)
    days = sorted(curve)
    gaps = [(b-a).days for a, b in zip(days, days[1:])]
    event_file = sources / "auctions.csv"
    with event_file.open(encoding="utf-8-sig", newline="") as f:
        records = [r for r in csv.DictReader(f)
                   if (r["asset_class"], r["market"], r["kind"], r["sign"]) ==
                   ("government_bonds", "US30Y_TIPS", "bond_settlement", "-1")]
    planned, = [r for r in records if date.fromisoformat(r["date"]) > CUTOFF]
    next_issue = calendar(root, sources, planned, evidence)
    observations, exclusions = {}, {}
    counts = Counter()
    for r in records:
        day = date.fromisoformat(r["date"])
        idx = bisect_left(days, day)
        if day > CUTOFF:
            exclusions[str(day)] = "future"
        elif idx == len(days) or (days[idx]-day).days > 7:
            exclusions[str(day)] = "no anchor within seven days"
        elif r["knowledge"] not in {"by", "exact"} or not r["known_date"] or (
                date.fromisoformat(r["known_date"]) >= days[idx]):
            exclusions[str(day)] = "no confirmed pre-entry knowledge"
        elif idx < 21:
            exclusions[str(day)] = "insufficient prior changes"
        elif idx + 10 >= len(days):
            exclusions[str(day)] = "no full horizon"
        elif max(gaps[idx-21:idx+10]) > 12:
            exclusions[str(day)] = "session gap over 12 days"
        else:
            anchor, exit_day = days[idx], days[idx+10]
            counts["eligible_rows"] += 1
            counts["moved_forward"] += anchor != day
            observations[anchor] = (exit_day, curve[exit_day]-curve[anchor])
    fit = {a: v for a, (b, v) in observations.items() if a < SPLIT and b < SPLIT}
    hold = {a: v for a, (b, v) in observations.items() if a >= SPLIT and b >= SPLIT}
    return dict(cutoff=CUTOFF, cost_bp=COST, source_rows=len(records), excluded=exclusions,
                counts=dict(counts), curve_dates=len(days), first_curve_date=days[0],
                last_curve_date=days[-1], max_calendar_gap=max(gaps),
                boundary_crossings=len(observations)-len(fit)-len(hold),
                all_dates=summary({a: v for a, (_, v) in observations.items()}),
                pre_2019=summary(fit), since_2019=summary(hold), upcoming=next_issue,
                auctions_csv_sha256=digest(event_file.read_bytes()), raw_sha256=evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="public snapshot cache root")
    parser.add_argument("--sources", type=Path, default=Path(__file__).resolve().parents[1] / "sources")
    args = parser.parse_args()
    print(json.dumps(audit(args.root, args.sources), sort_keys=True, indent=2, default=str))
