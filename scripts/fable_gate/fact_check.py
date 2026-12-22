#!/usr/bin/env python3
"""Fact gate for the Opus Macro Takeaways (rule R111, owner's ask 22 Dec 2026: "zero inaccurate numbers").

The run writes the draft, checker sub-agents give every claim a verdict with a source, and this program decides whether
the email may go. It trusts nobody's word: a quote must really be in the saved source file, the line's numbers must
really be in the quote, and a line edited after its check has no verdict, so it fails until it is checked again.

    python3 -I fact_check.py prep [--body B.html] --full F.html --pack market_pack.md --inputs DIR [DIR ...] --out CHECK_DIR
        [--positioning extremes_latest.md] [--date YYYY-MM-DD] [--numbers 10]
    python3 -I fact_check.py gate (the same arguments) [--own DIR]

prep writes CHECK_DIR/check_numbers_<k>.md (one per number checker), check_logic.md (body and flagged lines) and
rules.txt (hard failures already visible). Run it again after edits: it lists only what still needs a verdict.

Verdicts, one tab-separated row per line, in CHECK_DIR/verdict_<name>.tsv:
    id <tab> OK|OWN|FIX|REMOVE|UNVERIFIED <tab> source file <tab> verbatim quote(s), " || " between two <tab> note
  OK          every number in the line is in the quote, or in a sum in the note: "calc: 5.02 - 4.98 = 0.04"
  OWN         the desk's own estimate or trade term, quoted from a non-HTML file under --own (default CHECK_DIR/../out)
  FIX/REMOVE  the line is wrong; the edited line gets a new id and needs its own verdict
  UNVERIFIED  allowed only in the full file, and only when the line itself says [unverified]
A body line resting only on our own input bundle needs a second source, or a note that starts "only source:" with why.
A web page counts only when its text was saved in CHECK_DIR/src/ first and the note carries the link.
Logic verdicts go in CHECK_DIR/logic_<name>.tsv:  id <tab> OK|FIX <tab> reason in words
Coverage goes in CHECK_DIR/coverage.tsv:  input file <tab> item <tab> IN|ADDED|LEFT OUT <tab> line id or reason
Live prices go in CHECK_DIR/live.tsv:  asset <tab> price printed <tab> price now <tab> time, ISO with offset <tab> source <tab> note
  One row for every asset the email names beside a number (prep lists them in live_assets.txt), eight different assets at least.
  "price printed" is "-" when the email gives that asset no level. Name assets as in that list.
  A price that moved more than 0.5% fails until the line is corrected, or the note says "still true: <why>" (a dated close, say)

Exit 0 = PASS, 2 = FAIL (every problem listed), 1 = an input could not be read.
"""
import argparse
import ast
import bisect
import datetime as dt
import glob
import hashlib
import html
import os
import re
import sys
from html.parser import HTMLParser

