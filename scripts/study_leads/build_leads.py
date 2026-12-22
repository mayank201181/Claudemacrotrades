#!/usr/bin/env python3
"""Build the daily STUDY LEADS file (Drive study_leads_latest) from the desk's study outputs.

Owner's ask 13 Dec 2026 (thread "Turn study calls into trades"): every live call from the desk study, the extremes
scanner, the Gemini analog engine and any manual lead goes into one file that both Macro Takeaways must test (rule R81):
each lead becomes a card tagged with its source, or a TESTED line with the reason it failed.

Usage:
  python3 -I build_leads.py --today YYYY-MM-DD --out study_leads_latest.txt \
      [--desk desk_study_log.txt] [--extremes extremes_latest.txt] [--analogs gaid_analogs.txt] \
      [--manual manual_leads.txt] [--prev previous_study_leads.txt]

Every input is optional; a missing or stale input is named in the SOURCES block and the build goes on.
Standard library only. No network. Reads files, writes one file. No levels or data live in this repo.
"""
import argparse
import datetime as dt
import os
import re
import sys

COLS = ["id", "source", "asset", "direction", "horizon", "from", "kill", "why", "origin", "expires"]
SEP = " | "


def clean(s):
    s = (s or "").replace("﻿", "").replace("\r", " ").replace("\n", " ").replace("|", "/")
    s = s.replace("\\", "")  # Drive Doc export escapes (\_, \#, \&) when a Doc was read rendered
    return re.sub(r"\s+", " ", s).strip()


