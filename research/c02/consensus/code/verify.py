"""Independent C02b forecast comparison, with exact inputs and no model imports."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta
from itertools import product
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from math import atan2, comb, cos, fsum, isfinite, pi, sin, sqrt


def ordinal(month):
    """Consecutive integers for months, independently of missing observations."""
    year, number = map(int, month.split("-"))
    if not (1 <= number <= 12 and month == f"{year:04d}-{number:02d}"):
        raise ValueError(f"Invalid month {month}")
    return 12 * year + number - 1


def tenth(value):
    """Number of tenths after nearest-tenth, halves away from zero."""
    rounded = (20 * abs(value.numerator) + value.denominator) // (2 * value.denominator)
    return -rounded if value < 0 else rounded


@lru_cache(maxsize=None)
def gauss_rule(n=64):
    """Generate Gauss-Legendre weights on [0,1] by Newton's method."""
    pairs = []
    for i in range(1, n + 1):
        root = cos(pi * (i - 0.25) / (n + 0.5))
        for _ in range(20):
            a, b = 1.0, root
            for j in range(2, n + 1):
                a, b = b, ((2*j-1)*root*b - (j-1)*a) / j
            derivative = n * (a - root*b) / (1 - root*root)
            step = b/derivative
            if abs(step) <= 2e-16:
                break
            root -= step
        else:
            raise ArithmeticError("Quadrature did not converge")
        pairs.append(((1 + root) / 2, 1 / ((1 - root*root)*derivative**2)))
    return tuple(pairs)


def student_tail(stat, df):
    """Two-sided Student tail via x = sqrt(df) cot(u), giving a sin power integral."""
    def integral(limit):
        return limit * fsum(weight * sin(limit * node)**(df - 1)
                            for node, weight in gauss_rule())
    angle = atan2(sqrt(df), abs(stat))
    return min(1.0, integral(angle) / integral(pi / 2))


def compare_losses(loss_by_month, lag=3):
    """HLN one-step test on dated consensus minus model squared loss."""
    n = len(loss_by_month)
    if n < 5:
        return None, None
    avg = sum(loss_by_month.values(), F(0))/n
    windows = defaultdict(F)
    for date, loss in loss_by_month.items():
        for end in range(date, date + lag + 1):
            windows[end] += loss - avg
    # Each lag-j pair enters lag+1-j times. Unreported months contribute zero.
    long_variance = sum(v*v for v in windows.values()) / (n*(lag + 1))
    if long_variance == 0:
        return None, None
    stat = float(avg) * sqrt(float((n - 1) / long_variance))
    return stat, student_tail(stat, n - 1)


@lru_cache(maxsize=None)
def binomial(hits, n):
    """Two symmetric exact tails under the fair-sign null, capped at unity."""
    if n == 0:
        return None
    return min(1.0, (2*sum(comb(n, j) for j in range(min(hits, n-hits)+1))) / (1 << n))


def ratio(num, den):
    return num / den if den else None


def mean(items):
    return ratio(sum(items, F(0)), len(items))