MAX_FILE = 6_000_000
LIVE_MAX_MIN = 45
LIVE_MAX_MOVE = .005
BLOCK = {"p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "table", "br", "ul", "ol", "blockquote", "hr", "section"}


# ---------------------------------------------------------------- text

class _Lines(HTMLParser):
    """Visible lines. A table row is one line, cells joined with ' | '; each line keeps its section and column titles."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.buf, self.skip, self.section, self.head, self.h2, self.rows = [], [], 0, "", "", False, []

    def flush(self):
        text = " ".join("".join(self.buf).split()).strip(" |")
        self.buf = []
        if not text:
            return
        if self.h2:
            self.section = text
        if self.rows:
            if not self.rows[-1]:
                self.rows[-1] = text
            self.head = self.rows[-1]
        self.out.append((text, self.section, self.head if self.rows else ""))

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "title", "head"):
            self.skip += 1
        if tag in BLOCK and not (tag in ("br", "p", "div") and self.rows):
            self.flush()
        if tag == "table":
            self.rows.append("")
        if tag == "h2":
            self.h2 = True
        if tag in ("td", "th"):
            self.buf.append(" | ")
        elif self.rows and tag in ("br", "p", "div"):
            self.buf.append(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "title", "head"):
            self.skip = max(0, self.skip - 1)
        if tag in BLOCK and not (tag in ("p", "div") and self.rows):
            self.flush()
        if tag == "h2":
            self.h2 = False
        if tag == "table" and self.rows:
            self.rows.pop()

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)


def lines_of(raw):
    p = _Lines()
    p.feed(re.sub(r"<!--.*?-->", "", raw, flags=re.S))
    p.close()
    p.flush()
    return p.out


def norm(text):
    text = html.unescape(text).replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    return " ".join(text.replace("\u2019", "'").split())


def line_id(text, section="", head=""):
    """The claim and what gives it its meaning: the same row under "21 Dec close" and "now" is two claims."""
    # The running item number is not part of the claim: renumbering a list must not undo its checks.
    return hashlib.sha1("\n".join((re.sub(r"^\d{1,3}\. ", "", norm(text)), norm(section), norm(head))).encode()).hexdigest()[:8]


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- numbers

MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*"
# Dates, clock times, tenors and names that hold digits: the checker reads them, the arithmetic does not need them.
NOT_VALUES = re.compile(
    r"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}(?:\s?[-/]\s?\d{1,2})? " + MONTH + r"\b(?: 20\d\d\b)?|\b" + MONTH + r"[ -]\d{1,2}\b(?![.,]?\d)"
    r"|\b\d{1,2}:\d\d\b|\b(?:19|20)\d\d(?:/\d\d)?\b(?![.,]\d)"
    r"|(?<![\d.,$€£¥])\b(?:1|2|3|6|9|12|18)m\b|(?<![\d.,$€£¥])\b\d{1,3}[- ]?(?:y|yr|w|d|Y|M|W|D|year|month|week|day|session|quarter|hour|minute)s?\b(?!\s?/)"
    r"|\bS&P \d{3}\b|\bNasdaq[- ]100\b|\bStoxx \d+\b|\bCSI ?300\b|\bASX ?200\b|\bRussell 2000\b|\bNikkei 225\b|\bFTSE 100\b"
    r"|\b(?:SPX|NDX|N|KS|US|DE|UK|JP)\d+Y?\b|\bDDR\d\b|\bQ[1-4]\b|\bH[12]\b|\bG(?:7|10|20)\b|\bR\d{2,3}\b|\bM\d\d\b|\bP\d+\b|\bA\d\d\b"
    r"|^\s*\d{1,3}\. |\[\d+\]|\bpart \d of \d\b")
SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "bn": 1e9, "b": 1e9, "billion": 1e9,
         "tn": 1e12, "trn": 1e12, "trillion": 1e12}
NUM = re.compile(r"(?<![\w.])[$€£¥]?(?:Rs|INR|EUR|USD|US\$)?\s?(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
                 r"(?:\s?(trillion|billion|million|thousand|trn|tn|bn|mn|m|k)\b)?")


class Number:
    __slots__ = ("raw", "value", "scale", "places", "start", "end")

    def __init__(self, m):
        digits = m.group(1).replace(",", "")
        self.raw = m.group(0).strip()
        self.scale = SCALE.get((m.group(2) or "").lower(), 1.0)
        self.value = float(digits)
        self.places = len(digits.split(".")[1]) if "." in digits else 0
        self.start, self.end = m.span(1)

    def forms(self):
        yield self.value, self.places
        if self.scale != 1:
            yield self.value * self.scale, self.places

    def supported_by(self, other):
        """The other number, rounded the way this one is printed, gives this one. 5.02 supports 5.0; 5.0 never 5.02."""
        if abs(self.value - other.value) < 1e-9:
            return self.scale == other.scale or 1 in (self.scale, other.scale)
        if self.scale == other.scale:
            return other.places > self.places and abs(other.value - self.value) <= .5 * 10 ** -self.places + 1e-9
        mine, theirs = self.value * self.scale, other.value * other.scale
        return abs(mine - theirs) <= .5 * 10 ** -self.places * self.scale * (1 + 1e-9)


def blank(rx, text):
    return rx.sub(lambda m: " " * len(m.group(0)), text)


def numbers(text, values_only=True):
    t = norm(text)
    return [Number(m) for m in NUM.finditer(blank(NOT_VALUES, t) if values_only else t)]


CLAIM = re.compile(
    r"\b(rose|fell|fall|falls|rise|rises|hedg\w+|crowded|long|short|hawkish|dovish|cut|cuts|hike[sd]?|raised|lowered|record|"
    r"stronger|weaker|higher|lower|bounced?|percentile|above|below|beat|missed|approved|passed|rejected|signed|closed|settled|"
    r"today|tomorrow|yesterday|tonight|due|first|highest|lowest)\b", re.I)
HOUSEKEEPING = re.compile(
    r"^(MACRO TAKEAWAYS|Complete edition|Admin:|Delivery:|green =|Email:|Full edition attached|Full list:|Themes: \d|Fact check:|"
    r"Gemini accuracy|Key data line legend|[-·\s]*$)", re.I)


def claims(lines, where):
    """[{id,text,section,head,where}] for the lines that state something checkable. The footer is the run's own log."""
    out, seen = [], set()
    for text, section, head in lines:
        text = norm(text)
        if re.match(r"(FOOTER|ADMIN FLAGS)\b", section, re.I) or HOUSEKEEPING.match(text):
            continue
        # A heading in capitals (THE LAST 24H IN 60 SECONDS) is a label; one written as a sentence is a claim like any other.
        if (text == norm(section) and not re.search(r"[a-z]", re.sub(r"\[.*?\]|\(.*?\)", "", text))) or (head and text == norm(head) and not numbers(text)):
            continue
        if not numbers(text) and not (CLAIM.search(text) and len(text.split()) >= 5):
            continue
        k = line_id(text, section, head)
        if k not in seen:
            seen.add(k)
            out.append(dict(id=k, text=text, section=norm(section), head=norm(head), where=where))
    return out


# ---------------------------------------------------------------- hard rules

PAIR = {"dollar-yen": "USDJPY", "euro-dollar": "EURUSD", "cable": "GBPUSD"}
PAIR_RX = re.compile(r"\b((?:USD|EUR|GBP|AUD|NZD)/?(?:JPY|USD|CHF|CAD|GBP|KRW|TWD|INR|SGD|CNH|CNY|IDR|PHP|THB|MYR|HKD|AUD|NZD))\b"
                     r"|\b(dollar-yen|euro-dollar|cable)\b", re.I)
WORDNUM = {"one": 1, "two": 2, "three": 3, "six": 6, "nine": 9, "twelve": 12}
TENOR_RX = re.compile(r"\b(\d{1,2}|one|two|three|six|nine|twelve)[- ]?(week|month|year|wk|mo|yr|w|m|y)s?\b", re.I)
VOL_RX = re.compile(r"\b(implied|implieds|IV|vols?|volatility)\b", re.I)
NOT_IMPLIED = re.compile(r"\b(realised|realized|historical|risk reversals?|RR25|skew|butterfl\w+|BF25)\b", re.I)


def tenor_key(m):
    n = WORDNUM.get(m.group(1).lower()) or int(m.group(1))
    unit = m.group(2)[0].upper()
    return "1Y" if (n, unit) == (12, "M") else f"{n}{unit}"


def pack_vols(pack):
    """{pair: {tenor: vol}} from the market pack's DTCC table: straddles and near-the-money prints, pooled when thin."""
    out = {}
    for line in pack.split("\n"):
        m = re.match(r"([A-Z]{6})(?:/([A-Z]{3}))?(?: \[5d\])? \|.*?\| ATM ([^|]+)", line)
        if m:
            row = {t: float(v) for t, v in re.findall(r"(\d+[WMY]) (\d+(?:\.\d+)?)", m.group(3))}
            out[m.group(1)] = row
            if m.group(2):
                out[m.group(1)[:3] + m.group(2)] = row
    return out


def pair_of(m):
    return PAIR.get(m.group(0).lower()) or m.group(1).replace("/", "").upper()


def rule_vol(c, vols):
    """An FX implied vol must sit within 15% of the market pack's pooled value for the same pair and tenor."""
    problems = []
    cells = c["head"] and " | " in c["text"]
    context = c["text"] + (" " + c["head"] if cells else "")
    if not VOL_RX.search(context) or not PAIR_RX.search(c["text"]):
        return problems
    pair = None
    for clause in re.split(r"(?<=[.;!?]) ", c["text"]):
        named = PAIR_RX.search(clause)
        pair = pair_of(named) if named else pair
        if not pair or not (cells or VOL_RX.search(clause) or re.search(r"second source|other source|against|versus|vs", clause)):
            continue
        plain = blank(re.compile(r"\d+(?:\.\d+)?(?:st|nd|rd|th)\b|\d+(?:\.\d+)? percentile|\d+(?:\.\d+)? times|\(\d+\)"
                                 r"|[-+]\d+(?:\.\d+)?|(?:lowest|highest) of \d[\d,]*|n ?= ?\d+|\d+ (?:prints|readings|cases)", re.I), clause)
        tenors = [(m.start(), m.end(), tenor_key(m)) for m in TENOR_RX.finditer(plain)]
        if not tenors:
            continue
        for number in numbers(plain):
            v = number.value
            # A vol is printed with a % sign or a decimal, and between 1 and 60. Strikes, ratios and spot levels are not vols.
            after = plain[number.end:number.end + 14]
            if (not 1 <= v <= 60 or number.places > 2 or not (after[:1] == "%" or number.places) or number.raw[0] in "$€£¥"
                    or re.match(r"/|\s?x\b|%?\s?(?:→|->|on\b|\(model|of (?:width|the time))", after)):
                continue
            before = [t for t in tenors if t[1] <= number.start]
            if before:
                # "one-year implied vol is cheap at 4.94", "1Y 4.94%", "one-year shows 4.94%"; not "2-week vol gives 20%" (a probability)
                tenor = before[-1]
                gap = plain[tenor[1]:number.start]
                if len(gap) > 45 or re.search(r"\d|·|gives|odds|chance|probab", gap) or not (VOL_RX.search(gap) or "ATM" in gap or len(gap) <= 12):
                    continue
            else:
                tenor = tenors[0]
                gap = plain[number.end:tenor[0]]
                if not re.fullmatch(r"%?\s*(?:for |in |the )*", gap) or not VOL_RX.search(plain[tenor[1]:tenor[1] + 20]):
                    continue
            if NOT_IMPLIED.search(gap):
                continue
            ref = vols.get(pair, {}).get(tenor[2])
            if ref is None:
                problems.append(f"R-VOL {pair} {tenor[2]} {v:g}: the market pack has no {pair} {tenor[2]} vol to confirm it; take the number out")
            elif abs(v / ref - 1) > .15:
                problems.append(f"R-VOL {pair} {tenor[2]} {v:g} but the market pack's pooled vol is {ref:g}; quote the pack's number only")
    return problems


BOND = re.compile(r"\b(yields?|bonds?|bunds?|duration|treasur\w+|gilts?|JGBs?|(?:US|DE|UK|JP|FR|IT)\d+Y)\b", re.I)
STOCK = re.compile(r"\b(stocks?|equit\w+|S&P|SPX|SX5E|Stoxx|Nasdaq|NDX|DAX|KOSPI|shares)\b", re.I)
HEDGE = re.compile(r"\b(hedg\w+|cushion\w*|offset\w*|protect\w*)\b", re.I)
NEG = re.compile(r"\b(not|no longer|never|stop(?:s|ped)?|ceas\w+|fail(?:s|ed)?|lose[s]?|lost|without|cannot|can't|don't|doesn't|neither|no)\b[^.;:]{0,30}$", re.I)
TOGETHER = re.compile(r"\b(together|same direction|rise with|rising with|rose with|fall with|falling with|with stocks|with equities)\b", re.I)
SHIFT = re.compile(r"([-+]\d?\.\d+)[^-+\d]{0,40}(?:→|->|\bto\b|\bnow\b|;)[^-+\d]{0,20}([-+]\d?\.\d+)")
FROM = re.compile(r"([-+]\d?\.\d+)\s*,?\s*(?:up |down )?from ([-+]\d?\.\d+)")


def rule_hedge(c):
    """Yields up with stocks (+) means bonds gain when stocks fall: bonds hedge. The opposite sign means they do not."""
    t = c["text"]
    rho = FROM.search(t)
    now = float(rho.group(1)) if rho else None
    if now is None and SHIFT.search(t):
        now = float(SHIFT.search(t).group(2))
    if not (re.search(r"\byields?\b|\b(?:US|DE|UK|JP|FR|IT)\d+Y\b", t, re.I) and BOND.search(t) and STOCK.search(t) and HEDGE.search(t)):
        return []
    sign = (1 if now > 0 else -1) if now else (1 if TOGETHER.search(t) else 0)
    if not sign:
        return []
    for m in HEDGE.finditer(t):
        clause = re.split(r"[.;:|]", t[:m.start()])[-1]
        # "Brent long hedges equity risk" is about oil, not bonds.
        if not re.search(r"\b(bonds?|duration|bunds?|treasur\w+|they|gilts?)\b", clause, re.I):
            continue
        negated = bool(NEG.search(t[:m.start()]))
        if (sign > 0) == negated:
            return ["R-HEDGE the correlation is with a YIELD: " + (
                "positive means bonds gain when stocks fall, so bonds DO hedge" if sign > 0 else
                "negative means bonds fall with stocks, so bonds do NOT hedge") + "; the line says the opposite"]
    return []


CASES = re.compile(r"\b(?:n ?= ?|)(\d{1,2}) (?:past |prior |earlier )?(?:cases|instances|episodes|occurrences|events|times)\b|\bn ?= ?(\d{1,2})\b", re.I)


def rule_small_n(c):
    """12% of eight cases is one bounce, not none: a rate on 12 cases or fewer is printed as a count."""
    for m in CASES.finditer(c["text"]):
        n = int(m.group(1) or m.group(2))
        near = c["text"][max(0, m.start() - 110):m.end() + 60]
        rate = re.search(r"\b(\d{1,3})(?:\.\d+)?%", near)
        if not 2 <= n <= 12 or not rate or not re.search(r"bounc|revers|hit|rose|fell|worked|won|%\s*(?:of the time|vs|in )|up in|base rate|against", near, re.I):
            continue
        k = re.search(r"\b(\d{1,2}|none|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) (?:of|in|out of) (?:the |its )?(?:last |past )?"
                      r"(?:" + str(n) + r"|" + "|".join(w for w, v in COUNTS.items() if v == n) + r")\b", c["text"], re.I)
        if not k:
            return [f"R-SMALLN a percentage on {n} cases: say how many of the {n} (k of {n}), and that the sample is thin"]
    return []


COUNTS = dict(none=0, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12)
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DAY_DATE = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?:s|nes|rs|ur)?(?:day)?,? (?:the )?(\d{1,2}) (" + MONTH + r")(?: (20\d\d))?\b")
DATE = re.compile(r"\b(\d{1,2}) (" + MONTH + r")(?: (20\d\d))?\b")