def short(s, n=220):
    s = clean(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def read(path):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read().replace("\r\n", "\n").replace("\r", "\n")


def slug(s):
    return re.sub(r"[^A-Z0-9]+", "", s.upper())[:12] or "X"


def horizon_days(h):
    """Calendar days a horizon spans: '2-6w' -> 42, '20d' -> 28 (sessions), '1m' -> 31, '3m' -> 92."""
    h = (h or "").lower()
    m = re.findall(r"(\d+(?:\.\d+)?)\s*-?\s*(?:to\s*)?(\d+(?:\.\d+)?)?\s*(w|wk|week|weeks|d|day|days|session|sessions|m|mo|month|months)\b", h)
    best = 0
    for a, b, u in m:
        n = float(b or a)
        if u.startswith("w"):
            d = n * 7
        elif u.startswith("d") or u.startswith("s"):
            d = n * 1.4
        else:
            d = n * 31
        best = max(best, d)
    return int(round(best)) or 28


def direction_of(text):
    t = (text or "").lower()
    if re.search(r"\b(lower|down|short|fade the rally|weaker|bearish|sell)\b", t):
        return "DOWN"
    if re.search(r"\b(higher|up|long|bounce|stronger|bullish|buy)\b", t):
        return "UP"
    return ""


def lead(**kw):
    d = {c: "" for c in COLS}
    d.update({k: clean(v) for k, v in kw.items()})
    return d


# ---------------------------------------------------------------- desk study log
def from_desk(text, today, notes):
    out = []
    if text is None:
        notes.append("desk_study_log: missing")
        return out
    n_calls = 0
    for line in text.splitlines():
        if not re.match(r"\s*\d{4}-\d{2}-\d{2}\s*\|", line):
            continue
        f = [x.strip() for x in line.split("|")]
        if len(f) < 5:
            continue
        date, market, call, horizon, level = f[:5]
        rest = f[5:]
        if market.upper() in ("STUDY", "NOTE") or re.search(r"no read|no email", call, re.I):
            continue
        kill = why = ""
        status = ""
        extra = []
        for x in rest:
            xl = x.lower()
            if xl.startswith("kill:") or xl.startswith("breaks if:") or xl.startswith("kill "):
                kill = x.split(":", 1)[-1].strip()
            elif xl.startswith("why:"):
                why = x.split(":", 1)[-1].strip()
            elif re.match(r"(score|scored|result)\s*:", xl) or re.match(r"(wrong|killed|closed|right|stopped)\b", xl):
                status = x
            else:
                extra.append(x)
        if not why:
            why = "; ".join(e for e in extra if e.lower() not in ("email", "no email"))
        try:
            origin = dt.date.fromisoformat(date)
        except ValueError:
            continue
        expires = origin + dt.timedelta(days=horizon_days(horizon))
        n_calls += 1
        if expires < today:
            continue
        if re.search(r"\b(wrong|killed|stopped|closed)\b", status, re.I):
            notes.append(f"desk study {market} {date}: dropped, log says '{short(status, 60)}'")
            continue
        direc = direction_of(call)
        out.append(lead(
            id=f"DS-{origin:%Y%m%d}-{slug(market)}",
            source="desk study/analogs",
            asset=market,
            direction=(f"{direc} ({call})" if direc else call),
            horizon=horizon,
            **{"from": level},
            kill=kill or "not in log: set at test from the call's 'breaks if' (desk study note) and the pack",
            why=why or f"desk study {date}: {call}",
            origin=origin.isoformat(),
            expires=expires.isoformat(),
        ))
    notes.append(f"desk_study_log: {n_calls} dated calls, {len(out)} live")
    return out


# ---------------------------------------------------------------- extremes scanner
SEASONAL = []  # (asset, direction, text) from extremes_latest section B, CLEARS PLACEBO only


def from_extremes(text, today, notes):
    out = []
    if text is None:
        notes.append("extremes_latest: missing")
        return out
    first = text.splitlines()[0] if text.strip() else ""
    m = re.search(r"built \w{3} (\d{1,2} \w{3} \d{4})", first)
    built = None
    if m:
        try:
            built = dt.datetime.strptime(m.group(1), "%d %b %Y").date()
        except ValueError:
            built = None
    if built != today:
        notes.append(f"extremes_latest: stale (built {built or 'unknown'}), not used")
        return out
    section = ""
    na = nb = nc = 0
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:4]
            continue
        f = [x.strip() for x in line.split("|")]
        if section == "A" and len(f) >= 6 and re.search(r"(UP|DOWN) extreme", f[1]):
            na += 1
            verdict = f[-1].upper()
            if verdict not in ("REVERTS", "CONTINUES"):
                continue
            asset, signal, reading, last = f[0], f[1], f[2], f[3]
            side = "UP" if " UP " in f" {signal} " else "DOWN"
            direc = ("DOWN" if side == "UP" else "UP") if verdict == "REVERTS" else side
            base = re.search(r"20d (\d+)% vs (\d+)% \(n=(\d+)[^)]*p=([\d.]+)\)", f[4])
            p95 = re.search(r"95th pct ([\d.]+)(%|bp)", f[4])
            lvl = re.match(r"([\d,]+(?:\.\d+)?)", last)
            kill = "beyond the file's 20d fade-path 95th pct"
            if p95 and lvl:
                x = float(lvl.group(1).replace(",", ""))
                adv = float(p95.group(1))
                adverse_up = (direc == "DOWN")  # a short is hurt by a rise
                if p95.group(2) == "%":
                    k = x * (1 + adv / 100) if adverse_up else x * (1 - adv / 100)
                else:  # bp on a yield or spread quoted in %
                    k = x + adv / 100 if adverse_up else x - adv / 100
                kill = f"close {'above' if adverse_up else 'below'} {k:,.4g} (20d fade-path 95th pct {adv}{p95.group(2)})"
            why = f"{signal}, {reading}; 20d {verdict.lower()} " + (
                f"{base.group(1)}% vs {base.group(2)}% (n={base.group(3)}, p={base.group(4)})" if base else "(see file)")
            out.append(lead(
                id=f"SC-{slug(asset)}-{direc}", source=f"extremes scanner/{verdict.lower()}", asset=asset,
                direction=direc, horizon="20d", **{"from": last}, kill=kill, why=why))
        elif section == "B" and len(f) >= 8 and f[-1].upper() == "CLEARS PLACEBO":
            nb += 1
            asset, direc, years, hit, med, p, placebo = f[0], f[1].upper(), f[2], f[3], f[4], f[5], f[6]
            # Context, not a lead (14 Dec 2026): a seasonal window never has a catalyst of its own and never raises p
            # (R25), so ten of them a day only crowded the TESTED lines. It is joined to a lead on the same asset.
            SEASONAL.append((asset, direc, f"seasonal: {direc.lower()} in {hit} of years {years}, median {med}, {p}, {placebo}"))
        elif section == "C" and len(f) >= 8 and f[5].upper().startswith(("CROWDED", "LEAST")):
            nc += 1
            verdict = f[-1].upper()
            if verdict not in ("REVERTS", "CONTINUES"):
                continue
            state = f[5].upper()
            crowd_long = state in ("CROWDED LONG", "LEAST SHORT")  # the high end of the 3-year range
            direc = ("DOWN" if crowd_long else "UP") if verdict == "REVERTS" else ("UP" if crowd_long else "DOWN")
            out.append(lead(
                id=f"CF-{slug(f[0])}-{direc}", source=f"CFTC extreme/{verdict.lower()}", asset=f[0], direction=direc,
                horizon="20d", **{"from": "pack level at test"}, kill="set at test",
                why=f"{state} at {f[4]} pct ({f[1]}); after past extremes {short(f[6], 120)}"))
    for d in out:
        d["origin"] = today.isoformat()
        d["expires"] = (today + dt.timedelta(days=28)).isoformat()
    notes.append(f"extremes_latest: built {built}; {na} extreme flags, {nb} placebo-clearing windows (context below, not leads), {nc} CFTC lines at an extreme; "
                 f"{len(out)} leads (REVERTS/CONTINUES only; THIN and NO EDGE are not leads)")
    return out


