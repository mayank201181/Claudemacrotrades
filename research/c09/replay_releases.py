"""Audit inherited US discovery assessments against dated issues, outside the outcome code.

Use a directory of the 2,445 normalized public files listed in release_inputs.csv.gz.
Clocks and selected release dates are read only. This code uses no market outcomes.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import fmean
import subprocess
from typing import NamedTuple
from urllib.parse import urlsplit

import pandas as pd

HERE = Path(__file__).resolve().parent
CUT = date(2026, 12, 16)
DAY = timedelta(days=1)
SOURCE = HERE/"release_inputs.csv.gz"
ARCHIVE = "d865b884e11760b0e2463df0b5f7d386b8dd5ae81de453ae511f2a6817499ed8"


def month(d):
    return 12*d.year + d.month - 1


def start(k):
    return date(k//12, k % 12+1, 1)


def end(k):
    return start(k+1)-DAY


class Print(NamedTuple):
    observation: date
    known: date
    x: float
    quality: bool
    live: bool = True


def read_csv(path):
    with (gzip.open(path, "rt") if path.suffix == ".gz" else path.open()) as file:
        yield from csv.DictReader(file)


def verify(raw, work):
    manifest = work/"research"/"c08"/"alt_inputs.csv.gz"
    assert sha256(manifest.read_bytes()).hexdigest() == ARCHIVE
    maps = json.loads((HERE/"manifest.json").read_text())["c08_sha256"]
    for filename in ("alt_map.csv", "classic_map.csv"):
        assert sha256((manifest.parent/filename).read_bytes()).hexdigest() == maps[filename]
    paths = json.loads((HERE/"grid_receipt.json").read_text())["sha256"]
    for filename in ("signals.csv", "common_signals.csv", "discovery_clocks.csv.gz", "common_clocks.csv.gz"):
        assert sha256((HERE/filename).read_bytes()).hexdigest() == paths[filename]
    archive = {r["path"]: r for r in read_csv(manifest)}
    allowed = {"alfred.stlouisfed.org", "fred.stlouisfed.org", "www.eia.gov", "raw.githubusercontent.com"}
    files = {}
    checked = Counter()
    for r in read_csv(SOURCE):
        name = r["file"]
        path = raw/name
        assert path.resolve().is_relative_to(raw.resolve()) and name not in files
        assert urlsplit(r["url"]).hostname in allowed and r["url"].startswith("https://")
        assert sha256(path.read_bytes()).hexdigest() == r["sha256"], name
        if name in archive:
            earlier = archive[name]
            assert earlier["request"] == r["url"] and earlier["sha256"] == r["sha256"]
            checked[name.split("/")[0]] += 1
        files[name] = path
    assert len(files) == 2445
    assert checked == {"vintages": 173, "wei_vintages": 44, "weekly_eia": 801,
                       "WGFUPUS2w.xls": 1, "WKJUPUS2w.xls": 1}
    print("Verified original C08 file hashes", dict(checked), flush=True)
    return files


def table(path, column):
    records = {}
    for r in read_csv(path):
        d = date.fromisoformat(r["observation_date"])
        if d <= CUT and r[column] not in ("", "."):
            assert d not in records
            records[d] = float(r[column])
    return records


def fred(files, symbol):
    return table(files[f"fred/{symbol}.csv"], symbol)


def vintage(files, symbol, number, lag):
    """In the first available issue do not backfill earlier months as first prints."""
    releases = set(files[f"dates/{number}.txt"].read_text().splitlines())
    first = {}
    count = Counter()
    lower = None
    for key in sorted(k for k in files if k.startswith(symbol+"/")):
        stamp = files[key].stem
        assert stamp in releases
        d = date.fromisoformat(stamp)
        vals = table(files[key], symbol+"_"+d.strftime("%Y%m%d"))
        possible = sorted(t for t in vals if t.replace(year=t.year-1) in vals
                          and 1 <= month(d)-month(t) <= 4)
        if lower is None and possible:
            lower = max(possible)
        new = [t for t in possible if lower <= t and t not in first]
        count[len(new)] += 1
        for t in new:
            assert d > end(month(t))
            previous = t.replace(year=t.year-1)
            first[t] = Print(t, d, 100*(vals[t]/vals[previous]-1), True)
    print(symbol, len(first), "new prints per vintage", dict(count), flush=True)
    # The fixed C08 history starts with a delayed, revised prefix.
    values = fred(files, symbol)
    result = list(first.values())
    for t, x in values.items():
        earlier = t.replace(year=t.year-1)
        if t < lower and earlier in values:
            result.append(Print(t, end(month(t))+lag*DAY, 100*(x/values[earlier]-1), False))
    return result, {t: r.known for t, r in first.items()}


def weekly(files):
    """A publication can establish only its own reference Saturday, never a revision."""
    first = defaultdict(dict)
    dates = set(files["dates/180.txt"].read_text().splitlines())
    for key in sorted(k for k in files if k.startswith(("vintages/", "wei_vintages/"))):
        for r in read_csv(files[key]):
            t = date.fromisoformat(r.pop("observation_date"))
            assert t.weekday() == 5
            for label, amount in r.items():
                if amount in ("", "."):
                    continue
                symbol, stamp = label.split("_")
                issue = date.fromisoformat(stamp)
                assert t < issue <= CUT
                if symbol == "WEI":
                    if issue > t+7*DAY:
                        continue
                else:
                    assert symbol in ("ICSA", "CCSA") and issue.isoformat() in dates
                    saturday = issue-((issue.weekday()-5) % 7)*DAY
                    if t != saturday-(7 if symbol == "CCSA" else 0)*DAY:
                        continue
                if t not in first[symbol] or issue < first[symbol][t].known:
                    first[symbol][t] = Print(t, issue, float(amount), True)
                if issue == first[symbol][t].known:
                    assert float(amount) == first[symbol][t].x
    for source, label, lag in [("ICSA", "claims", 12), ("CCSA", "continuing", 19), ("WEI", "wei", 12)]:
        launch = date(2020, 4, 16) if source == "WEI" else date.min
        issue = first[source]
        print(source, "release weeks", len(issue), min(issue), max(issue), flush=True)
        series = [Print(t, max(p.known, launch), p.x, True) for t, p in issue.items()]
        for t, x in fred(files, source).items():
            if t < min(issue):
                series.append(Print(t, max(t+lag*DAY, launch), x, False, t >= launch))
        yield label, series


def energy_issue(path):
    stamp = date.fromisoformat(path.stem)
    text = subprocess.check_output(["pdftotext", "-layout", "-f", "1", "-l", "1", path, "-"]).decode()
    week = re.search(r"Balance Sheet, Week Ending (\d+/\d+/\d{4})", text)
    t = datetime.strptime(week[1], "%m/%d/%Y").date()
    assert t.weekday() == 4 and 3 <= (stamp-t).days <= 12
    # Current-week column only. The same records also show the previous week.
    section = text.split("Products Supplied", 1)[1]
    result = {}
    for series, name in (("petroleum", "Total"), ("jet", "Kerosene-Type Jet Fuel"),
                         ("gasoline", "Finished Motor Gasoline")):
        row = re.search(r"(?m)^\s*\(\d+\)\s*" + name + r"\d*[ .]+([\d,]+)\s+(?:R\s+)?([\d,]+)", section)
        assert row, (path, name)
        value, previous = (int(s.replace(",", "")) for s in row.groups())
        result[series] = Print(t, stamp, value, True), previous
    return result


def energy(files):
    with ThreadPoolExecutor(max_workers=2) as pool:
        data = list(pool.map(energy_issue, [v for k, v in files.items() if k.startswith("weekly_eia/")]))
    for name, key in (("petroleum", "WRPUPUS2w"), ("jet", "WKJUPUS2w"), ("gasoline", "WGFUPUS2w")):
        issues = {d[name][0].observation: d[name] for d in data}
        assert len(issues) == len(data) == 801
        comparisons = [issues[t-7*DAY][0].x == p for t, (_, p) in issues.items() if t-7*DAY in issues]
        print(name, "next release agrees", sum(comparisons), "of", len(comparisons), flush=True)
        x = pd.read_excel(files[key+".xls"], sheet_name="Data 1", skiprows=2).iloc[:, :2].dropna()
        series = [record for record, _ in issues.values()]
        series.extend(Print(t.date(), t.date()+14*DAY, float(v), False)
                      for t, v in x.itertuples(index=False, name=None) if t.date() < min(issues))
        yield name, series


def inputs(files):
    permits, _ = vintage(files, "PERMIT", 27, 60)
    payrolls, clock = vintage(files, "PAYEMS", 50, 30)
    yield "permits", permits
    yield "payrolls", payrolls
    revised = fred(files, "SAHMREALTIME")
    yield "sahm", [Print(t, clock.get(t, end(month(t))+30*DAY), x, False)
                   for t, x in revised.items() if t < min(clock) or t in clock]
    for name, symbol, lag, quality in [
            ("hours", "AWHMAN", 35, False), ("cap_goods", "NEWORDER", 60, False),
            ("freight_tsi", "TSIFRGHT", 90, False), ("cass", "FRGSHPUSM649NCIS", 60, False),
            ("baa", "BAA10YM", 7, True), ("curve2", "T10Y2YM", 7, True),
            ("curve3m", "T10Y3MM", 7, True), ("hy_oas", "BAMLH0A0HYM2", 7, True),
            ("ig_oas", "BAMLC0A0CM", 7, True)]:
        daily = name.endswith("_oas")
        yield name, [Print(t, (t if daily else end(month(t)))+lag*DAY, x, quality)
                     for t, x in fred(files, symbol).items()]
    archive = json.loads(files["pmi-subindices-wayback.json"].read_text())
    assert archive["provenance"] == "wayback-archive"
    gap = []
    for r in archive["observations"]:
        t = date.fromisoformat(r["date"])
        captured = date.fromisoformat(re.search(r"/web/(\d{8})", r["sourceUrl"])[1])
        gap.append(Print(t, max(end(month(t))+8*DAY, captured+DAY), r["newOrders"]-r["inventories"], True))
    yield "ism_gap", gap
    yield from weekly(files)
    yield from energy(files)


def assessments(series, spec):
    """Implement C08's monthly aggregation, lag, quality and live flags with date lists."""
    groups, months = defaultdict(list), {}
    freq = spec["freq"]
    count = {"D": 15, "W": 3, "M": 1}[freq]
    for r in sorted(series):
        assert r.observation <= r.known
        if r.known <= CUT and month(r.observation) < month(CUT):
            groups[month(r.observation)].append(r)
    for k, records in groups.items():
        assert len(records) == len({p.observation for p in records})
        latest = max(p.known for p in records)
        if len(records) < count:
            continue
        if freq != "M":
            if (end(k)-records[-1].observation).days > 7:
                continue
            latest = max(latest, end(k)+DAY)
        months[k] = Print(start(k), latest, fmean(p.x for p in records),
                          all(p.quality for p in records), all(p.live for p in records))

    history = {}
    for k, obs in months.items():
        fn = spec["transform"]
        val, known, quality = obs.x, obs.known, obs.quality
        if fn != "level":
            assert fn in ("delta", "yoy")
            old = months.get(k-12)
            if old is None or (fn == "yoy" and old.x <= 0):
                continue
            val = 100*(val/old.x-1) if fn == "yoy" else val-old.x
            known, quality = max(known, old.known), quality and old.quality
        history[k] = Print(start(k), known, val*int(spec["orientation"]), quality, obs.live)
    published = {}
    for t in sorted(history):
        if not all(k in history and history[k].live for k in range(t-6, t+1)):
            continue
        path = [history[k] for k in range(t-6, t+1)]
        issued = max(r.known for r in path)
        if issued > min(CUT, end(t)+125*DAY):
            continue
        sm = [round(fmean(o.x for o in path[k:k+3]), 10) for k in range(5)]
        centre = sm.pop(2)
        direction = int(centre < min(sm))-int(centre > max(sm))
        # Processing in reference order leaves only the newest month per issue.
        published[issued] = (start(t), direction, int(all(r.quality for r in path)))
    return published