def summarise(rows, thresholds=("0.05", "0.10", "0.20")):
    """Accept month/model/actual/consensus text fields with blanks for unavailable consensus."""
    by_date = {}
    for row in rows:
        if row["consensus"] == "":
            continue
        date = ordinal(row["month"])
        if date in by_date:
            raise ValueError("Duplicate date in paired panel")
        by_date[date] = tuple(F(row[k]) for k in ("model", "actual", "consensus"))
    n = len(by_date)
    result = {"n": n}
    for name, index in (("model", 0), ("consensus", 2)):
        errors = [r[index]-r[1] for r in by_date.values()]
        result[f"{name}_mae"] = mean([abs(e) for e in errors])
        result[f"{name}_rmse"] = sqrt(mean([e*e for e in errors])) if n else None
        correct = sum(tenth(r[index]) == tenth(r[1]) for r in by_date.values())
        result[f"{name}_correct"] = correct
        result[f"{name}_accuracy"] = ratio(correct, n)
    dated_loss = {t: (c-a)**2 - (m-a)**2 for t, (m, a, c) in by_date.items()}
    result["dm"], result["dm_p"] = compare_losses(dated_loss)
    for threshold in thresholds:
        limit = F(threshold)
        aligned = [(m-c, a-c) for m, a, c in by_date.values() if abs(m-c) >= limit]
        hits = sum(expected*realised > 0 for expected, realised in aligned)
        total = len(aligned)
        nonflat = sum(realised != 0 for _, realised in aligned)
        prefix = "gap" + threshold.replace(".", "")
        result.update({f"{prefix}_{k}": v for k, v in {
            "n": total, "hits": hits, "rate": ratio(hits, total),
            "mean_surprise": mean([r for _, r in aligned]),
            "binom_p": binomial(hits, total), "flats": total - nonflat,
            "nonflat_n": nonflat, "nonflat_rate": ratio(hits, nonflat),
            "nonflat_p": binomial(hits, nonflat)
        }.items()})
    return result


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def unique(rows, names):
    index = {}
    for r in rows:
        key = tuple(r[n] for n in names)
        require(key not in index, f"Duplicate record {key}")
        index[key] = r
    return index


def hashed(path, expected):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"Changed {path.name}")


def projection_check(rows, manifest, ledgers):
    """Verify the public release panel and optionally reconcile it with both full ledgers."""
    keys = manifest["projection_fields"]
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(keys)
    writer.writerows([r[k] for k in keys] for r in rows)
    require(hashlib.sha256(text.getvalue().encode()).hexdigest() == manifest["projection_sha256"],
            "Mismatch in the month, target, actual, model, model_id, split projection")
    if ledgers is None:
        return
    data = unique(rows, ("month", "target"))
    for filename, digest in manifest["ledger_sha256"].items():
        hashed(ledgers/filename, digest)
        for entry in read(ledgers/filename):
            target, model = entry["target"], entry["model"]
            if manifest["model_id"].get(target) != model:
                continue
            key = (entry["origin"], target)
            require(key in data, f"Unexpected or duplicate ledger key {key}")
            projected = data.pop(key)
            require(projected["model_id"] == model and projected["actual"] == entry["actual"]
                    and projected["model"] == entry["forecast"], f"Not original precision at {key}")
    require(not data, f"Missing ledger keys {list(data)[:2]}")


def clock(stamp):
    dt = datetime.fromisoformat(stamp)
    require(dt.utcoffset() == timedelta(0), f"Non-UTC time {stamp}")
    return dt


