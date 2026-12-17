"""Text digest of the 4-hour frame and the Trend statistics for the Takeaways inputs (15 Dec 2026, same-facts rule).

One writer: the hourly Technicals 4H job writes h4_digest.txt next to h4.json on technicals-h4-data. The desk pack
(Fable, Opus) and the input bundle (Gemini Carbon, Neon, Pipeline Neon) print it as it is and judge its age from the
"built" stamp at read time. Price free: strengths, counts, states, percentiles and % distances only.

Run: python -m technicals.h4_digest --h4 out/h4.json --out out   (fetches trend-data/labels.json)
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

LABELS = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/trend-data/labels.json"
LIMIT = 14_000
SIGN = {1: "+", -1: "-", 0: "0", None: "."}


def _n(v, fmt="+.0f"):
    return "." if v is None else format(v, fmt)


def h4_line(aid, r):
    c, t = r.get("confluence") or {}, r.get("trend") or {}
    trend = (f"{SIGN.get(t.get('p'))}/{SIGN.get(t.get('s'))}{t.get('s_bars', '.')}"
             f"{'!' if t.get('flipped') else ''}{'^' if t.get('turned') else ''}") if t else "."
    end = str(r.get("last_bar_end_utc") or "")[:16].replace("T", " ")
    score = None if c.get("bull_raw") == c.get("bear_raw") == 0 else c.get("strength")
    return (f"{aid} {_n(score)} {c.get('bull_raw', '.')}/{c.get('bear_raw', '.')} "
            f"{c.get('fresh_s1', '.')}/{c.get('fresh_s5', '.')} {trend}" + (f" {end}" if end else ""))


def stats_line(r):
    s = r.get("stats")
    if not s:
        return None
    u = s["unit"]
    lag = r.get("sessions_behind") or 0
    late = f" STALE {lag} session{'s' if lag != 1 else ''} behind (expected {r.get('expected', '.')})" if r.get("stale") else ""
    head = f"{r['asset']} {r.get('last_date', '.')}{late} att {s.get('attention', '.')}"
    if s["kind"] == "counter":
        eps = s["episodes"]
        at = (f"{s['realigned']}/{eps} realigned, {s['flipped']} flipped first" if eps else "no past episode this deep")
        held = f"; held 30 {s['held']}/{s['held_n']}" if s.get("held_n") else ""
        return (f"{head} COUNTER close vs MA20 {_n(s['close_vs_ma20'], '+.2f')}{u} p{s['pct']} "
                f"(P95 {s['p95']}{u}); at this depth {at}{held}")
    mx = f", max {s['max']}{u}" if s.get("max") is not None else ""
    return (f"{head} ALIGNED {s['direction']} MA5-MA35 gap {s['gap']}{u} p{s['pct']} "
            f"(P90 {s['p90']}{u}{mx}, n {s['n']})")


def _current_end(row, cutoff):
    """An empty stamp preserves an undated legacy row, never a comparison."""
    year = row.get("calendar_year") or {}
    if not row.get("current") or year.get("blocked"):
        return None
    if not row.get("last_bar_end_utc") and not year and not (row.get("confluence") or {}).get("without_family"):
        return ""
    try:
        end = datetime.fromisoformat(row.get("last_bar_end_utc"))
        if end.utcoffset() == timedelta(0) and (not cutoff or end <= datetime.fromisoformat(cutoff)):
            return end.isoformat()
    except (ValueError, TypeError):
        return None


def matched(rows, cutoff=None):
    """The same contract can appear twice. Conflicting versions count zero."""
    unique, dates = {}, {}
    for aid, row in rows.items():
        vote, year = row.get("confluence") or {}, row.get("calendar_year") or {}
        end = _current_end(row, cutoff)
        if (aid in {"USDTRY", "USDHKD"} or not end or not row.get("underlying") or not vote.get("available")
                or type(vote.get("strength")) not in (int, float) or not math.isfinite(vote["strength"])):
            continue
        key = row["underlying"]
        reading = (end, vote, year)
        unique[key] = reading if unique.get(key, reading) == reading else None
    for item in unique.values():
        if item is not None:
            dates.setdefault(item[0], []).append(item)
    if not dates:
        return ""
    date = max(dates, key=lambda d: (len(dates[d]), d))
    splits, flips = [], []
    for _, vote, year in dates[date]:
        if type(year.get("disagrees")) is bool:
            splits.append(year["disagrees"])
        net = vote["bull_raw"] - vote["bear_raw"]
        scores = [p[0] for p in vote.get("without_family", {}).values() if p]
        if net and scores:
            flips.append(any(net * score < 0 for score in scores))

    def count(values):
        return f"{sum(values)}/{len(values)}" if values else "unavailable"

    return (f"4H matched {date[:16].replace('T', ' ')} UTC · largest same-bar group, {len(dates[date])} distinct "
            f"markets excluding USDHKD/TRY · calendar year vs 1,512 bars differ {count(splits)} · "
            f"non-flat raw sign reverses excluding one family {count(flips)}")


def render(h4, labels):
    built = str(h4.get("generated_utc", ""))[:16].replace("T", " ")
    rows = h4.get("assets") or {}
    cur = sorted((a for a, r in rows.items() if _current_end(r, h4.get("generated_utc")) is not None),
                 key=lambda a: -abs((rows[a].get("confluence") or {}).get("strength") or 0))
    out = [f"4H + TREND STATS built {built} UTC | descriptive context, not tested as a signal",
           "A 4-HOUR FRAME (New York 17:00 grid, completed bars; same 23 studies as daily). Columns: asset strength(-100..+100,"
           " bull-bear share of study states) bull/bear votes flagged studies last bar/last 5 bars (includes neutral flags) "
           "TL1 on 4h bars primary/short+bars (! short flipped on the last bar, ^ momentum turned) bar end UTC. "
           "XAUUSD/XAGUSD use the same COMEX futures as GOLD_FUT/SILVER_FUT. Sorted by |strength|."]
    out += [h4_line(a, rows[a]) for a in cur]
    if diagnostic := matched(rows, h4.get("generated_utc")):
        out.append(diagnostic)
    stale = sorted(set(rows) - set(cur))
    if stale:
        out.append("4H not current: " + ", ".join(stale))
    if h4.get("errors"):
        out.append("4H unavailable: " + ", ".join(sorted(h4["errors"])))
    lrows = sorted((r for r in (labels.get("rows") or []) if r.get("stats")),
                   key=lambda r: -(r["stats"].get("attention") or 0))
    lb = str(labels.get("generated_utc") or "")[:16].replace("T", " ") or "unknown"
    n_stale = sum(1 for r in lrows if r.get("stale"))
    out.append(f"B TREND STATISTICS (daily TL1 rows; labels built {lb} UTC, run {labels.get('run_date', '.')}; "
               f"{n_stale} of {len(lrows)} rows STALE; date = the asset's own bar, STALE rows say how many sessions behind). "
               "COUNTER = short trend against the primary: how far from MA20 and how past episodes this deep ended. "
               "ALIGNED = how stretched the MA5-MA35 gap is vs the asset's own aligned history. Sorted by attention.")
    blines = [x for x in (stats_line(r) for r in lrows) if x]

    def compose(n4, nb):
        a = out[:2] + out[2:2 + n4] + out[2 + len(cur):]
        omitted = []
        if n4 < len(cur):
            omitted.append(f"{len(cur) - n4} quieter 4H rows omitted for size")
        b = blines[:nb]
        if nb < len(blines):
            omitted.append(f"{len(blines) - nb} lowest-attention statistics rows omitted for size")
        return "\n".join(a + b + ([" · ".join(omitted)] if omitted else [])) + "\n"

    # Never fail publication on size (Codex P1, PR #550): trim the quietest 4H rows first, then the
    # lowest-attention statistics rows, and say what was left out.
    n4, nb = len(cur), len(blines)
    text = compose(n4, nb)
    while len(text.encode()) >= LIMIT and (n4 or nb):
        if n4:
            n4 -= 1
        else:
            nb -= 1
        text = compose(n4, nb)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--h4", default="out/h4.json")
    ap.add_argument("--out", default="out")
    a = ap.parse_args(argv)
    h4 = json.loads(Path(a.h4).read_text())
    try:
        with urllib.request.urlopen(urllib.request.Request(LABELS, headers={"User-Agent": "MacroDesk/Technicals-4H"}), timeout=40) as r:
            labels = json.loads(r.read())
    except Exception as e:  # noqa: BLE001  the 4H block must still publish
        labels = {"rows": [], "run_date": f"unavailable ({type(e).__name__})"}
    text = render(h4, labels)
    Path(a.out, "h4_digest.txt").write_text(text, encoding="utf-8")
    print(f"h4_digest: {len(text.encode())} bytes, {text.count(chr(10))} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
