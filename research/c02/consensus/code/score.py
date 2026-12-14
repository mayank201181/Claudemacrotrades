"""Evaluate the locked C02 calls against the frozen consensus panel. No model imports."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from functools import lru_cache
import json
from pathlib import Path

from scipy.stats import binomtest, t

from common import (MODEL, PROJECTION, ROOT, csv_data, expect, iso, month_index, periods,
                    read_csv, read_projection, registry, sha, unit, utc)

FREEZE = "871fd20d0094efa72b859435e4d8b687b2f6a0e5"
MANIFEST = "942481d2349f0272ef051decd038d5dd0e5d418782a284eca5b608d2983851d9"
PANELS = ("primary", "pre_only", "same_lead", "archive", "archive_on_pre", "single")
SPLITS = ("dev", "holdout", "full")
WINDOWS = ("all", "ex_pandemic")
CPI = ("cpi_yoy", "core_yoy", "services_yoy")
THRESHOLDS = ("0.05", "0.10", "0.20")
TENTH = D("0.1")


def decimal_text(x):
    return format(x, "f") if x else "0"


def rounded(x):
    v = x.quantize(TENTH, rounding=ROUND_HALF_UP)
    return format(v.copy_abs() if not v else v, ".1f")


def derive(a, m, c):
    """Point-level diagnostics. No direction is issued inside the 0.05 band."""
    mr = rounded(m)
    mc = int(mr == rounded(a))
    if c is None:
        return dict(gap="", hit="", surprise="", model_rounded=mr, consensus_rounded="",
                    model_correct=mc, consensus_correct="", model_error=decimal_text(m-a),
                    consensus_error="")
    gap, surprise = m-c, a-c
    return dict(gap=decimal_text(gap), hit=int(gap*surprise > 0) if abs(gap) >= D("0.05") else "",
                surprise=decimal_text(surprise), model_rounded=mr, consensus_rounded=rounded(c),
                model_correct=mc, consensus_correct=int(rounded(c) == rounded(a)),
                model_error=decimal_text(m-a), consensus_error=decimal_text(c-a))


def one(group, flag):
    rows = [x for x in group if x[flag] == "1"]
    expect(len(rows) <= 1, "Multiple "+flag+" quotes")
    return rows[0] if rows else {}


def monthly_table(predictions, manifest):
    quotes = read_csv(ROOT/"observations.csv")
    sources = {x["file"]: x for x in read_csv(ROOT/"sources.csv")}
    events = {(r["month"], r["target"]): r for r in read_csv(ROOT/"events.csv")}
    by_key = defaultdict(list)
    for x in quotes:
        key = (x["month"], x["target"])
        expect(x["release_utc"] == events[key]["release_utc"] and x["unit"] == unit(key[1]),
               "Clock / unit mismatch")
        expect(x["file"] in sources and x["kind"] == sources[x["file"]]["kind"], "Unpinned file")
        by_key[key].append(x)
    expect(len(quotes) == manifest["quote_count"] and len(sources) == manifest["file_count"],
           "Snapshot count mismatch")
    expect(len(by_key) == manifest["matched_n"] and set(events) == set(periods()), "Calendar coverage")
    rows = []
    for pred in predictions:
        k, m = pred["target"], pred["month"]
        event, group = events[m, k], by_key[m, k]
        main, back, single, lead = (one(group, flag) for flag in ("primary", "archive", "single", "same_lead"))
        pre = main if main.get("timing") == "pre_release" else {}
        matches = [x for x in group if x["timing"] == "pre_release"]
        expect(bool(matches) == bool(pre) and bool(main) == bool(group), f"Selection {k} {m}")
        for x in matches:
            expect(x["actual_field"] in ("blank", "absent") and x["offset_minutes"] == "0"
                   and max(utc(x["commit_utc"]), utc(x["snapshot_utc"])) < utc(event["release_utc"]),
                   f"Unexpected pre-release quote {k} {m}")
        if lead:
            expect(lead in matches and max(utc(lead["snapshot_utc"]), utc(lead["commit_utc"]))
                   <= utc(event["cutoff_utc"]), f"Late quote {k} {m}")
        c = main.get("consensus", "")
        diag = derive(D(pred["actual"]), D(pred["model"]), D(c) if c else None)
        row = dict(month=m, target=k, actual=pred["actual"], consensus=c, model=pred["model"],
                   gap=diag.pop("gap"), hit=diag.pop("hit"), split=pred["split"],
                   model_id=pred["model_id"], unit=unit(k), **diag)
        row.update(coverage="covered" if c else "missing", release_utc=event["release_utc"])
        for col in ("provider", "kind", "timing", "snapshot_utc", "clock_basis", "commit_utc",
                    "published_utc", "source_event_utc", "actual_field", "file", "locator"):
            row[col] = main.get(col, "")
        source = sources.get(row["file"], {})
        row.update(source_url=source.get("url", ""), sha256=source.get("sha256", ""),
                   observations_n=len(group), distinct_quotes_n=len({D(x["consensus"]) for x in group}),
                   pre_snapshots_n=len(matches), pre_consensus=pre.get("consensus", ""),
                   cutoff_utc=event["cutoff_utc"], same_lead_consensus=lead.get("consensus", ""),
                   same_lead_file=lead.get("file", ""), same_lead_snapshot_utc=lead.get("snapshot_utc", ""),
                   same_lead_commit_utc=lead.get("commit_utc", ""), archive_consensus=back.get("consensus", ""),
                   archive_file=back.get("file", ""), single_consensus=single.get("consensus", ""),
                   single_file=single.get("file", ""))
        rows.append(row)
    projected = [{k: r[k] for k in PROJECTION} for r in rows]
    expect(sha(csv_data(projected, PROJECTION)) == manifest["projection_sha256"], "Ledger round-trip")
    return rows


def consensus(row, panel):
    if panel == "archive_on_pre":
        return row["archive_consensus"] if row["pre_consensus"] else ""
    field = {"primary": "consensus", "pre_only": "pre_consensus"}.get(panel, panel+"_consensus")
    return row[field]


def dm(dated_losses):
    """Paired squared losses, calendar lags, Bartlett(3) and one-step HLN."""
    n = len(dated_losses)
    if n < 5 or len(set(dated_losses.values())) == 1:
        return None, None
    mean = sum(dated_losses.values()) / D(n)
    eps = {j: v-mean for j, v in dated_losses.items()}
    variance = sum(v*v for v in eps.values())
    for lag in range(1, 4):
        cross = sum(v*eps[j-lag] for j, v in eps.items() if j-lag in eps)
        variance += 2*(1-D(lag)/4)*cross
    variance /= n
    if variance <= 0:
        return None, None
    stat = float(mean*(D(n-1)/variance).sqrt())
    return stat, float(2*t.sf(abs(stat), df=n-1))


@lru_cache(maxsize=None)
def binomial(hits, n):
    return float(binomtest(hits, n, 0.5, alternative="two-sided").pvalue) if n else None


def directions(pairs):
    n = len(pairs)
    hits = sum(g*s > 0 for g, s in pairs)
    flats = sum(s == 0 for _, s in pairs)
    nonflat = n-flats
    return dict(n=n, hits=hits, rate=hits/n if n else None,
                mean_surprise=float(sum(s for _, s in pairs)/n) if n else None,
                binom_p=binomial(hits, n), flats=flats, nonflat_n=nonflat,
                nonflat_rate=hits/nonflat if nonflat else None, nonflat_p=binomial(hits, nonflat))


def errors(data):
    stats = {}
    n = len(data)
    for name, i in (("model", 0), ("consensus", 1)):
        residuals = [row[i]-row[2] for row in data.values()]
        correct = sum(rounded(row[i]) == rounded(row[2]) for row in data.values())
        stats[name+"_mae"] = float(sum(map(abs, residuals))/n) if n else None
        stats[name+"_rmse"] = float((sum(x*x for x in residuals)/n).sqrt()) if n else None
        stats[name+"_correct"] = correct
        stats[name+"_accuracy"] = correct/n if n else None
    return stats


def paired(rows, panel):
    data = {}
    for row in rows:
        c = consensus(row, panel)
        if c:
            date = month_index(row["month"])
            expect(date not in data, "Duplicate paired month")
            data[date] = (D(row["model"]), D(c), D(row["actual"]))
    return data


def metrics(rows, panel, data):
    n = len(data)
    if panel == "primary":
        early = sum(bool(r["pre_consensus"]) for r in rows)
    else:
        early = n if panel in ("pre_only", "same_lead") else 0
    result = dict(n=n, potential_n=len(rows), pre_release_n=early, **errors(data))
    losses = {j: (c-a)**2 - (m-a)**2 for j, (m, c, a) in data.items()}
    result["dm"], result["dm_p"] = dm(losses)
    for limit in THRESHOLDS:
        x = [(m-c, a-c) for m, c, a in data.values() if abs(m-c) >= D(limit)]
        for key, value in directions(x).items():
            result["gap"+limit.replace(".", "")+"_"+key] = value
    result.update(dm_q=None, gap010_binom_q=None, gap020_binom_q=None)
    return result


def bh(tests):
    """Step-up FDR adjustment over a fixed family. Missing tests consume a rank."""
    indexed = sorted(tests, key=lambda pair: pair[0][pair[1]] if pair[0][pair[1]] is not None else 1.0)
    next_q = 1.0
    for i in reversed(range(len(indexed))):
        row, key = indexed[i]
        p = row[key]
        if p is not None:
            next_q = min(next_q, p*len(indexed)/(i+1))
            row[key[:-1]+"q"] = next_q


def tables(monthly):
    primary, timing, band, claimant = [], [], [], []
    for panel in PANELS:
        for target in MODEL:
            for split in SPLITS:
                sample = [r for r in monthly if r["target"] == target
                          and (split == "full" or r["split"] == split)]
                for window in WINDOWS:
                    rows = [r for r in sample if window == "all" or not "2020-05" <= r["month"] <= "2021-12"]
                    key = dict(panel=panel, target=target, split=split, window=window)
                    data = paired(rows, panel)
                    summary = dict(**key, unit=unit(target), **metrics(rows, panel, data))
                    (primary if panel == "primary" else timing).append(summary)
                    if panel == "primary" and target == "claimant_change":
                        for k in (5, 10, 20):
                            eligible = [(m-c, a-c) for m, c, a in data.values() if abs(m-c) >= k]
                            claimant.append(dict(**key, threshold_k=k, **directions(eligible)))
                    if panel not in ("primary", "pre_only", "same_lead") or target not in CPI:
                        continue
                    for direction, sign in (("up", 1), ("down", -1)):
                        group = {j: v for j, v in data.items() if TENTH <= sign*(v[0]-v[1]) < 2*TENTH}
                        hit = directions([(m-c, a-c) for m, c, a in group.values()])
                        loss = errors(group)
                        band.append(dict(**key, direction=direction, n=hit["n"], hits=hit["hits"],
                                         flats=hit["flats"], rate=hit["rate"], mean_surprise=hit["mean_surprise"],
                                         model_mae=loss["model_mae"], model_rmse=loss["model_rmse"],
                                         consensus_mae=loss["consensus_mae"], consensus_rmse=loss["consensus_rmse"]))
    holdout = [r for r in primary if r["split"] == "holdout" and r["window"] == "all"]
    bh([(row, "dm_p") for row in holdout])
    bh([(row, k) for row in holdout for k in ("gap010_binom_p", "gap020_binom_p")])
    return {"monthly.csv": monthly, "scores.csv": primary, "timing_sensitivity.csv": timing,
            "current_band.csv": band, "claimant_thresholds.csv": claimant}


def run(ledger_dir=None, cache=None, offline=False):
    expect(sha((ROOT/"manifest.json").read_bytes()) == MANIFEST, "Study registry changed")
    setup = registry()
    if cache:
        from extract import calendar_table, panel
        _, times, quotes = panel(cache, offline)
        expect(csv_data(quotes) == (ROOT/"observations.csv").read_bytes(), "Changed quotes")
        expect(csv_data(calendar_table(times)) == (ROOT/"events.csv").read_bytes(), "Changed event clocks")
    with localcontext() as ctx:
        ctx.prec = 60
        projections = read_projection(ledger_dir, setup)
        monthly = monthly_table(projections, setup)
        return tables(monthly)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--ledgers", type=Path, help="Directory with the two original C02 ledgers")
    args.add_argument("--cache", type=Path, help="Also rebuild quotes from the pinned raw files")
    args.add_argument("--offline", action="store_true", help="Fail if any raw file is missing from --cache")
    dest = args.add_mutually_exclusive_group(required=True)
    dest.add_argument("--out", type=Path, help="Write comparison CSVs to a new directory")
    dest.add_argument("--check", action="store_true", help="Compare in memory to the committed tables")
    a = args.parse_args()
    expect(not a.offline or a.cache, "--offline requires --cache")
    if a.out:
        expect(not a.out.exists(), "Use a new output directory")
        expect(ROOT not in a.out.resolve().parents, "Keep scratch files outside consensus/")
    started = iso(datetime.now(timezone.utc))
    outputs = run(a.ledgers, a.cache, a.offline)
    receipt = dict(freeze=FREEZE, registry_sha256=MANIFEST, started_utc=started,
                   finished_utc=iso(datetime.now(timezone.utc)), program_sha256=sha(Path(__file__).read_bytes()),
                   original_ledgers=bool(a.ledgers), raw_files_checked=bool(a.cache), outputs={})
    if a.out:
        a.out.mkdir(parents=True)
    for name, rows in outputs.items():
        body = csv_data(rows)
        if a.check:
            expect(body == (ROOT/name).read_bytes(), f"Changed output {name}")
        else:
            (a.out/name).write_bytes(body)
        print(name, len(rows), sha(body))
        receipt["outputs"][name] = {"rows": len(rows), "sha256": sha(body)}
    if a.out:
        (a.out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
    else:
        recorded = json.loads((ROOT/"receipt.json").read_bytes())
        for k in ("freeze", "registry_sha256", "program_sha256", "outputs"):
            expect(recorded[k] == receipt[k], "Receipt mismatch "+k)


if __name__ == "__main__":
    main()
