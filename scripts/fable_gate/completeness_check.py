#!/usr/bin/env python3
"""Completeness gate for the Macro Takeaways: Fable (rule R83) and Opus (rules R83 + R107), owner's ask 14 Dec 2026.

The owner's order of priorities: completeness, accuracy, macro nuance, then time.
No step may be skipped, dropped, shortened or deferred because of the clock.
The only allowed reason for a step not to run is a named data-source outage.

Usage:
    python3 -I completeness_check.py <draft.html or .txt> [--book fable|opus] [--json]
    python3 -I completeness_check.py <full.html> --match-body <body.html> [--book fable|opus]   (R106)

Exit 0 = PASS (the email may be sent). Exit 2 = FAIL: every problem is listed;
do the missing steps, rebuild the draft and run the check again.
Exit 1 = the file could not be read.

The run executes this on its draft before sending (R83). The 08:35 SGT
backstop task executes it on the sent email; a FAIL there fires a
same-morning complete edition.
"""
import html
import json
import re
import sys

# Fable book (R83). The Opus book uses the same lists with its own trade book heading (R107, below).
REQUIRED_SECTIONS = [
    "READ FIRST",
    "TRADE BOOK [Fable",
    "THE LAST 24H IN 60 SECONDS",
    "ASIA RADAR",
    "DOLLAR DRIVERS",
    "CREDIT & FUNDING",
    "AI INSIGHTS",
    "ASIA RATES",
    "CROSS-THEME SYNTHESIS",
    "WHAT COULD THE MARKET BE GETTING WRONG?",
    "RADAR (SGT)",
    "ADMIN FLAGS",
    "SHADOW BOOK",
    "FOOTER",
]

# Footer lines both books must print: one per rule input read (R40 Exa, R61 Bloomberg,
# R62 desk pack, R63 AI feed, R64 aids, R77 Asia radar, R88 papers radar, R94 angle sweep, R93 alt data, R99 multi-asset, R105 factor watch, R81 study leads, R12 odds, R04 attention).
COMMON_FOOTER = [
    "Completeness:",          # R83/R84's own footer line
    "Must run:",
    "DROPLATE:",              # printed as "dropped (late):"
    "Completeness sweep:",
    "Accuracy gate:",
    "Grok consolidated:",
    "Market pack:",
    "Study leads:",
    "Asia radar:",
    "Papers radar:",
    "Angle sweep:",           # R94 (in force 17 Dec 2026)
    "Alt data:",              # R93 (in force 16 Dec 2026; Opus left it out on 17 Dec)
    "C09 odds:",              # R98 (in force 18 Dec 2026; Opus left it out on 18 Dec)
    "Multi-asset:",           # R99 (in force 19 Dec 2026): rates, equities and FX tested/carded
    "Factor watch:",          # R105 (in force 20 Dec 2026): Brandt Factor rows carded/tested
    "Exa:",
    "Bloomberg:",
    "Desk pack:",
    "AI feed:",
    "Aids:",
    "Prediction markets:",
    "Attention table:",
]

REQUIRED_FOOTER = COMMON_FOOTER + ["Opus strengths (R82):"]

# R107 (22 Dec 2026, owner: the Opus 5.6 Takeaways is identical to Fable's): one standard for both books.
# Before R107 the Opus list was shorter (R84). Only the trade book heading differs.
OPUS_SECTIONS = [s.replace("[Fable", "[Opus") for s in REQUIRED_SECTIONS]
OPUS_FOOTER = list(REQUIRED_FOOTER)

# R102 (19 Dec 2026, owner's "go ahead"): the EMAIL BODY (both books since R107) is a short one-email view and the complete edition is
# the attached macro_takeaways_<fable|opus>_<date>_full.html, which the run gates with the full lists above before sending.
# A body that says so ("gate on full file: PASS") and carries no READ FIRST box is checked as a body: the two kept
# sections and that footer line; the time, skip and placeholder checks still run on it. The full file is never a body.
BODY_MARK = re.compile(r"gate on full file:\s*PASS\b", re.I)
# R104 (20 Dec 2026, owner): "What could the market be getting wrong?" no longer prints in the body; the full file keeps it.
BODY_SECTIONS = ["THE LAST 24H IN 60 SECONDS"]


# R106 (21 Dec 2026, owner: "both should be same ... ensure nothing is missed"): ONE 60 seconds. The run writes it once
# in the full file and the body prints it verbatim, so email and dashboard carry the same items. A body must say so in
# its footer; --match-body compares the two blocks line by line (visible text, so Gmail's link rewriting is harmless).
SIXTY_HEAD = "THE LAST 24H IN 60 SECONDS"
SIXTY_END = ["ATTENTION TOP 3", "SEASONAL & POSITIONING", "ASIA RADAR", "PAPERS RADAR", "DOLLAR DRIVERS",
             "CREDIT & FUNDING", "AI INSIGHTS", "WHAT COULD THE MARKET BE GETTING WRONG?", "THEMES", "FOOTER"]