def near_date(day, month, year, today):
    """The named day in the year that puts it nearest to the edition."""
    options = []
    for y in ([int(year)] if year else [today.year - 1, today.year, today.year + 1]):
        try:
            options.append(dt.date(y, MONTHS.index(month[:3].lower()) + 1, int(day)))
        except ValueError:
            pass
    return min(options, key=lambda d: abs((d - today).days)) if options else None


def rule_date(c, today):
    out = []
    for m in DAY_DATE.finditer(c["text"]):
        d = near_date(m.group(2), m.group(3), m.group(4), today)
        if d is None or DAYS[d.weekday()] != m.group(1).lower():
            out.append(f"R-DATE '{m.group(0)}' " + ("is not a date" if d is None else f"is a {d:%A}"))
    return out


def pack_last_trades(pack):
    m = re.search(r"\n## B\..*?(?=\n## |\Z)", pack, re.S)
    return [float(v.replace(",", "")) for v in re.findall(r"^[^|\n]+\| [A-Z0-9]+\.[A-Z]+ \| ([\d,.]+)", m.group(0), re.M)] if m else []


def positioning_rows(text):
    """{(contract word, group)): percentile} from the scanner's CFTC table."""
    out = {}
    for m in re.finditer(r"^([^|\n(]+) \((lev funds|asset mgrs|managed money)\) \| \d{4}-\d\d-\d\d \| [^|]+\| [^|]+\| (\d+) \|", text, re.M):
        out[(m.group(1).strip().split()[0].lower(), m.group(2))] = int(m.group(3))
    return out


