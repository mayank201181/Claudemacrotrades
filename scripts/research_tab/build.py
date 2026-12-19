"""Build the Research tab file (research_tab/research.json) from the Codex findings log and the daily scan files.

Owner's ask 19 Dec 2026 (thread "Move quant research to Codex"): keep every research result in one Macro Desk tab so
the knowledge accumulates, the way the Deep dives tab keeps every deep dive. Inputs live in project files:
codex/findings_log.md (verified findings, one section per run) and codex/daily/Dnn_<date>.json (daily scan items with
n, caveat, assets, as_of). Public-data research only: no trade, theme or digest data goes in.

Usage: python3 build.py <codex dir> <out json>
"""
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone

MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
RUN_ID = re.compile(r"\b([CDA]\d{2}[a-z]?(?:/[CDA]\d{2}[a-z]?)?)\b")
ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
DMY = re.compile(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (20\d\d)\b")
DM = re.compile(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b")
PR = re.compile(r"PR #(\d+)")
# Drive file ids and similar long tokens stay out of the public file.
LONG_ID = re.compile(r"\b[A-Za-z0-9_-]{25,}\b")


def scrub(t):
    return LONG_ID.sub("[id withheld]", t)


def find_date(text, year_hint=None):
    m = ISO.search(text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = DMY.search(text)
    if m:
        return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    m = DM.search(text)
    if m and year_hint:
        return f"{year_hint}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    return None


def kind(run_id):
    if not run_id:
        return "note"
    return {"C": "study", "D": "daily scan", "A": "Astra study"}.get(run_id[0], "study")


def section(title, bullets, year_hint):
    rid = RUN_ID.search(title)
    rid = rid.group(1) if rid else None
    return {
        "id": rid,
        "kind": kind(rid),
        "date": find_date(title, year_hint) or (find_date(" ".join(bullets), year_hint) if bullets else None),
        "title": scrub(title.strip()),
        "pr": list(dict.fromkeys(int(x) for x in PR.findall(title + " " + " ".join(bullets))))[:3],
        "items": [scrub(b) for b in bullets],
    }


def parse_log(text, year_hint="2026"):
    """Sections start at '## '. Bullets before the first heading are one-run entries each."""
    runs, title, bullets, cur = [], None, [], None

    def flush_bullet():
        nonlocal cur
        if cur is not None:
            bullets.append(" ".join(cur.split()))
            cur = None

    def flush_section():
        nonlocal bullets
        flush_bullet()
        if title is not None and bullets:
            runs.append(section(title, bullets, year_hint))
        bullets = []

    for line in text.splitlines():
        if line.startswith("## "):
            flush_section()
            title = line[3:]
        elif line.startswith("- "):
            flush_bullet()
            if title is None:   # top-of-file entries: "- C02 title (...): finding"
                head, _, rest = line[2:].partition("): ")
                runs.append(section(head + ")" if rest else head, [], year_hint))
                cur = rest or line[2:]
                runs[-1]["items"] = [scrub(cur)]
                cur = None
                continue
            cur = line[2:]
        elif line.startswith((" ", "\t")) and line.strip():
            if cur is not None:
                cur += " " + line.strip()
            elif title is None and runs:
                runs[-1]["items"][-1] += " " + line.strip()
        elif not line.strip():
            flush_bullet()
    flush_section()
    return runs


def load_scans(codex_dir):
    scans = []
    for p in sorted(glob.glob(os.path.join(codex_dir, "daily", "D[0-9]*_*.json"))):
        base = os.path.basename(p)
        run = base.split("_")[0]
        day = base.split("_")[1].rsplit(".", 1)[0]
        try:
            items = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict) or not it.get("headline"):
                continue
            scans.append({"run": run, "date": day, "topic": it.get("topic"), "headline": it.get("headline"),
                          "n": it.get("n"), "caveat": it.get("caveat"), "assets": it.get("assets") or [],
                          "as_of": it.get("as_of")})
    return scans


def build(codex_dir):
    text = open(os.path.join(codex_dir, "findings_log.md"), encoding="utf-8").read()
    runs = parse_log(text)
    runs.sort(key=lambda r: (r["date"] or ""), reverse=True)   # stable: log order within a day
    scans = load_scans(codex_dir)
    scans.sort(key=lambda s: s["date"], reverse=True)
    return {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "note": "Verified Codex research (findings log) and daily scan items. Scans are descriptive, not tested; "
                "studies say how they were checked. All of it reaches both Takeaways through bundle sections 3g/3h, "
                "and R100 makes every run re-judge open and pending cards against it.",
        "runs": runs,
        "scans": scans,
    }


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    data = build(src)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(data['runs'])} runs, {len(data['scans'])} scan items -> {out}")