def inherited_paths(names):
    """Native and later-boundary assessment tapes read from the frozen B files."""
    keys, paths = {}, {}
    for suffix in ("", "common_"):
        for r in read_csv(HERE/(suffix+"signals.csv")):
            if r["series"] in names and r["transform"] == "level" and r["rule"] == "C08":
                key = int(r["signal"])
                year = int(r["discovery_start"][:4])
                keys.setdefault(key, (r["series"], year))
                paths[key, year] = {}
    for file in ("discovery_clocks.csv.gz", "common_clocks.csv.gz"):
        with gzip.open(HERE/file, "rt") as f:
            next(f)
            for line in f:
                s, *later, t, d, side, quality = line.strip().split(",")
                key = int(s)
                if key not in keys:
                    continue
                year = int(later[0]) if later else keys[key][1]
                paths[key, year][date.fromisoformat(d)] = date.fromisoformat(t), int(side), int(quality)
    return keys, paths


def missing_claims(source, releases):
    """Find every source week relying on the off-list Labor Department archive.

    Determine coverage by source dates before any assessment comparison. A
    missing monthly aggregate enters seven confirmations directly and another
    seven as the prior-year denominator, including any effects of quality flags.
    """
    result = defaultdict(lambda: defaultdict(list))
    releases_by_week = {
        name: {(r.observation, r.known) for r in releases[name] if r.quality}
        for name in ("claims", "continuing")
    }
    for r in read_csv(source/"alt_inputs.csv.gz"):
        m = re.fullmatch(r"dol(\d{6})\.txt", r["path"])
        if not m:
            continue
        d = datetime.strptime(m[1], "%m%d%y").date()
        sat = d-((d.weekday()-5) % 7)*DAY
        for name, ref in (("claims", sat), ("continuing", sat-7*DAY)):
            if (ref, d) in releases_by_week[name]:
                continue
            for delta in (0, 12):
                for step in range(7):
                    result[name][month(ref)+delta+step].append(d)
    return result


