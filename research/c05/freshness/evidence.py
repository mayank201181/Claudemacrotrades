"""Assemble date-only receipts and the incident audit from the pinned releases and diagnostic outputs.

Usage: python evidence.py <data branch checkout parent> <diagnostic output folder> <output>
The separate reconciliation directory supplies the instrument map and 60-session counts.
"""

from __future__ import annotations

import ast
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def items(file):
    with file.open() as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def by(rows, field="asset"):
    result = {r[field]: r for r in rows}
    assert len(result) == len(rows)
    return result


def read(path):
    return json.loads(path.read_bytes())


def commit(root):
    line = subprocess.check_output(["git", "-C", str(root), "show", "-s", "--format=%H %cI", "HEAD"], text=True)
    sha, stamp = line.split()
    raw = subprocess.check_output(["git", "-C", str(root), "cat-file", "commit", "HEAD"], text=True)
    return dict(sha=sha, publication=stamp, parents=sum(line.startswith("parent ") for line in raw.splitlines()))


def gather(data, logs, dest):
    dest.mkdir(exist_ok=True, parents=True)
    tech = data / "technicals-data"
    trend = data / "trend-data"
    a49 = read(tech / "index.json")
    a51 = read(tech / "indicators.json")
    tl1 = read(trend / "labels.json")
    ledger = read(tech / "freshness.json")
    cards = by(a51["assets"], "id")
    clock = by(ledger["series"], "id")
    labels = by(tl1["rows"])
    coverage = by(items(HERE.parent / "reconciliation" / "states.csv"))
    sessions = items(HERE.parent / "reconciliation" / "sessions.csv")
    fx = [r for r in sessions if r["no_final_hour"]]
    replay = read(logs / "refresh-v2.json")
    current = by(replay["rows"])
    new_tl = read(logs / "tl-final-v2.json")
    latest = by(new_tl["rows"])
    missing = items(logs / "fx-gaps.csv")
    alternatives = read(logs / "alternatives.json")
    official = read(logs / "official-clock.json")
    checks = {
        name: read(logs / (name + ".json"))
        for name in (
            "probe",
            "vendor",
            "clock_probe",
            "endpoints",
            "boe-check",
            "boe-shapes",
            "overlap",
            "regress-baseline",
            "regress-audit-fixes",
        )
    }
    checks["cash"] = [ast.literal_eval(line) for line in (logs / "cash.txt").read_text().splitlines() if line.strip()]
    checks["official"] = official
    checks["alternates"] = alternatives
    checks["replay"] = {k: v for k, v in replay.items() if k != "rows"}
    checks["tl1_replay"] = {k: v for k, v in new_tl.items() if k != "rows"}
    checks["release"] = {"technicals": commit(tech), "trend": commit(trend)}
    checks["release"]["technicals"]["snapshot"] = a49["snapshot_utc"]
    checks["release"]["trend"]["snapshot"] = tl1["generated_utc"]
    checks["release"]["sgt_day"] = ledger["as_of"]
    checks["release"]["de_fallback"] = {
        a["id"]: a["statusDetail"] for a in a49["assets"] if a["id"] in {"DE10Y", "DE2Y"}
    }
    assert tl1["generated_utc"] == coverage["EURUSD"]["TL1_as_of"]
    assert a49["snapshot_utc"] == a51["snapshot_utc"] == checks["probe"]["reference"]
    assert len(current) == replay["timings"]["audited"]
    assert set(coverage) == set(cards) == {r["id"] for r in a49["assets"]}
    assert set(labels) == set(latest) == {r["TL1_id"] for r in coverage.values() if r["TL1_id"]}
    assert all(r["yahoo_missing_ny"] == "Sun-17 Sun-18" for r in missing)
    assert all(r.get("hours", 0) < 24 for r in alternatives)
    assert all(not r["skipped_with_bar"] for r in checks["regress-audit-fixes"]["calendar"])
    rows = []
    for x in a49["assets"]:
        sym = x["id"]
        card = cards[sym]
        ledger_row = clock[sym]
        t = coverage[sym]["TL1_id"]
        baseline = labels.get(t, {})
        rec = current.get(sym, {})
        later = latest.get(t, {})
        rows.append(
            dict(
                asset=sym,
                group=x["group"],
                expected=x["expected"],
                A49=x["daily"],
                A49_status=x["status"],
                A51=card["daily"],
                A51_status=card["status"],
                retained=card.get("retained", False),
                SGT_expected=ledger_row["expected"],
                SGT_lag=ledger_row["lag_sessions"],
                reason=ledger_row["reason"],
                replay_technical=rec.get("current"),
                replay_status=rec.get("status"),
                TL1=t,
                TL1_before=baseline.get("last_date"),
                TL1_after=later.get("last_bar_date"),
                TL1_note=later.get("note"),
            )
        )
    write(dest / "sessions.csv", rows)
    write(dest / "fx_gaps.csv", missing)
    # Compact but diffable by source. These input files contain counts and
    # dates only. Source bodies and real bars are never included.
    for group in ("probe", "vendor", "clock_probe", "overlap", "endpoints"):
        assert "error" not in json.dumps(checks[group])
    with (dest / "receipts.json").open("w") as f:
        f.write(
            "{\n"
            + ",\n".join(json.dumps(k) + ":" + json.dumps(v, separators=(",", ":")) for k, v in checks.items())
            + "\n}\n"
        )
    duka = checks["probe"]["events"][0]
    old = checks["regress-baseline"]
    new = checks["regress-audit-fixes"]
    series = [r["bounded"] for r in checks["clock_probe"] if "bounded" in r]
    match = sum(r["close_matches_live"] for r in series)
    end_match = sum(r["close_matches_completed"] for r in series)
    no_final = {r["asset"]: int(r["no_final_hour"]) for r in fx if int(r["no_final_hour"])}
    session_count = sum(int(r["n"]) for r in fx)
    weekend_delta = sum(int(r["weekend_hlc_changes"]) for r in fx)
    skipped = sum(r["opens_skipped"] for r in old["calendar"])
    incorrectly_due = sum(r["closures_expected"] for r in old["calendar"])
    remaining = sum(r["opens_skipped"] for r in new["calendar"])
    tl = "scripts/trendlabels/trendlabels.py"
    findings = []

    def issue(severity, location, description, evidence, pr="astra/c05-audit-fixes"):
        findings.append(
            dict(
                zip(
                    ["id", "severity", "file:line", "what is wrong", "evidence", "fix PR"],
                    [f"F{len(findings) + 1:02}", severity, location, description, evidence, pr],
                    strict=True,
                )
            )
        )

    states = Counter(r["A49_status"] for r in rows)
    spot = [r for r in rows if r["group"].startswith("FX")]
    assert all(r["A49_status"] == "stale" for r in spot)
    issue(
        "high",
        "technicals/feeds.py:211",
        "Exclusive backward cursor excluded the last required NY hour. A second same-hour refresh could reuse the old head at line 181.",
        f"receipts.json probe, EURUSD. Cursor {duka['desk_cut']['request']} returned through {duka['desk_cut']['end']}. "
        f"Cursor {duka['last_complete']['request']} returned through {duka['last_complete']['end']}.",
    )
    issue(
        "high",
        "technicals/daily.py:35",
        "One fresh asset could clear the whole release. No class-level retry. TL1 used a total row-count test.",
        f"sessions.csv. All {len(spot)} FX group rows and all six front futures were stale. "
        f"{states['fresh']} other rows passed. test_post_cut_refresh.py and test_publication_clock.py exercise retries and holdback.",
    )
    issue(
        "high",
        tl + ":194",
        "A date-matched futures or DXY daily close can contain the next session after reopening.",
        f"receipts.json clock_probe. Of {len(series)} bounded D1 responses, {match} matched the live H1 close "
        f"and {end_match} matched the last completed NY hour. See separately TA03 for delivery identity.",
    )
    issue(
        "high",
        tl + ":222",
        "Friday after 17:00 NY through Sunday before 17:00 could enter Monday H/L.",
        f"reconciliation/sessions.csv. Excluding closed hours changed {weekend_delta}/{session_count} FX candles.",
    )
    issue(
        "medium",
        tl + ":234",
        "Any post-noon tick could qualify as the closing hour with no disclosure.",
        f"reconciliation/sessions.csv. Counts missing 16:00 NY in the sampled histories {json.dumps(no_final, sort_keys=True)}. "
        "Thin pairs keep the approved exception with the actual last-hour note.",
    )
    issue(
        "medium",
        tl + ":128",
        "US federal holidays were used for New York equities and futures. Most foreign venues used weekdays.",
        f"receipts.json regress-baseline. {skipped} open sessions skipped and {incorrectly_due} closures due. "
        f"Package calendars retain {remaining} CME shortened-session differences with no observed Yahoo D1 bar.",
    )
    issue(
        "high",
        tl + ":449",
        "Rates could advance beyond the chosen cutoff before labels were computed. MOF also used the host date.",
        f"receipts.json regress-baseline. A synthetic future row was current at {old['rates']['last']} vs due "
        f"{old['rates']['expected']}. Fixed replay ends on {new['rates']['last']}.",
    )
    issue(
        "medium",
        tl + ":142",
        "The expected session changed 15 minutes after the bell while the FX collector accepted bars after five minutes.",
        f"receipts.json regress-baseline, as of {old['as_of']}, accepted {old['fx']['accepted']} vs expected {old['fx']['expected']}.",
    )
    issue(
        "medium",
        "technicals/feeds.py:317",
        "The retrieval timestamp protected D1 only. Cached partial Yahoo hourly rows could mature in a later replay.",
        f"receipts.json cache fixture. Baseline kept {old['cache']['validated']} rows including a forming hour. "
        f"Fixed reader kept {new['cache']['validated']}.",
    )
    issue(
        "medium",
        tl + ":472",
        "Unsanitized exception strings reached public labels, report and Actions output.",
        "receipts.json regress-baseline exception_detail_leaked is true on a synthetic marker, false after the fix.",
    )
    issue(
        "medium",
        "technicals/indicator_publish.py:149",
        "No per-row as_of and lag for published indicator cards, including retained sovereign histories.",
        f"sessions.csv. {sum(r['retained'] for r in rows)} confirmed retained cards have a different last date to the native row. "
        "test_release_clock.py checks the new metadata and rejects inconsistent shards.",
    )
    issue(
        "low",
        "technicals/data.py:368",
        "Daily and hourly source reader exceptions were replaced by empty frames without a diagnostic.",
        "Baseline lines 368, 415 and 419. Fixed acquisition records exception types in private coverage.",
    )
    issue(
        "medium",
        "technicals/data.py:303",
        "Even after the cursor fix, genuinely incomplete Sunday openings prevent a strict 24-hour Technicals roll.",
        f"freshness/fx_gaps.csv. Yahoo has no Sunday 17:00 or 18:00 NY slot on all {len(missing)} residual pairs. "
        "No complete same-instrument path in the public intraday alternatives tested.",
        "astra/c05-research (source_blocked)",
    )
    write(dest / "findings.csv", findings)
    print(
        dict(
            findings=Counter(r["severity"] for r in findings),
            assets=len(rows),
            fresh=states["fresh"],
            stale=states["stale"],
            unavailable=states["unavailable"],
            fx=len(spot),
            partial=len(missing),
        )
    )


if __name__ == "__main__":
    gather(*(Path(x) for x in sys.argv[1:]))