def surveys(registry, manifest):
    """Reconstruct the specified source hierarchy without using any model or release print."""
    events = unique(read(registry/"events.csv"), ("month", "target"))
    sources = unique(read(registry/"sources.csv"), ("file",))
    observations = read(registry/"observations.csv")
    require(len(observations) == manifest["quote_count"] and len(sources) == manifest["file_count"],
            "Unexpected source counts")
    grouped = defaultdict(list)
    for x in observations:
        key = (x["month"], x["target"])
        require(key in events, f"Unknown event {key}")
        source = sources[x["file"],]
        stamp = clock(x["snapshot_utc"])
        commit = clock(x["commit_utc"])
        release = clock(x["release_utc"])
        require(commit == clock(source["commit_utc"]) and release == clock(events[key]["release_utc"]),
                f"Wrong date metadata {key}")
        legal = (x["actual_field"] in ("blank", "absent") and x["source_event_utc"]
                 and clock(x["source_event_utc"]) == release and stamp >= clock(source["repo_created_utc"])
                 and stamp.replace(microsecond=0) <= commit
                 and release-timedelta(days=7) <= min(stamp, commit) and max(stamp, commit) < release)
        require(bool(legal) == (x["timing"] == "pre_release"), f"Pre-release eligibility differs {key}")
        grouped[key].append(dict(x, source_url=source["url"], sha256=source["sha256"]))
    registered = {}
    for key, event in events.items():
        month, target = key
        release = clock(event["release_utc"])
        lag = 2 if target in ("awe_whole_3m", "unemployment") else 1
        require(ordinal(month)+lag == ordinal(event["release_utc"][:7]), f"Incorrect month lag {key}")
        days = 2 if target.endswith("_yoy") else 1
        cutoff = (release - timedelta(days=days)).replace(hour=16, minute=6, second=0)
        require(cutoff == clock(event["cutoff_utc"]), f"Lead time {key}")
        candidates = grouped[key]
        ordered = sorted([x for x in candidates if x["timing"] == "pre_release"],
                         key=lambda x: (-clock(x["snapshot_utc"]).timestamp(), x["file"]))
        live = ordered[0] if ordered else None
        early = next((x for x in ordered if max(clock(x["snapshot_utc"]), clock(x["commit_utc"])) <= cutoff), None)
        priorities = {
            "awe_whole_3m": ("inv_history", "tradingview", "wire", "rellis"),
            "services_yoy": ("tradingview", "wire", "gelonghui", "ft")
        }.get(target, ("ff_history",))
        backfiles = [x for kind in priorities for x in candidates if x["kind"] == kind]
        archive = backfiles[0] if backfiles else None
        single = archive if archive and archive["kind"] == priorities[0] else None
        chosen = {"primary": live or archive, "same_lead": early, "archive": archive, "single": single}
        for flag, selection in chosen.items():
            marked = [x for x in candidates if x[flag] == "1"]
            require(marked == ([selection] if selection else []), f"Source selection {flag} differs {key}")
        registered[key] = dict(chosen, pre_only=live, archive_on_pre=archive if live else None)
        event["observations_n"] = len(candidates)
        event["distinct_quotes_n"] = len(set(F(x["consensus"]) for x in candidates))
        event["pre_snapshots_n"] = len(ordered)
    return events, registered


def expected(actual, wanted, error):
    if wanted is None:
        require(actual == "", f"{error} should be blank ({actual!r})")
        return
    if isinstance(wanted, str):
        require(actual == wanted, f"{error}: {actual!r} != {wanted!r}")
        return
    x = float(actual)
    require(isfinite(x) and abs(x-float(wanted)) <= 1e-8, f"{error}: {actual} != {float(wanted)}")


def check_months(rows, events, registered, manifest):
    by_key = unique(rows, ("month", "target"))
    require(len(by_key) == manifest["projection_n"] and by_key.keys() == events.keys(), "Calendar gap")
    panels = defaultdict(list)
    fields = {"primary": "consensus", "pre_only": "pre_consensus", "same_lead": "same_lead_consensus",
              "archive": "archive_consensus", "single": "single_consensus"}
    for key, r in by_key.items():
        month, target = key
        selected = registered[key]
        primary = selected["primary"]
        m, a = F(r["model"]), F(r["actual"])
        c = F(primary["consensus"]) if primary else None
        gap = m-c if primary else None
        hit = int((m-c)*(a-c) > 0) if primary and abs(gap) >= F(1, 20) else None
        values = {
            "gap": gap, "hit": hit, "surprise": a-c if primary else None, "model_rounded": F(tenth(m), 10),
            "consensus_rounded": F(tenth(c), 10) if primary else None,
            "model_correct": int(tenth(m) == tenth(a)), "consensus_correct": int(tenth(c) == tenth(a)) if primary else None,
            "split": "dev" if month < manifest["holdout_from"] else "holdout",
            "unit": "k" if target == "claimant_change" else "%",
            "model_id": manifest["model_id"][target]
        }
        values.update(model_error=m-a, consensus_error=c-a if primary else None,
                      coverage="covered" if primary else "missing")
        for name in ("observations_n", "distinct_quotes_n", "pre_snapshots_n", "release_utc", "cutoff_utc"):
            values[name] = events[key][name]
        for name in ("provider", "kind", "timing", "file", "snapshot_utc", "commit_utc", "clock_basis",
                     "published_utc", "source_event_utc", "actual_field", "locator", "source_url", "sha256"):
            values[name] = primary[name] if primary else ""
        for panel in ("same_lead", "archive", "single"):
            items = ("file", "snapshot_utc", "commit_utc") if panel == "same_lead" else ("file",)
            for field in items:
                values[f"{panel}_{field}"] = selected[panel][field] if selected[panel] else ""
        for selector, field in fields.items():
            record = selected[selector]
            values[field] = F(record["consensus"]) if record else None
        require(set(values) | {"month", "target", "actual", "model"} == set(r), "Unexpected monthly fields")
        for field, value in values.items():
            expected(r[field], value, f"{key} {field}")
        for selector, record in selected.items():
            panels[selector, target].append({"month": month, "split": r["split"], "model": r["model"],
                                            "actual": r["actual"], "pre": bool(record and record["timing"] == "pre_release"),
                                            "consensus": record["consensus"] if record else ""})
    require(sum(x["consensus"] != "" for x in rows) == manifest["matched_n"], "Matched total")
    return panels