GROUP = {"lev funds": r"lev(?:eraged)?\.? funds|hedge funds", "asset mgrs": r"asset managers?", "managed money": r"managed money"}


def flags(c, today, last_trades, positions):
    """Not failures: lines that must be read by a checker even in the full file."""
    t, out = c["text"], []
    if re.search(r"\bsettle[sd]?\b|\bsettlement\b", t, re.I) and any(
            abs(n.value - v) < 1e-9 for n in numbers(t) for v in last_trades):
        out.append("SETTLE: this is the pack's last trade, not the exchange settlement; find the settlement or say 'last traded'")
    if re.search(r"\b(today|tonight|this morning|just now|right now)\b", t, re.I):
        old = [m.group(0) for m in DATE.finditer(t) if (d := near_date(*m.groups(), today)) and 2 <= (today - d).days <= 200]
        if old:
            out.append("STALE: says today or now and cites " + ", ".join(old[:3]))
    for (word, group), pct in positions.items():
        name = r"\b(?:euro|EUR)\b" if word == "eur" else rf"\b{re.escape(word)}"
        for m in re.finditer(name + r"[^.;|]{0,40}?\b(\d{1,3})(?:st|nd|rd|th) percentile", t, re.I):
            if re.search(GROUP[group], t, re.I) and abs(int(m.group(1)) - pct) > 1:
                out.append(f"POSITIONING: {word} {group} prints {m.group(1)}, the scanner's CFTC table says {pct}")
    if re.search(r"\b(hedg\w+|cushion\w*)\b", t, re.I) and BOND.search(t) and STOCK.search(t):
        out.append("HEDGE: check the sign (a yield moves against its bond)")
    if VOL_RX.search(t) and PAIR_RX.search(t):
        out.append("VOL: FX implied vol comes from the market pack table only")
    return out


def hard(c, ctx):
    out = rule_vol(c, ctx["vols"]) + rule_hedge(c) + rule_date(c, ctx["today"])
    small = rule_small_n(c)
    return out + (small if c["where"] == "body" else []), ([] if c["where"] == "body" else small)


