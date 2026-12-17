"""Look up the signed 16 December 2026 C09 map and snapshot. Python standard library only."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = {
    "odds_map.csv": "6f5925b66096deeba99036068f872f2cb70c5c724055f85a98ea04df3e0f6e04",
    "odds_now.csv": "89bd571e6d70ee32ec1eb27425c21462b962693c6c73228c4c2e48f9c3c317e7",
}
CUT = "2026-12-16"
ON = ("fresh", "continuing", "cooldown")
SPLITS = (
    "pre2000",
    "2000_17",
    "2018plus",
    "bull",
    "bear",
    "hiking",
    "cutting",
    "pause",
    "high_vix",
    "low_vix",
)
NOTE = "Grades apply to fresh episodes. Continuing and cooldown months can overlap. Unknown means insufficient data."


def scalar(value):
    """Keep dates, IDs and prose intact. A missing flag is distinct from false."""
    if value in ("", "True", "False"):
        return {"": None, "True": True, "False": False}[value]
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    try:
        number = float(value)
    except ValueError:
        return value
    if not math.isfinite(number):
        raise ValueError("Expected a finite observation or an empty field")
    return number


def table(folder, name):
    raw = (folder / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[name]:
        raise ValueError(
            f"{name} differs from the pinned C09 release. Use both original CSVs from this draft."
        )
    out = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")):
        if row["id"] in out:
            raise ValueError("Repeated question")
        out[row["id"]] = {k: scalar(v) for k, v in row.items()}
    return out


def questions(folder=HERE):
    """Join by ID, retaining snapshot order. A shared row number is not an ID."""
    roster = table(folder, "odds_map.csv")
    now = table(folder, "odds_now.csv")
    if len(roster) != 20 or roster.keys() != now.keys():
        raise ValueError("Incomplete C09 map")
    for key, snapshot in now.items():
        record = roster[key]
        if any(record[k] != snapshot[k] for k in record.keys() & snapshot.keys()):
            raise ValueError(f"{key} differs between files")
        status = snapshot["status"]
        active = None if status == "unknown" else status in ON
        if snapshot["as_of"] != CUT or snapshot["switched_on"] is not active:
            raise ValueError(f"Inconsistent snapshot for {key}")
        yield {"id": key, "snapshot": snapshot, "map": record}


def pct(prob):
    return "—" if prob is None else f"{100 * prob:.1f}%"


def move(value):
    return "—" if value is None else f"{value:+.2f}%"


def rate(hits, n, share, base, lift):
    if not n:
        return "—"
    return f"{hits}/{n}  {pct(share)} vs {pct(base)}  ({lift:+.1f} pp)"


def history(r, prefix=""):
    return rate(*(r[prefix + k] for k in ("hits", "n_episodes", "hit_rate", "matched", "lift_pp")))


def analogue(s):
    return rate(*(s["analogue_" + k] for k in ("hits", "n", "share", "matched", "lift_pp")))


def compact(selected):
    lines = ["ID   Rank Grade Market  Side   Term*  Status       Same-status history vs matched"]
    for item in selected:
        s = item["snapshot"]
        lines.append(
            f"{s['id']}  {s['rank']:>3}    {s['grade']}   {s['market']:<6}  {s['direction']:<4}   "
            f"{s['horizon_sessions']:>3}    {s['status']:<11}  {analogue(s)}"
        )
    lines.append("* Target sessions. History is shown only for active readings.")
    return lines


def detail(item, misses=False):
    s = item["snapshot"]
    r = item["map"]
    lines = [
        f"{r['id']}   Rank {r['rank']}   Grade {r['grade']}   {r['market']} {r['direction']} over {r['horizon_sessions']} sessions",
        r["condition"],
        "",
        f"At the cut   {s['status']}  |  {s['reason']}",
        f"Market through {s['target_date']}  |  SPX {s['spx_trend']}  |  Fed {s['fed_phase']}  |  {s['vix_regime'].split('_')[0].title()} VIX",
    ]
    if s["coverage_detail"]:
        lines.append(s["coverage_detail"])
    if s["status"] in ("continuing", "cooldown"):
        lines.append(f"Like for like ({s['analogue']})   {analogue(s)}")
        lines.append(
            f"Run month {s['run_month_number']}  |  {s['analogue_runs']} historical runs  |  "
            f"{s['analogue_prior_open']} readings with earlier outcomes pending"
        )
    for leg in ("leg1_", "leg2_"):
        if s[leg + "series"]:
            direction = {1: "up", -1: "down", None: "—"}[s[leg + "latest_side"]]
            lines.append(
                f"{s[leg + 'series']}   Last assessment {s[leg + 'latest_assessment'] or '—'}  |  "
                f"Latest turn {s[leg + 'latest_turn'] or '—'} {direction}"
            )
            lines.append(
                f"   In window {s[leg + 'qualifying_turn'] or '—'}  |  Later opposite {s[leg + 'opposite_since'] or '—'}"
            )
    lines.extend(["", "Fresh US onsets", history(r) + f"  |  Unconditional {pct(r['base'])}"])
    if r["state_matched"] is not None:
        lines.append(
            f"Also matching state   {pct(r['state_matched'])} base  |  "
            f"Matching state and transition   {r['same_transition_lift_pp']:+.1f} pp lift"
        )
    lines.extend(
        [
            f"Raw move   Median {move(r['move_median'])}  |  Middle half {move(r['move_p25'])} to {move(r['move_p75'])}",
            f"Medians   Hit {move(r['hit_move_median'])}  |  Miss {move(r['false_move_median'])} ({r['n_false']} misses)  |  Matched {move(r['matched_move_median'])}",
            f"Selection p {r['selection_p']:.4g}  |  RW p {r['rw_p']:.4g}  |  BH q {r['bh_q']:.4g}  |  Placebo p {r['placebo_p']:.4g}",
            f"Holdout markets   {history(r, 'odd_')}  |  {r['odd_shared_us_dates']}/{r['odd_n_dates']} dates shared with the US",
            f"Equal time weights   {r['odd_equal_time_lift_pp']:+.1f} pp  |  Neighbours with positive lift   {r['agree']}/{r['neighbours']}",
            "",
            "Separate US comparisons by era, trend, Fed policy and VIX",
        ]
    )
    for part in SPLITS:
        title = {
            "pre2000": "Pre-2000",
            "2000_17": "2000–17",
            "2018plus": "2018+",
            "high_vix": "High VIX",
            "low_vix": "Low VIX",
        }.get(part, part.title())
        lines.append(f"{title:<12} {history(r, part + '_')}")
    if misses:
        text = r["failed_episodes"]
        lines.extend(["", "US misses", *(text.split(" | ") if text else ["None observed"])])
    return lines


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "id", nargs="?", type=str.upper, help="Question ID, e.g. Q09. Omit for a table in snapshot order."
    )
    p.add_argument("--market", type=str.upper, choices=["SPX", "DXY", "NDX", "RUT"])
    p.add_argument("--status", type=str.lower, choices=["active", *ON, "inactive", "unknown"])
    p.add_argument(
        "--json", action="store_true", help="Return all fields in the two original rows per question."
    )
    p.add_argument("--misses", action="store_true", help="Include the published US miss accounts for one ID.")
    args = p.parse_args()
    if args.misses and (not args.id or args.json):
        p.error("--misses requires a single text lookup. JSON already contains the accounts.")
    try:
        data = list(questions())
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    if args.id and args.id not in {q["id"] for q in data}:
        p.error("Expected a question ID from Q01 through Q20")
    statuses = ON if args.status == "active" else (args.status,)
    chosen = [
        q
        for q in data
        if (not args.id or q["id"] == args.id)
        and (not args.market or q["snapshot"]["market"] == args.market)
        and (not args.status or q["snapshot"]["status"] in statuses)
    ]
    if args.json:
        output = dict(
            as_of=CUT,
            partial_month=True,
            interpretation=NOTE,
            units="Rates and probabilities are fractions. Lifts are percentage points. Price changes are percentages.",
            sha256=PINS,
            questions=chosen,
        )
        print(json.dumps(output, ensure_ascii=False, allow_nan=False))
        return
    if not chosen:
        lines = ["No matching questions."]
    elif args.id:
        lines = detail(chosen[0], args.misses)
    else:
        lines = compact(chosen)
    print(f"C09   {CUT}   Provisional month  |  DXY through 2026-12-15")
    print(*lines, sep="\n")
    print("\n" + NOTE)


if __name__ == "__main__":
    main()