def audit(files, work, private):
    source = work/"research"/"c08"
    settings = {}
    for name in ("classic_map.csv", "alt_map.csv"):
        for spec in read_csv(source/name):
            settings[spec["series"]] = spec
    releases = dict(inputs(files))
    missing = missing_claims(source, releases)
    rebuilt = {name: assessments(values, settings[name]) for name, values in releases.items()}
    keys, paths = inherited_paths(rebuilt)
    assert len(keys) == len(rebuilt)
    links = defaultdict(list)
    for row in read_csv(HERE/"turn_attribution.csv"):
        if row["sample"] == "discovery":
            for j in (1, 2):
                if row[f"turn_{j}"]:
                    links[int(row[f"signal_{j}"])].append(date.fromisoformat(row[f"turn_{j}"]))
    summary, discrepancies, gaps = [], [], []
    for (key, year), ledger in sorted(paths.items()):
        name, native = keys[key]
        omissions = missing.get(name, {})

        def covered(obs):
            t = month(obs[0])
            return t >= 12*year+6 and t not in omissions

        actual = {d: v for d, v in ledger.items() if covered(v)}
        check = {d: v for d, v in rebuilt[name].items() if covered(v)}
        diff = sorted(d for d in actual.keys() | check.keys() if actual.get(d) != check.get(d))
        for d in diff:
            discrepancies.append((name, year, d, actual.get(d), check.get(d)))
        uses = links[key] if year == native else []
        if year == native:
            for d, (ref, side, _) in sorted(ledger.items()):
                if month(ref) in omissions:
                    dates = sorted(omissions[month(ref)])
                    gaps.append(dict(signal=key, series=name, reference=ref, available=d,
                                     signed_turn=int(side != 0), selected_uses=uses.count(d),
                                     archive_issues=len(dates), first_issue=dates[0], last_issue=dates[-1]))
        summary.append(dict(signal=key, series=name, start=year, assessments=len(ledger), checked=len(actual),
                            original_only=len(ledger)-len(actual), differences=len(diff),
                            checked_turns=sum(r[1] != 0 for r in actual.values()),
                            checked_quality=sum(r[2] for r in actual.values()),
                            checked_first=str(min(actual, default="")), checked_last=str(max(actual, default="")),
                            selected_turn_uses=len(uses), selected_turn_uses_checked=sum(t in actual for t in uses)))
    for filename, rows in (("release_check", summary), ("release_gaps", gaps)):
        with (private/(filename+".csv")).open("x") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print("Differences", len(discrepancies), Counter(d[0] for d in discrepancies))
    if discrepancies:
        (private/"differences.txt").write_text("\n".join(map(str, discrepancies))+"\n")
        raise AssertionError("Review release differences")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    assert not args.private.resolve().is_relative_to(HERE.parents[1])
    args.private.mkdir(parents=True, exist_ok=False)
    audit(verify(args.inputs, args.work), args.work, args.private)