def inconsistent(all_claims):
    """The same thing closed or settled at two different prices in one edition."""
    seen = {}
    rx = re.compile(r"\b(Brent|WTI|Gold|Silver|Copper|EURUSD|USDJPY|USDKRW|USDCNH|USDINR|USDIDR|USDMYR|DXY|VIX|KOSPI|HSCEI|Nikkei|S&P 500)\b"
                    r"(?:(?!\b(?:Brent|WTI|Gold|Silver|and|while|with)\b)[^.;|]){0,40}?\b(settled|closed)(?: \w+){0,2} (?:at|near) \$?([\d,]+(?:\.\d+)?)", re.I)
    for c in all_claims:
        for m in rx.finditer(c["text"]):
            value = m.group(3).replace(",", "").rstrip(".")
            if value:
                seen.setdefault((m.group(1).lower(), m.group(2).lower()), {}).setdefault(float(value), []).append(c)
    out = {}
    for (asset, verb), values in seen.items():
        lo, hi = min(values), max(values)
        if hi / lo - 1 > .0005:
            note = f"TWO PRICES: {asset} {verb} at " + " and ".join(f"{v:g}" for v in sorted(values))
            for group in values.values():
                for c in group:
                    out.setdefault(c["id"], []).append(note)
    return out


# ---------------------------------------------------------------- tracing to the inputs

STOP = set("the a an and or of to in on at for by with from is are was were be as its it this that than then not no but if so we our "
           "you their his her he she they after before over under about up down near into out now more less most least per cent".split())


# One asset, several names: the edition writes "Nikkei", the pack "N225".
ALIAS = {"n225": "nikkei", "spx": "s&p", "ndx": "nasdaq", "sx5e": "stoxx", "eur": "euro", "jpy": "yen", "krw": "won", "tsy": "treasury",
         "treasuries": "treasury", "hh": "henry", "henryhub": "henry", "cny": "yuan", "cnh": "yuan", "inr": "rupee", "myr": "ringgit",
         "idr": "rupiah", "php": "peso", "thb": "baht", "twd": "taiwan", "gbp": "sterling", "chf": "franc"}
ASSETS = set(ALIAS.values()) | set("brent wti gold silver copper kospi taiex hsi hscei nifty dxy vix move ttf dax asx sti csi ibov mexbol sofr".split())


def words(text):
    return {ALIAS.get(w.lower(), w.lower()) for w in re.findall(r"[A-Za-z][A-Za-z&]{2,}|N225|SX5E|S&P", text)} - STOP


def overlap(a, b):
    """Shared words; a named asset counts twice, because a price row holds little but the asset's name."""
    return sum(2 if w in ASSETS or re.fullmatch(r"(?:usd|eur|gbp|aud|nzd)[a-z]{3}", w) else 1 for w in a & b)


class Corpus:
    def __init__(self, dirs, exclude=()):
        self.lines, self.index, self.files, self.texts = [], {}, 0, []
        skip = {os.path.realpath(x) for x in exclude}
        for path in source_files(dirs):
            if os.path.realpath(path) in skip:
                continue
            self.files += 1
            raw = read(path)
            text = "\n".join(l for l, _, _ in lines_of(raw)) if re.search(r"\.html?$", path) or raw.lstrip()[:200].lower().startswith(("<!doctype", "<html")) else raw
            self.texts.append(squash(text))
            for ln in text.split("\n"):
                # A feed that arrives as one long line is cut into sentences, so a shared word means something.
                for part in ([ln] if len(ln) < 600 else re.split(r"(?<=[.;!?])\s+|\\n", ln)):
                    ns = numbers(part, values_only=False) if part.strip() else []
                    if ns:
                        k = len(self.lines)
                        self.lines.append((path, norm(part)[:700]))
                        for n in ns:
                            for value, _ in n.forms():
                                self.index.setdefault(round(value, 6), []).append((k, n))
        self.keys = sorted(self.index)

    def verbatim(self, text):
        want = squash(re.sub(r"^\d{1,3}\. ", "", text)).strip()
        return len(want) >= 25 and any(want in t for t in self.texts)

    def find(self, number, want, limit=3):
        """Lines holding this number (or one that rounds to it) and at least one word of the claim, best first."""
        hits = {}
        for value, places in number.forms():
            slack = .5 * 10 ** -places * (number.scale if value != number.value else 1) + 1e-9
            a, b = bisect.bisect_left(self.keys, value - slack), bisect.bisect_right(self.keys, value + slack)
            for key in self.keys[a:min(b, a + 4000)]:
                for k, other in self.index[key][:400]:
                    if k not in hits and number.supported_by(other):
                        hits[k] = overlap(want, words(self.lines[k][1]))
        best = sorted((k for k, s in hits.items() if s), key=lambda k: -hits[k])[:limit]
        return [(hits[k],) + self.lines[k] for k in best]


# Earlier editions, layout templates, the spec and the rules are never evidence for a number, wherever they are saved.
NOT_SOURCE = re.compile(r"template|macro_takeaways|previous_edition|prev_edition|mt_spec|(?:^|_)rules?(?:_|\.)|opus_mt_|completeness", re.I)


def source_files(dirs):
    out = []
    for d in dirs:
        found = [d] if os.path.isfile(d) else [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs]
        out += [p for p in sorted(found) if re.search(r"\.(txt|md|csv|tsv|json|html?|xml)$", p, re.I) and not NOT_SOURCE.search(os.path.basename(p)) and os.path.getsize(p) <= MAX_FILE]
    return out


def trace(c, corpus):
    """(numbers with no source line, [candidates]). Two shared words are needed: one alone is often a coincidence."""
    want, missing, cands = words(c["text"] + " " + c["head"]), [], []
    for n in numbers(c["text"]):
        found = corpus.find(n, want)
        if not found or found[0][0] < min(2, len(want)):
            missing.append(n.raw)
        cands += [(n.raw,) + f for f in found[:1]]
    return missing, cands


# ---------------------------------------------------------------- verdicts