# ---------------------------------------------------------------- Gemini analogs
def from_analogs(text, today, notes):
    out = []
    if text is None:
        notes.append("gaid_analogs_current: missing")
        return out
    text = text.replace("\\", "")
    m = re.search(r"run_key ANALOGS-(\d{8})", text)
    rk = dt.datetime.strptime(m.group(1), "%Y%m%d").date() if m else None
    if rk != today or not re.search(r"END GAID ANALOGS", text):
        notes.append(f"gaid_analogs_current: stale or incomplete (run_key {rk or 'none'}), not used")
        return out
    n = 0
    for line in text.splitlines():
        if not line.startswith("CANDIDATE"):
            continue
        f = [x.strip() for x in line.split("|")]
        title = f[1] if len(f) > 1 else ""
        fields = {}
        for x in f[2:]:
            mm = re.match(r"(Direction|Structure|Invalidation|History[^:]*?)\s*:?\s*(.*)$", x)
            if x.startswith("History"):
                fields["History"] = x
            elif mm and mm.group(1) in ("Direction", "Structure", "Invalidation"):
                fields[mm.group(1)] = mm.group(2)
        if not fields.get("Direction"):
            continue
        n += 1
        hz = re.search(r"(\d+\s*w\s*-\s*\d+\s*w|\d+\s*-\s*\d+\s*w|\d+\s*w|\d+\s*m)\b", fields.get("Structure", ""))
        out.append(lead(
            id=f"GA-{today:%Y%m%d}-{n}", source="Gemini analogs/contradiction", asset=short(title, 90),
            direction=short(fields["Direction"], 160), horizon=(hz.group(1).replace(" ", "") if hz else "1-4w"),
            **{"from": "pack level at test"},
            kill=short(fields.get("Invalidation", "set at test"), 200),
            why=short((fields.get("History", "") + "; structure: " + fields.get("Structure", "")).strip("; "), 260),
            origin=today.isoformat(), expires=(today + dt.timedelta(days=7)).isoformat()))
    notes.append(f"gaid_analogs_current: run_key ANALOGS-{rk:%Y%m%d}; {n} CONTRADICTIONS candidates (Gemini, unverified: R64 point 2 applies)")
    return out


# ---------------------------------------------------------------- manual leads and previous file
def parse_table(text):
    rows = []
    for line in (text or "").splitlines():
        if not line.strip() or line.lstrip().startswith("#") or SEP not in line:
            continue
        f = [x.strip() for x in line.split("|")]
        if not re.match(r"^[A-Z]{2}-", f[0]):
            continue
        d = {c: (f[i] if i < len(f) else "") for i, c in enumerate(COLS)}
        d["status"] = f[len(COLS)] if len(f) > len(COLS) else ""
        rows.append(d)
    return rows


