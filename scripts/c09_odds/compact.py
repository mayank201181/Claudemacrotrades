"""Compact the Codex C09 odds map + odds_now snapshot into one short text block for the Takeaways bundle.

Owner's card 17 Dec 2026: "Seen, feed odds_now to both books". Inputs are the C09 research files
(research/c09/odds_map.csv and odds_now.csv on branch astra/c09-confirm-leads); output is plain text
for project files codex/c09/odds_now.md, read by scripts/bundle/bundle.py section 3m. Stdlib only.

Lift shown first is the SEALED holdout lift (odd economies), not the in-sample US lift: the US discovery
lifts are selection-inflated (C09 study.md), so the holdout figure is the honest size of the tilt.
"""
from __future__ import annotations

import argparse
import csv
import sys


def f(x, scale=1.0, nd=0):
    try:
        return f"{float(x) * scale:.{nd}f}"
    except (TypeError, ValueError):
        return "n/a"


def pp(x):
    try:
        return f"{float(x):+.0f}pp"
    except (TypeError, ValueError):
        return "n/a"


def build(map_rows, now_rows):
    by_id = {r["id"]: r for r in map_rows}
    as_of = sorted({r.get("as_of", "") for r in now_rows} - {""})
    as_of = as_of[-1] if as_of else "unknown"
    out = [f"C09 ODDS NOW (Codex C09, snapshot as of {as_of} close; grades A-D, no A exists)",
           "Use: context for judgment p (R85), never a card on its own. FRESH = just switched on: cite grade and the HOLDOUT",
           "lift (first lift shown), not the US in-sample lift. CONTINUING/COOLDOWN = already priced in history (lift ~0): context",
           "only. If the snapshot predates today, recheck the market-state part (e.g. SPX vs its running high) on today's closes.",
           ""]
    order = {"fresh": 0, "continuing": 1, "cooldown": 2, "unknown": 3, "inactive": 4}
    for n in sorted(now_rows, key=lambda r: (order.get(r.get("status", ""), 9), int(by_id.get(r["id"], {}).get("rank", 99) or 99))):
        m = by_id.get(n["id"], {})
        st = (n.get("status") or "unknown").upper()
        head = (f"{n['id']} [{m.get('grade', '?')}] {st}: {m.get('market', '?')} {m.get('direction', '?')} over "
                f"{m.get('horizon_sessions', '?')} sessions | {m.get('condition', '')}")
        if st == "INACTIVE":
            out.append(f"- {n['id']} [{m.get('grade', '?')}] inactive: {m.get('market', '?')} {m.get('direction', '?')} "
                       f"{m.get('horizon_sessions', '?')}s")
            continue
        out.append("- " + head)
        if st == "FRESH":
            out.append(f"    holdout lift {pp(m.get('odd_lift_pp'))} (n {m.get('odd_n_episodes', '?')} country episodes); "
                       f"US fresh {m.get('hits', '?')}/{m.get('n_episodes', '?')} = {f(m.get('hit_rate'), 100)}% vs matched "
                       f"{f(m.get('matched'), 100)}% ({pp(m.get('lift_pp'))}, in-sample, inflated); since 2018 "
                       f"{m.get('2018plus_hits', '?')}/{m.get('2018plus_n_episodes', '?')}; median move {f(m.get('move_median'), 1, 2)}"
                       f"{'%' if m.get('move_unit') == 'pct' else ''}; false-alarm share {f(m.get('false_share'), 100)}%")
        elif st in ("CONTINUING", "COOLDOWN"):
            out.append(f"    {n.get('analogue', '')}: {f(n.get('analogue_share'), 100)}% vs matched "
                       f"{f(n.get('analogue_matched'), 100)}% (n {n.get('analogue_n', '?')}, {pp(n.get('analogue_lift_pp'))}; ungraded, not the fresh edge)")
        elif st == "UNKNOWN" and n.get("reason"):
            out.append(f"    unknown because: {n['reason']}")
        if str(n.get("latest_turn_still_opposite", "")).lower() == "true":
            out.append("    caution: the signal's latest turn already points the other way")
    out.append("")
    out.append("Source: research/c09 (draft PR #660). Full map: odds_map.md there. Refresh: see STATUS Open items 97.")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    ap.add_argument("--now", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.map, newline="", encoding="utf-8") as fh:
        m = list(csv.DictReader(fh))
    with open(a.now, newline="", encoding="utf-8") as fh:
        n = list(csv.DictReader(fh))
    text = build(m, n)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"ok: {a.out} {len(text.encode())} bytes, {len(n)} conditions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