def tsv(pattern, width):
    for path in sorted(glob.glob(pattern)):
        for i, row in enumerate(read(path).split("\n"), 1):
            if row.strip() and not row.startswith("#"):
                cells = [x.strip() for x in row.split("\t")]
                if cells[0].lower() in ("id", "asset", "input file"):
                    continue
                yield f"{os.path.basename(path)}:{i}", (cells + [""] * width)[:width]


OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}


def arithmetic(node, used):
    if isinstance(node, ast.Expression):
        return arithmetic(node.body, used)
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](arithmetic(node.left, used), arithmetic(node.right, used))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -arithmetic(node.operand, used)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        used.append(float(node.value))
        return float(node.value)
    raise ValueError("only + - * / and numbers")


def calc_results(note, quoted):
    """Results of the note's sums, each recomputed here; its inputs must be in the quotes (100, 1000, 2 and the like are free)."""
    good, problems = [], []
    for m in re.finditer(r"calc:\s*([-+*/().\d\s]+?)\s*=\s*([-+]?\d[\d,]*(?:\.\d+)?)", note):
        try:
            used = []
            value = arithmetic(ast.parse(m.group(1).strip(), mode="eval"), used)
            result = numbers(m.group(2).lstrip("+-"), values_only=False)[0]
        except (ValueError, SyntaxError, ZeroDivisionError, IndexError, RecursionError) as e:
            problems.append(f"sum not readable: {m.group(0)[:60]} ({e})")
            continue
        loose = [u for u in used if u not in (1, 2, 10, 12, 100, 250, 252, 365, 1000, 10000) and not any(abs(q.value - u) < 1e-9 for q in quoted)]
        if loose:
            problems.append(f"sum uses {loose[0]:g}, which is in no quote")
        elif abs(abs(value) - result.value) > .5 * 10 ** -result.places + 1e-9:
            problems.append(f"sum is wrong: {m.group(1).strip()} is {value:g}, not {m.group(2)}")
        else:
            good.append(result)
    return good, problems


class Sources:
    def __init__(self, roots):
        self.roots, self.cache = [os.path.realpath(r) for r in roots], {}

    def text(self, path):
        real = os.path.realpath(path)
        if NOT_SOURCE.search(os.path.basename(real)) or not any(real == r or real.startswith(r + os.sep) for r in self.roots) or not os.path.isfile(real):
            return None
        if real not in self.cache:
            raw = read(real)
            page = re.search(r"\.html?$", real) or raw.lstrip()[:200].lower().startswith(("<!doctype", "<html"))
            self.cache[real] = squash("\n".join(l for l, _, _ in lines_of(raw)) if page else raw)
        return self.cache[real]


def squash(text):
    return re.sub(r"[\s*_\\|]+", " ", norm(text)).lower()


def judge(c, row, sources, own):
    """Problems with one number verdict on a line that is still in the edition."""
    where, (_, verdict, source, quote, note) = row
    verdict = verdict.upper()
    if verdict in ("FIX", "REMOVE"):
        return [f"{verdict} asked for but the line is unchanged ({where}: {note[:120]})"]
    if verdict == "UNVERIFIED":
        if c["where"] == "body":
            return ["UNVERIFIED line in the email body: verify it or take it out"]
        return [] if "[unverified]" in c["text"].lower() else ["UNVERIFIED but the line does not say [unverified]"]
    if verdict not in ("OK", "OWN"):
        return [f"verdict '{verdict}' is not one of OK, OWN, FIX, REMOVE, UNVERIFIED ({where})"]
    pool = own if verdict == "OWN" else sources
    if verdict == "OWN" and re.search(r"\.html?$", source, re.I):
        return ["OWN quoted from an HTML draft: quote the card or numbers file"]
    problems, quotes = [], [q for q in quote.split(" || ") if q.strip()]
    if len(quote) < 8:
        return [f"no quote ({where})"]
    paths = [p.strip() for p in source.split(" || ") if p.strip()]
    texts = [pool.text(p) for p in paths]
    if not paths or any(t is None for t in texts):
        return [f"source file not found among the {'own' if verdict == 'OWN' else 'saved input'} files: {source[:120]} ({where})"]
    for q in quotes:
        if not any(squash(q).strip() in t for t in texts):
            problems.append(f"quote is not in the source file: \"{q[:90]}\" ({where})")
    if any(f.startswith("SETTLE") for f in c.get("flags", [])) and re.search(r"market_pack|bundle|closes", source):
        problems.append("a settlement cannot be sourced from the market pack, bundle or closes file")
    if verdict == "OK" and c["where"] == "body" and all("input_bundle" in p for p in paths) and not note.lower().startswith("only source:"):
        problems.append("a line in the email body rests on our own bundle alone: quote the original or a second source, or start the note "
                        "with 'only source:' and say why there is no other")
    quoted = [n for q in quotes for n in numbers(q, values_only=False)]
    sums, bad = calc_results(note, quoted)
    problems += bad
    lost = [n.raw for n in numbers(c["text"]) if not any(n.supported_by(q) for q in quoted + sums)]
    if lost:
        problems.append("numbers not in the quote or a sum: " + ", ".join(lost[:6]) + f" ({where})")
    return problems


# ---------------------------------------------------------------- commands