def merge(leads, manual, prev, today, notes):
    by_id = {d["id"]: d for d in leads}
    # keep id and origin for a lead that was already in yesterday's file under the same source/asset/direction
    prev_key = {(p["source"], p["asset"], p["direction"]): p for p in prev}
    for d in leads:
        p = prev_key.get((d["source"], d["asset"], d["direction"]))
        if p and d["id"].startswith(("SC-", "SE-", "CF-")) and p.get("origin"):
            d["origin"] = p["origin"]
    dropped = []
    added = 0
    for m in manual:
        if m["id"] in by_id:
            for c in COLS[1:]:
                if m.get(c):
                    by_id[m["id"]][c] = m[c]
            if re.search(r"KILLED|DROPPED|CLOSED", m.get("status", ""), re.I):
                dropped.append(f"{m['id']} ({m['status']})")
                leads = [d for d in leads if d["id"] != m["id"]]
                by_id.pop(m["id"], None)
        else:
            if re.search(r"KILLED|DROPPED|CLOSED", m.get("status", ""), re.I):
                continue
            try:
                if m.get("expires") and dt.date.fromisoformat(m["expires"]) < today:
                    continue
            except ValueError:
                pass
            d = {c: clean(m.get(c, "")) for c in COLS}
            d["source"] = d["source"] or "manual"
            leads.append(d)
            by_id[d["id"]] = d
            added += 1
    notes.append(f"manual leads: {len(manual)} lines, {added} added" + (f", dropped {', '.join(dropped)}" if dropped else ""))
    gone = [p["id"] for p in prev if p["id"] not in by_id]
    if prev:
        notes.append("since the previous file, gone: " + (", ".join(gone) if gone else "none"))
    return leads


ORDER = {"desk study": 0, "manual": 1, "extremes scanner": 2, "CFTC extreme": 3, "Gemini analogs": 4, "seasonal window": 5}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", required=True, help="Singapore date YYYY-MM-DD")
    ap.add_argument("--now", default="", help="Singapore time HH:MM for the header")
    ap.add_argument("--out", required=True)
    ap.add_argument("--desk")
    ap.add_argument("--extremes")
    ap.add_argument("--analogs")
    ap.add_argument("--manual")
    ap.add_argument("--prev")
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.today)
    notes = []
    leads = []
    leads += from_desk(read(a.desk), today, notes)
    leads += from_extremes(read(a.extremes), today, notes)
    leads += from_analogs(read(a.analogs), today, notes)
    leads = merge(leads, parse_table(read(a.manual)), parse_table(read(a.prev)), today, notes)
    for d in leads:
        for asset, direc, txt in SEASONAL:
            if asset.lower() == d["asset"].lower():
                agree = "agrees" if d["direction"].startswith(direc) else "against"
                d["why"] = clean(f"{d['why']}; {txt} ({agree})")
    leads.sort(key=lambda d: (ORDER.get(d["source"].split("/")[0], 9), d["id"]))
    counts = {}
    for d in leads:
        k = d["source"].split("/")[0]
        counts[k] = counts.get(k, 0) + 1
    L = []
    L.append(f"STUDY LEADS built: {today.isoformat()} {a.now} SGT | live leads: {len(leads)} ("
             + ", ".join(f"{k} {v}" for k, v in counts.items()) + ")")
    L.append("Read under rule R81 (both Takeaways): every lead below gets either a card whose rationale line names the "
             "lead (\"[lead <id>, <source>]\") or a TESTED line starting \"lead <id>\" with the reason it was not carded. "
             "A lead is a candidate, never a card on its own: the EV gate, R14, R25, R64 and every other rule apply as usual. "
             "Check each kill against today's market pack first; a fired kill is a TESTED line '(k) kill fired'.")
    L.append("Columns: " + SEP.join(COLS))
    L.append("")
    for d in leads:
        L.append(SEP.join(d[c] or "-" for c in COLS))
    L.append("")
    L.append("SEASONAL CONTEXT (extremes_latest windows that clear placebo; not leads, no TESTED line needed; "
             "quote one in a card's or lead's reason when it agrees or disagrees)")
    for asset, direc, txt in SEASONAL:
        L.append(f"- {asset} {direc}: {txt}")
    if not SEASONAL:
        L.append("- none")
    L.append("")
    L.append("SOURCES")
    for n in notes:
        L.append("- " + n)
    L.append("- Brandt pattern study: no daily pattern scan exists; R79 (proposed) adds the pattern prior on cards that cite a pattern. No leads.")
    L.append("- Astra studies: verdicts are base rates (desk_reference, read under R62), not dated signals. No leads.")
    L.append(f"END STUDY LEADS {today.isoformat()}")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(L[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
