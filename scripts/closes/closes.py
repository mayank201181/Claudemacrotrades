"""Canonical daily closes snapshot: one set of closes every Macro Takeaways reads (owner's yes, 14 Dec 2026).

It runs the market pack's own section A (FX at 17:00 New York from hourly bars, futures on the named contract,
completed sessions only), the pack's independent 5-day self-check and section K (US Treasury curve and real yields,
policy rates in force, releases OUT/DUE), and writes them as one small file: closes_latest.txt. Because the numbers
come from the same code as market_pack_latest, the snapshot and the pack can never disagree on a close.

Readers: Gemini Book & Tape Marker (06:10 SGT), Gemini Carbon and Neon, the Gemini YouTube and Podcast digests' tape
steps, the Gemini USD pulses, Pipeline Neon, and the Fable and Opus Takeaways. Single writer: the feeder thread.

Usage: python3 -I scripts/closes/closes.py --out DIR [--marketpack PATH_TO_marketpack.py]
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MP = os.path.join(HERE, "..", "marketpack", "marketpack.py")


def load_marketpack(path):
    spec = importlib.util.spec_from_file_location("marketpack", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["marketpack"] = mod
    spec.loader.exec_module(mod)
    return mod


def num(x, d=6):
    if x is None or x != x:
        return None
    return round(float(x), d)


NORMAL_DAYS = 20


def normal_days(mp, rows):
    """{label: average absolute 1-day move of the last 20 sessions}, in % (yields: bp), from the pack's own bars. The
    Gemini daytime sweeps measure a move against it; before 24 Dec 2026 they had nowhere to read it."""
    out = {}
    for r in rows:
        fx = getattr(mp, "FXNY", {}).get(r["label"])
        closes = [fx[d] for d in sorted(fx)] if fx else [b[4] for b in getattr(mp, "BARS", {}).get(r["label"], [])]
        closes = [c for c in closes if c is not None and c == c and c != 0][-(NORMAL_DAYS + 1):]
        if len(closes) < NORMAL_DAYS + 1 or "PROXY" in r["notes"]:
            continue
        moves = [abs(b - a) * 100 if r["kind"] == "yld" else abs(b / a - 1) * 100 for a, b in zip(closes, closes[1:])]
        out[r["label"]] = round(sum(moves) / NORMAL_DAYS, 1 if r["kind"] == "yld" else 2)
    return out


def build(mp):
    built = mp.NOW.astimezone(mp.SGT)
    a_lines, a_ok = mp.section_a()
    fails, checked = mp.self_check()
    failed_labels = {}
    for f in fails:
        for prefix in ("SELF-CHECK FAIL ", "SELF-CHECK n/a "):
            if f.startswith(prefix) and ":" in f:
                failed_labels[f[len(prefix):].split(":", 1)[0]] = f
    kinds = {label: kind for label, _sym, kind in mp.ASSETS}
    # Section A prints "stale by N d" in its flags column when Yahoo's last completed session is older than the
    # expected one; A_CHECK does not carry it, so read it back from the printed rows (label = first field up to " (").
    stale, shut = {}, {}
    for line in a_lines:
        parts = line.split(" | ")
        if len(parts) < 5:
            continue
        lab = parts[0].split(" (")[0]
        m = re.search(r"stale by \d+ d[^,]*\)", parts[-1]) or re.search(r"stale by \d+ d", parts[-1])
        if lab in kinds and m:
            stale[lab] = m.group(0)
        m = re.search(r"market closed [^,]*", parts[-1])
        if lab in kinds and m:
            shut[lab] = m.group(0)
    primary = {label: sym.split("|")[0] for label, sym, _kind in mp.ASSETS}
    rows = []
    for item in mp.A_CHECK:
        label, kind, sym, basis, d_last, d_prev, d1, last, prev = item
        check = "MISMATCH" if failed_labels.get(label, "").startswith("SELF-CHECK FAIL") else (
            "n/a" if label in failed_labels or basis == "fxday" or (label, d_prev) in mp.FILLED else "agree")
        if basis in ("fx60", "fxday", "fut5", "fut"):
            ctime = dt.datetime.fromtimestamp(mp._ny_cut(d_last), mp.SGT).strftime("%Y-%m-%d %H:%M SGT")
        else:
            ctime = "session close"
        notes = []
        if sym.endswith("=F"):
            notes.append("continuous future, contract not identified: a 1d change may span a roll")
        elif basis in ("fut5", "fut") and sym != primary.get(label):
            notes.append(f"contract {sym.split('.')[0]}")
        elif sym != primary.get(label) and basis not in ("fut5", "fut"):
            notes.append(f"PROXY: bars from {sym}, not {primary.get(label)}; do not cite as {label}")
        if label in stale:
            # check MISMATCH (not a new value) so every reader's existing "MISMATCH is not citable" rule covers it
            notes.insert(0, f"STALE: {stale[label]}; do not cite as the latest close")
            check = "MISMATCH"
        if (label, d_prev) in mp.FILLED:
            notes.append(f"{d_prev.isoformat()} is blank in Yahoo's daily file, prior from its previous close or last 5-minute price")
        if label in shut:
            notes.append(shut[label])
        if basis == "fut5":
            notes += [f"{d.isoformat()} closed early: its price is the day's last quote or settlement, not a 17:00 price"
                      for d in (d_prev, d_last) if mp._half_day("US", d)]
        if d_last.weekday() >= 5 or d_prev.weekday() >= 5:
            notes.append("WEEKEND SESSION DATE: do not cite")
            check = "MISMATCH"
        rows.append(dict(
            label=label, kind=kinds.get(label, kind), close=num(last), session=d_last.isoformat(),
            close_time=ctime, prior=num(prev), prior_session=d_prev.isoformat(),
            chg_1d=num(d1, 3), unit="bp" if kind == "yld" else "%",
            basis={"fx60": "17:00 New York close from hourly bars", "fxday": "00:00 London daily bar (fallback)",
                   "fut5": "17:00 New York price from 5-minute bars, not the settlement",
                   "fut": "Yahoo daily bar (fallback): settlement or last trade", "day": "exchange session close"}.get(basis, basis),
            source="Yahoo Finance " + sym, check=check, notes="; ".join(notes)))
    seen = {r["label"] for r in rows}
    missing = [label for label, _s, _k in mp.ASSETS if label not in seen]
    try:
        k_lines, k_status = mp.section_k()
    except Exception as e:  # noqa: BLE001
        k_lines, k_status = [f"## K. FACTS BLOCK: failed ({type(e).__name__}: {e})"], "failed"
    return built, rows, missing, fails, checked, k_lines, k_status, a_ok


def level(x, yld=False):
    """Display precision: yields 3 dp; prices by size (under 10: 5 dp, under 1000: 3, else 2); the JSON keeps 6."""
    if x is None:
        return "n/a"
    if yld:
        return f"{x:.3f}"
    a = abs(x)
    return f"{x:.5f}" if a < 10 else f"{x:.3f}" if a < 1000 else f"{x:.2f}"


HOW = """HOW TO USE (every Macro Takeaways and every Gemini task that prints a market level; owner's yes, 14 Dec 2026)
1. This file is the desk's ONE set of closes. Take every close, prior close and 1-day change from the CLOSES table with
   its session date. Rows whose check says MISMATCH (this includes rows whose notes say STALE), or whose notes say PROXY or WEEKEND,
   are not citable. Do not fetch the same close again from another site, except: (a) such a row, or a market listed
   under NOT IN THIS FILE, (b) a market this file does not carry. Cite such a level with its own source and time.
   Notes that say "market closed" mean a holiday: the row holds that market's last session and is citable with its date.
2. FX closes are 17:00 New York (the desk's convention). A close-time column names when that session closed in SGT.
   Futures rows name the contract (e.g. BZG27.NYM is Brent Feb-27); never mix two contracts in one 1-day change.
   Their prices are also 17:00 New York, not the exchange settlement: a settlement-to-settlement move can differ by 1% or
   more on a volatile day, so say which one a quoted move is.
3. Yields: UST 5Y/10Y/30Y rows are Yahoo index yields; the US Treasury curve in section K1 is the official one and wins
   for UST levels. Policy rates: section K2 only. Releases: K3 says OUT or DUE by the build clock; never print a number
   for a release that is DUE.
4. While the side-by-side week runs (to 21 Dec 2026), a task that still fetches its own closes compares them with this
   file and logs any difference over FX 0.3%, yields 5bp, indices and commodities 1% as "CLOSES DIFF <label> <own> vs
   <file>"; this file's number is the one printed.
5. Stale or missing file (built more than 20 hours ago, or not found): say "closes_latest: stale" and fall back to your
   own fetch."""


def render(built, rows, missing, fails, checked, k_lines, k_status, a_ok, total, normal=None):
    agree = sum(r["check"] == "agree" for r in rows)
    mism = sum(r["check"] == "MISMATCH" for r in rows)
    stale_n = sum(r["notes"].startswith("STALE") for r in rows)
    out = [f"CLOSES LATEST — built {built:%a %d %b %Y %H:%M} SGT · {len(rows)}/{total} markets · self-check "
           f"{agree} agree, {mism} mismatch (of which {stale_n} stale) · K {k_status}",
           "Single writer: scripts/closes/closes.py (market pack section A + self-check + section K) run by the feeder "
           "thread. Sources: Yahoo Finance (delayed), US Treasury, FRED, ECB, BoE, RBA, BoC, BIS via the Countries tab.",
           "", HOW, "",
           "## CLOSES",
           "label | close | session | close time | prior | prior session | 1d | basis | source | check | notes"]
    for r in rows:
        y = r["kind"] == "yld"
        out.append(" | ".join(str(x) for x in (
            r["label"], level(r["close"], y), r["session"], r["close_time"], level(r["prior"], y), r["prior_session"],
            f"{r['chg_1d']:+.{1 if y else 2}f}{r['unit']}" if r["chg_1d"] is not None else "n/a", r["basis"], r["source"],
            r["check"], r["notes"] or "-")))
    out.append("")
    out.append("## NOT IN THIS FILE (fetch failed or live 24h market): " + (", ".join(missing) or "none"))
    if normal:
        unit = {r["label"]: "bp" if r["kind"] == "yld" else "%" for r in rows}
        out += ["", f"## NORMAL DAY (average absolute 1-day move of the last {NORMAL_DAYS} sessions; a move divided by it is \"x times "
                    "its normal day\")", " · ".join(f"{k} {v}{unit[k]}" for k, v in normal.items())]
    if fails:
        out += ["", "## SELF-CHECK LINES"] + fails
    out += [""] + k_lines
    out += ["", "## JSON (same rows, machine-readable)",
            json.dumps(dict(built=built.isoformat(), rows=rows, missing=missing), separators=(",", ":")),
            f"END CLOSES {built:%Y%m%d}"]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    ap.add_argument("--marketpack", default=DEFAULT_MP)
    a = ap.parse_args()
    mp = load_marketpack(os.path.abspath(a.marketpack))
    built, rows, missing, fails, checked, k_lines, k_status, a_ok = build(mp)
    if not rows:
        raise SystemExit("closes unavailable: zero rows")
    text = render(built, rows, missing, fails, checked, k_lines, k_status, a_ok, len(mp.ASSETS), normal_days(mp, rows))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "closes_latest.txt")
    with open(path, "w") as f:
        f.write(text)
    print(f"ok: {path} {len(text.encode())} bytes · {len(rows)} rows · missing {len(missing)} · K {k_status}")


if __name__ == "__main__":
    main()