SPLITS = ("dev", "holdout", "full")
WINDOWS = ("all", "ex_pandemic")
TIMING = ("pre_only", "same_lead", "archive", "archive_on_pre", "single")


def subset(panel, split, window):
    return [r for r in panel if (split == "full" or r["split"] == split)
            and (window == "all" or not "2020-05" <= r["month"] <= "2021-12")]


def adjusted(source):
    """BH from all larger order statistics, with absent tests kept in the denominator."""
    values = [p if p is not None else 1.0 for p in source]
    ordered = sorted(values)
    return [None if p is None else min(1.0, min(val*len(source)/j
                    for j, val in enumerate(ordered, 1) if val >= p)) for p in source]


def check_table(path, names, reference):
    exported = unique(read(path), names)
    missing, extra = reference.keys()-exported.keys(), exported.keys()-reference.keys()
    require(not (missing or extra), f"{path.name}: missing {list(missing)[:2]}, extra {list(extra)[:2]}")
    for key, cells in reference.items():
        require(set(exported[key]) == set(names) | set(cells), f"Unexpected fields in {path.name}")
        for field, value in cells.items():
            expected(exported[key][field], value, f"{path.name} {key} {field}")
    return len(exported)


def test_summary(folder, panels, models):
    primary, sensitivity = {}, {}
    for (panel, target), v in panels.items():
        for split, window in product(SPLITS, WINDOWS):
            sample = subset(v, split, window)
            stats = summarise(sample)
            stats.update(potential_n=len(sample), pre_release_n=sum(x["pre"] for x in sample),
                         unit="k" if target == "claimant_change" else "%",
                         dm_q=None, gap010_binom_q=None, gap020_binom_q=None)
            result = primary if panel == "primary" else sensitivity
            result[panel, target, split, window] = stats
    matched = [primary["primary", k, "holdout", "all"] for k in models]
    for tests in (("dm",), ("gap010_binom", "gap020_binom")):
        pairs = list(product(matched, tests))
        qs = adjusted([s[f"{name}_p"] for s, name in pairs])
        for (s, name), q in zip(pairs, qs):
            s[f"{name}_q"] = q
    fields = ("panel", "target", "split", "window")
    n = check_table(folder/"scores.csv", fields, primary)
    t = check_table(folder/"timing_sensitivity.csv", fields, sensitivity)
    print(f"Checked {n} primary and {t} sensitivity rows, including both BH families")


def test_claims(folder, panels):
    claims = {}
    for split, window in product(SPLITS, WINDOWS):
        key = ("primary", "claimant_change", split, window)
        v = subset(panels[key[:2]], split, window)
        thresholds = ("5", "10", "20")
        values = summarise(v, thresholds=thresholds)
        for cut in thresholds:
            prefix = f"gap{cut}_"
            claims[key+(cut,)] = {f[len(prefix):]: val for f, val in values.items() if f.startswith(prefix)}
    names = ("panel", "target", "split", "window", "threshold_k")
    n = check_table(folder/"claimant_thresholds.csv", names, claims)
    print(f"Checked {n} claimant threshold rows")