def load(a):
    body, full = claims(lines_of(read(a.body)), "body") if a.body else [], claims(lines_of(read(a.full)), "full")
    have = {c["id"] for c in body}
    everything = body + [c for c in full if c["id"] not in have]
    pack = read(a.pack)
    ctx = dict(vols=pack_vols(pack), today=dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date())
    if not ctx["vols"]:
        print("WARNING: no DTCC vol table in the market pack: every FX implied vol in the edition will fail")
    positions = positioning_rows(read(a.positioning)) if a.positioning else {}
    trades, two = pack_last_trades(pack), inconsistent(everything)
    for c in everything:
        c["hard"], extra = hard(c, ctx)
        c["flags"] = flags(c, ctx["today"], trades, positions) + extra + two.get(c["id"], [])
    roots = list(a.inputs) + [os.path.join(a.out, "src")]
    corpus = Corpus([r for r in roots if os.path.exists(r)], exclude=[x for x in (a.body, a.full) if x])
    for c in everything:
        c["missing"], c["cands"] = trace(c, corpus)
        # A matching number and a few shared words are a lead, never proof (Codex, PR #864): the figure may belong to another
        # metric or month. Only a full-file line outside a table, copied word for word from an input goes without a reader.
        c["need"] = c["where"] == "body" or bool(c["flags"] or c["hard"]) or bool(c["head"]) or not corpus.verbatim(c["text"])
        c["need_logic"] = c["where"] == "body" or bool(c["flags"] or c["hard"])
    return everything, corpus, roots


def verdicts(out, kind, width):
    """The last verdict on an id wins, except that nobody overrules a FIX on the unchanged line."""
    rows = {}
    for where, cells in tsv(os.path.join(out, kind + "_*.tsv"), width):
        old = rows.get(cells[0])
        if old and old[1][1].upper() in ("FIX", "REMOVE"):
            continue
        rows[cells[0]] = (where, cells)
    return rows


def card(c):
    out = [f"### {c['id']} [{c['where']}] {c['section'][:60]}", c["text"]]
    if c["head"] and c["head"] != c["text"]:
        out.append(f"  columns: {c['head'][:200]}")
    out += [f"  FAILS: {h}" for h in c["hard"]] + [f"  LOOK: {f}" for f in c["flags"]]
    if c["missing"]:
        out.append("  NOT FOUND IN ANY INPUT: " + ", ".join(c["missing"][:12]))
    seen = set()
    for raw, _, path, line in c["cands"]:
        if (path, line) not in seen and len(seen) < 4:
            seen.add((path, line))
            out.append(f"  maybe {raw}: {path} :: {line[:260]}")
    return "\n".join(out) + "\n"