SIXTY_MIN = 20
SIXTY_MATCH_MARK = re.compile(r"60 seconds same as (?:the )?full file:\s*PASS\b", re.I)
NUMBERED = re.compile(r"^\s*(\d{1,3})\.\s+\S")


def sixty_lines(text: str):
    """Visible lines of THE LAST 24H IN 60 SECONDS block, whitespace collapsed, blank lines dropped."""
    i = text.find(SIXTY_HEAD)
    if i < 0:
        return None
    rest = text[i + len(SIXTY_HEAD):]
    ends = [rest.find(h) for h in SIXTY_END]
    ends = [e for e in ends if e >= 0]
    block = rest[:min(ends)] if ends else rest
    return [" ".join(l.split()) for l in block.split("\n") if l.strip()]


def match_sixty(full_text: str, body_text: str):
    problems = []
    full, body = sixty_lines(full_text), sixty_lines(body_text)
    if full is None or body is None:
        return [f"60 SECONDS MATCH: no '{SIXTY_HEAD}' block in the {'full file' if full is None else 'body'}"]
    n = sum(1 for l in full if NUMBERED.match(l))
    if n < SIXTY_MIN:
        problems.append(f"60 SECONDS TOO SHORT: {n} numbered items in the full file, at least {SIXTY_MIN} (R106; no upper cap)")
    if full != body:
        fs, bs = set(full), set(body)
        only_f = [l for l in full if l not in bs]
        only_b = [l for l in body if l not in fs]
        for l in only_f[:5]:
            problems.append(f"60 SECONDS DIFFER, in the full file (dashboard) but not the email: {l[:160]}")
        for l in only_b[:5]:
            problems.append(f"60 SECONDS DIFFER, in the email but not the full file (dashboard): {l[:160]}")
        if not only_f and not only_b:
            problems.append("60 SECONDS DIFFER: same lines in a different order; copy the full file's block verbatim")
        elif len(only_f) + len(only_b) > 10:
            problems.append(f"60 SECONDS DIFFER: {len(only_f)} + {len(only_b)} lines in all; copy the full file's block verbatim")
    return problems


def is_body(text: str) -> bool:
    return bool(BODY_MARK.search(text)) and "READ FIRST" not in text

# A "not run" / "skipped" note is acceptable only when it names a data outage.
OUTAGE = re.compile(
    r"error|fail|unreachable|\bdown\b|outage|time[d ]?out|http|\b[45]\d\d\b|"
    r"unavailable|no data|not published|not yet published|missing|empty|denied|"
    r"rate.?limit|refused|blocked|not found|no new|not needed|none due|n/a|inline result|"
    r"flagged (rows|items|lines)",
    re.I,
)

SKIP_WORD = re.compile(
    r"\b(not run|not re-?read|skipped|dropped|omitted|deferred|left out|cut|trimmed|"
    r"not read|not queried|not made|not fetched|not used|not loaded)\b",
    re.I,
)

# Clock-related reasons are never acceptable (R83).
TIME_REASON = [
    (re.compile(r"\bfor time\b", re.I), "a step was left out 'for time'"),
    (re.compile(r"\(time\)", re.I), "a step was marked '(time)'"),
    (re.compile(r"\b(not run|skipped|dropped|omitted|deferred|left out|trimmed|partial)\b"
                r"[^.;·\n]{0,60}\b(time|late|deadline|clock|07:[0-5]\d|08:[0-5]\d)\b", re.I),
     "a step was cut for the clock"),
    (re.compile(r"\b(time|deadline|clock)\b[^.;·\n]{0,25}\b(skip|drop|not run|omit|defer|cut)", re.I),
     "a step was cut for the clock"),
    (re.compile(r"DROPLATE:(?!\s*none\b)\s*[^·\n]{2,}", re.I),
     "the footer lists reads dropped as late"),
    (re.compile(r"Must run:[^·\n]*NOT RUN", re.I), "a MUST RUN read did not run"),
]


# A template slot the run never filled, e.g. "catalyst: <orchestrator>" (19 Dec 2026, owner: "fix the bug").
# Checked on the visible text, after HTML tags are stripped and entities decoded, so only literal angle-bracketed
# words remain: one to four words (the first of 3+ letters) of letters, spaces, "_", "/" or "-", no digits (so "p<0.05" never matches).
PLACEHOLDER = re.compile(r"<\s*([A-Za-z][A-Za-z_/-]{2,}(?:\s[A-Za-z_/-]+){0,3})\s*>")


def to_text(raw: str) -> str:
    if "<" in raw and ">" in raw:
        raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
        raw = re.sub(r"(?i)<br\s*/?>|</p>|</tr>|</li>|</h\d>|</div>|</table>", "\n", raw)
        raw = re.sub(r"<[^>]+>", " ", raw)
    t = html.unescape(raw).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return t