def test_band(folder, panels):
    bands = {}
    for key in product(("primary", "pre_only", "same_lead"), ("cpi_yoy", "core_yoy", "services_yoy"),
                       SPLITS, WINDOWS, ("up", "down")):
        panel, target, split, window, direction = key
        sgn = 1 if direction == "up" else -1
        data = subset(panels[panel, target], split, window)
        qualifying = [r for r in data if r["consensus"] != ""
                      and F(1,10) <= sgn*(F(r["model"])-F(r["consensus"])) < F(1,5)]
        values = summarise(qualifying, thresholds=("0.10",))
        bands[key] = {k: values[k] for k in ("n","model_mae","model_rmse","consensus_mae","consensus_rmse")}
        bands[key].update({k: values[f"gap010_{k}"] for k in ("hits","flats","rate","mean_surprise")})
    names = ("panel", "target", "split", "window", "direction")
    n = check_table(folder/"current_band.csv", names, bands)
    print(f"Checked {n} signed CPI current-band rows")


def check_backfiles(registry, rows, cache):
    """Check identifiers against an older calendar and available TradingView service prints."""
    x = read(registry/"observations.csv")
    def keyed(kind):
        return {(r["month"], r["target"]): F(r["consensus"]) for r in x if r["kind"] == kind}
    early, history = keyed("ff_early"), keyed("ff_history")
    require(len(early) == 571 and early.items() <= history.items(), "Earlier calendar conflict")
    print(f"Confirmed {len(early)} overlapping Forex Factory estimates in the earlier archive")
    if cache is None:
        return
    services = {r["month"]: F(r["actual"]) for r in rows if r["target"] == "services_yoy"}
    checked = set()
    raw = read(registry/"sources.csv")
    for src in raw:
        path = cache/src["file"]
        hashed(path, src["sha256"])
        if src["kind"] != "tradingview":
            continue
        for event in json.loads(path.read_bytes())["body"]["result"]:
            if (event["country"] != "GB" or event["currency"] != "GBP" or
                    event["title"].rstrip("* ") != "CPI Services YY" or event["actual"] is None):
                continue
            month = datetime.strptime(event["period"], "%b. %Y").strftime("%Y-%m")
            require(month not in checked and services[month] == F(str(event["actual"])),
                    f"Service print alignment {month}")
            checked.add(month)
    require(len(checked) == 24, "Incomplete service print check")
    print(f"Verified {len(raw)} raw files and matched all {len(checked)} available services prints")


def verify(folder, registry, ledgers, cache=None):
    manifest = json.loads((registry/"manifest.json").read_text())
    for file, digest in manifest["registered_files"].items():
        hashed(registry/file, digest)
    for filename in ("receipt.json", "candidates.csv", "nowcast.json"):
        hashed(registry.parent/filename, manifest[filename.split(".")[0]+"_sha256"])
    events, registered = surveys(registry, manifest)
    rows = read(folder/"monthly.csv")
    projection_check(rows, manifest, ledgers)
    check_backfiles(registry, rows, cache)
    panels = check_months(rows, events, registered, manifest)
    print(f"Checked all {len(rows)} monthly rows against {manifest['quote_count']} registered quotes")
    test_summary(folder, panels, manifest["model_id"])
    test_claims(folder, panels)
    test_band(folder, panels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing the exported tables")
    parser.add_argument("--registry", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--ledgers", type=Path, help="Directory with the original two C02 ledgers")
    parser.add_argument("--cache", type=Path, help="Also check raw files and service event identity")
    args = parser.parse_args()
    verify(args.folder, args.registry, args.ledgers, args.cache)