def prep(a):
    everything, corpus, _ = load(a)
    os.makedirs(os.path.join(a.out, "src"), exist_ok=True)
    done, logic = verdicts(a.out, "verdict", 5), verdicts(a.out, "logic", 3)
    todo = [c for c in everything if c["need"] and c["id"] not in done]
    for old in glob.glob(os.path.join(a.out, "check_*.md")):
        os.remove(old)
    # Neighbouring lines stay together: they usually share a source.
    share = max(1, -(-len(todo) // a.numbers))
    for k in range(0, len(todo), share):
        with open(os.path.join(a.out, f"check_numbers_{k // share + 1}.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(card(c) for c in todo[k:k + share]))
    think = [c for c in everything if c["need_logic"] and c["id"] not in logic]
    with open(os.path.join(a.out, "check_logic.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(card(c) for c in think))
    with open(os.path.join(a.out, "live_assets.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(live_needed(everything))) + "\n")
    fails = [(c, h) for c in everything for h in c["hard"]]
    with open(os.path.join(a.out, "rules.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(f"{c['id']} [{c['where']}] {h} :: {c['text'][:300]}" for c, h in fails) + "\n")
    n = sum(len(numbers(c["text"])) for c in everything)
    print(f"{len(everything)} claim lines, {n} numbers ({sum(c['where'] == 'body' for c in everything)} lines in the email). "
          f"Inputs read: {corpus.files} files. To check: {len(todo)} lines for numbers, {len(think)} for logic, "
          f"{sum(not c['need'] for c in everything)} full-file lines are word for word in an input and need no checker.")
    print(f"Hard rule failures now: {len(fails)}" + "".join(f"\n  {c['id']} [{c['where']}] {h}" for c, h in fails))
    return 0


def gate(a):
    everything, corpus, roots = load(a)
    own = Sources([a.own or os.path.join(os.path.dirname(os.path.abspath(a.out)), "out")])
    sources = Sources(roots)
    done, logic = verdicts(a.out, "verdict", 5), verdicts(a.out, "logic", 3)
    problems, unverified = [], 0
    for c in everything:
        tag = f"{c['id']} [{c['where']}] {c['text'][:110]}"
        problems += [f"{h} :: {tag}" for h in c["hard"]]
        if c["id"] in done:
            row = done[c["id"]]
            problems += [f"{p} :: {tag}" for p in judge(c, row, sources, own)]
            unverified += row[1][1].upper() == "UNVERIFIED"
        elif c["need"]:
            problems.append("NOT CHECKED (new, edited or skipped line) :: " + tag)
        if c["need_logic"]:
            where, cells = logic.get(c["id"], ("", ["", "", ""]))
            if cells[1].upper() != "OK":
                problems.append((f"LOGIC FIX not applied: {cells[2][:120]}" if cells[1] else "LOGIC NOT CHECKED") + " :: " + tag)
            elif len(cells[2]) < 8:
                problems.append("LOGIC OK without a reason :: " + tag)
    problems += coverage(a.out, a.inputs) + live(a.out, everything)
    fixed = {k: v[1][1].upper() for k, v in done.items() if v[1][1].upper() in ("FIX", "REMOVE")}
    fixed.update({k: "FIX" for k, v in logic.items() if v[1][1].upper() == "FIX"})
    n = sum(len(numbers(c["text"])) for c in everything)
    checked = sum(c["id"] in done for c in everything)
    tally = (f"{len(everything)} lines, {n} numbers; {checked} lines checked by a separate reader against a saved source, "
             f"{len(everything) - checked} word for word in an input; {sum(v == 'FIX' for v in fixed.values())} corrected, "
             f"{sum(v == 'REMOVE' for v in fixed.values())} removed, {unverified} marked unverified in the full file")
    if problems:
        print(f"FACT CHECK: FAIL ({len(problems)} problems; {tally})")
        for p in problems:
            print("- " + p)
        return 2
    print(f"FACT CHECK: PASS ({tally})")
    return 0


def coverage(out, inputs):
    """Every input file was read for news, and each important item is in the edition or left out for a stated reason."""
    rows = list(tsv(os.path.join(out, "coverage.tsv"), 4))
    if not rows:
        return ["COVERAGE: coverage.tsv is missing or empty"]
    problems = []
    for where, (_, item, status, reason) in rows:
        if status.upper() not in ("IN", "ADDED", "LEFT OUT"):
            problems.append(f"COVERAGE: '{status or 'no status'}' for {item[:90]} ({where})")
        elif not reason:
            problems.append(f"COVERAGE: no line id or reason for {item[:90]} ({where})")
    named = {os.path.basename(cells[0]) for _, cells in rows}
    unread = [os.path.basename(p) for p in source_files(inputs) if os.path.basename(p) not in named]
    if unread:
        problems.append(f"COVERAGE: {len(unread)} input files have no row (write one row with 'nothing new' as the reason if so): " + ", ".join(unread[:25]))
    return problems


MARKETS = [(key, re.compile(rx, re.I)) for key, rx in {
    "Brent": r"\bbrent\b", "WTI": r"\bWTI\b", "Gold": r"\bgold\b", "Silver": r"\bsilver\b", "Copper": r"\bcopper\b",
    "S&P 500": r"\bS&P(?: 500)?\b|\bSPX\b", "Nasdaq 100": r"\bnasdaq\b|\bNDX\b", "Euro Stoxx 50": r"\bstoxx\b|\bSX5E\b",
    "Nikkei": r"\bnikkei\b|\bN225\b", "KOSPI": r"\bkospi\b", "Hang Seng": r"\bhang seng\b|\bHSI\b", "VIX": r"\bVIX\b",
    "DXY": r"\bDXY\b|\bdollar index\b", "Bitcoin": r"\bbitcoin\b|\bBTC\b"}.items()]
TEN_YEAR = re.compile(r"\b(US|DE|UK|JP|German|Bund|Gilt|JGB|Treasury|Japan(?:ese)?)[ -]?(2|5|10|30)(?:Y|[ -]years?)\b", re.I)
ISSUER = {"german": "DE", "bund": "DE", "gilt": "UK", "jgb": "JP", "japan": "JP", "japanese": "JP", "treasury": "US"}


def assets_in(text):
    """The markets a line names, under one name each: 'dollar-yen' and 'USD/JPY' are both USDJPY."""
    found = {(PAIR.get((m[1] or "").lower()) or m[0].replace("/", "").upper()) for m in PAIR_RX.findall(text)}
    found |= {key for key, rx in MARKETS if rx.search(text)}
    return found | {ISSUER.get(who.lower(), who.upper()) + n + "Y" for who, n in TEN_YEAR.findall(text)}


def live_needed(everything):
    return {x for c in everything if c["where"] == "body" and numbers(c["text"]) for x in assets_in(c["text"])}


def live(out, everything):
    rows = list(tsv(os.path.join(out, "live.tsv"), 6))
    names = {x for _, cells in rows for x in (assets_in(cells[0]) or {norm(cells[0]).lower()})}
    problems, now = [], dt.datetime.now(dt.timezone.utc)
    if len(names) < 8:
        problems.append(f"LIVE PRICES: {len(names)} different assets in live.tsv, at least 8 (every open or new trade, and the front page's levels)")
    missing = live_needed(everything) - names
    if missing:
        problems.append("LIVE PRICES: no row for " + ", ".join(sorted(missing)) + ", named beside a number in the email")
    for where, (asset, printed, current, stamp, _, note) in rows:
        try:
            t = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            latest = float(current.replace(",", ""))
            was = None if printed == "-" else float(printed.replace(",", ""))
            age = (now - t).total_seconds() / 60
        except (ValueError, TypeError):
            problems.append(f"LIVE PRICES: {asset}: prices or time not readable ({where})")
            continue
        if not -2 <= age <= LIVE_MAX_MIN:
            problems.append(f"LIVE PRICES: {asset} quote is {age:.0f} minutes old, at most {LIVE_MAX_MIN} ({where})")
        # A known market is compared only with the lines that name it: another asset's number proves nothing.
        mine = assets_in(asset)
        about = [c for c in everything if not mine or mine & assets_in(" ".join((c["section"], c["head"], c["text"])))]
        values = {n.value for c in about for n in numbers(c["text"])}
        if was is None:
            near = sorted({n.value for c in about if c["where"] == "body" for n in numbers(c["text"])
                           if latest and abs(n.value - latest) <= .02 * abs(latest)})
            if near:
                problems.append(f"LIVE PRICES: {asset} is marked as having no printed level, but the email prints {near[0]:g} beside it ({where})")
            continue
        if was not in values:
            problems.append(f"LIVE PRICES: {asset} {printed} is not printed in the edition: record the price the edition prints now ({where})")
        if abs(latest - was) > LIVE_MAX_MOVE * abs(was) and not re.match(r"still true: \S.{7,}", note, re.I):
            problems.append(f"LIVE PRICES: {asset} is printed at {printed} and trades at {current}: correct the line, or note 'still true: <why>' ({where})")
    return problems


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("prep", "gate"))
    p.add_argument("--body", help="the email; prep may leave it out while the front page is still being written")
    for name in ("--full", "--pack", "--out"):
        p.add_argument(name, required=True)
    p.add_argument("--inputs", nargs="+", required=True)
    p.add_argument("--positioning")
    p.add_argument("--own")
    p.add_argument("--date")
    p.add_argument("--numbers", type=int, default=10)
    a = p.parse_args()
    if a.command == "gate" and not a.body:
        p.error("gate needs --body")
    try:
        return prep(a) if a.command == "prep" else gate(a)
    except OSError as e:
        print(f"FACT CHECK: could not read an input: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