def footer_label_rx(label: str):
    """Match a footer label, also when the spec's step number sits before the colon
    ("Completeness sweep 2.2:" counts as "Completeness sweep:")."""
    base = label[:-1] if label.endswith(":") else label
    return re.compile(re.escape(base) + r"(?:\s+\d+(?:\.\d+)*[a-z]?)?\s*:")


def check(text: str, book: str = "fable"):
    sections, footer_req = (OPUS_SECTIONS, OPUS_FOOTER) if book == "opus" else (REQUIRED_SECTIONS, REQUIRED_FOOTER)
    if is_body(text):
        sections, footer_req = BODY_SECTIONS, []
    problems = []
    # the footer label "dropped (late):" is itself not a skip; mask it
    text = re.sub(r"dropped \(late\):", "DROPLATE:", text, flags=re.I)
    for s in sections:
        if s not in text:
            problems.append(f"MISSING SECTION: {s}")
    fpos = text.rfind("FOOTER")
    footer = text[fpos:] if fpos >= 0 else ""
    if is_body(text):
        footer = text[BODY_MARK.search(text).start() - 400:] if BODY_MARK.search(text).start() > 400 else text
    for s in footer_req:
        if not footer_label_rx(s).search(footer):
            problems.append(f"MISSING FOOTER LINE: {s}")
    if is_body(text) and not SIXTY_MATCH_MARK.search(text):
        problems.append("MISSING BODY FOOTER: '60 seconds same as full file: PASS (<n> items)' (R106: run "
                        "completeness_check.py <full.html> --match-body <body.html> and print its result)")
    seen = set()
    for rx, why in TIME_REASON:
        for m in rx.finditer(text):
            a = max(0, m.start() - 80)
            snip = " ".join(text[a:m.end() + 80].split())
            key = (why, m.start() // 200)
            if key in seen:
                continue
            seen.add(key)
            problems.append(f"TIME CUT ({why}): ...{snip}...")
    for m in SKIP_WORD.finditer(footer):
        tail = footer[m.start():m.start() + 160]
        head = re.split(r"[·;\n]", footer[max(0, m.start() - 60):m.start()])[-1]
        clause = head + re.split(r"[·;\n]", tail, maxsplit=1)[0]
        if not OUTAGE.search(clause):
            snip = " ".join(footer[max(0, m.start() - 60):m.start() + 120].split())
            problems.append(f"SKIP WITHOUT A NAMED OUTAGE: ...{snip}...")
    for m in PLACEHOLDER.finditer(text):
        # the footer's reply instructions ("Reply with the [numbers] ... add: <question> ...") are meant for the reader
        if "Reply with" in text[max(0, m.start() - 160):m.start()]:
            continue
        snip = " ".join(text[max(0, m.start() - 60):m.end() + 20].split())
        problems.append(f"UNFILLED PLACEHOLDER {m.group(0)}: fill it (catalyst: the dated event, or 'no catalyst') "
                        f"or drop the clause: ...{snip}...")
    # one entry per distinct snippet
    out, dup = [], set()
    for p in problems:
        if p not in dup:
            dup.add(p)
            out.append(p)
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    try:
        raw = open(argv[1], encoding="utf-8", errors="replace").read()
    except OSError as e:
        print(f"COMPLETENESS: cannot read {argv[1]}: {e}")
        return 1
    if raw.lstrip().startswith("{"):
        try:  # a saved Gmail get_message result: use the HTML part only
            d = json.loads(raw)
            raw = d.get("htmlBody") or d.get("plaintextBody") or raw
        except ValueError:
            pass
    book = "opus" if "--book" in argv and argv[argv.index("--book") + 1] == "opus" else "fable"
    problems = check(to_text(raw), book)
    if "--match-body" in argv:
        bpath = argv[argv.index("--match-body") + 1]
        try:
            braw = open(bpath, encoding="utf-8", errors="replace").read()
        except OSError as e:
            print(f"COMPLETENESS: cannot read {bpath}: {e}")
            return 1
        if braw.lstrip().startswith("{"):
            try:
                d = json.loads(braw)
                braw = d.get("htmlBody") or d.get("plaintextBody") or braw
            except ValueError:
                pass
        mp = match_sixty(to_text(raw), to_text(braw))
        problems += mp
        if not mp and "--json" not in argv:
            n = sum(1 for l in sixty_lines(to_text(raw)) if NUMBERED.match(l))
            print(f"R106: 60 seconds same as full file: PASS ({n} items)")
    if "--json" in argv:
        print(json.dumps({"pass": not problems, "problems": problems}, indent=1))
    else:
        for p in problems:
            print(p)
        n = (len(OPUS_SECTIONS) + len(OPUS_FOOTER)) if book == "opus" else (len(REQUIRED_SECTIONS) + len(REQUIRED_FOOTER))
        if is_body(to_text(raw)):
            n = len(BODY_SECTIONS) + 1
            print("R102 one-email body: checked as a body (the run gates the attached full edition before sending)")
        print(f"COMPLETENESS: {'PASS' if not problems else 'FAIL'} "
              f"({len(problems)} problem(s); {n} required items checked)")
    return 0 if not problems else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
