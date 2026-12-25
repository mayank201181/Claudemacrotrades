"""Public final manufacturing PMI releases, one observation per economy-month.

Only the dated stories in macro_documents.csv participate. The article metadata
register has no survey levels. The earlier issue wins over a dated recap.
"""
from __future__ import annotations

import calendar
import re
from collections import defaultdict

import pandas as pd


CODES = {"JPN": "Japan", "KOR": "South Korea", "GBR": "UK", "EMU": "Eurozone",
         "DEU": "Germany", "FRA": "France", "IND": "India", "NLD": "Netherlands",
         "ITA": "Italy", "ESP": "Spain"}
EURO = {
    "DEU": ("Germany", "Germania", "Deutschland", "Allemagne", "Alemania"),
    "FRA": ("France", "Francia", "Frankreich"),
    "IRL": ("Ireland", "Irlanda", "Irland", "Irlande"),
    "ITA": ("Italy", "Italia", "Italien", "Italie"),
    "NLD": ("Netherlands", "Paesi Bassi", "Niederlande", "Pays-Bas", "Países Bajos"),
    "ESP": ("Spain", "Spagna", "Spanien", "Espagne", "España"),
}
NAMES = [calendar.month_name[1:],
         "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(),
         "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),
         "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
         "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()]
MONTHS = {name.lower(): i for lang in NAMES for i, name in enumerate(lang, 1)}


def taiwan(docs, panel, current, capture):
    calendar_dates = {}
    for row in docs[docs.file.str.startswith("ci_dates")].itertuples():
        t = capture(row)
        for y, m, d, refy, refm in re.findall(r"(\d{3})-(\d\d)-(\d\d) (\d{4})年(\d+)月", t):
            ref = pd.Period(year=int(refy), month=int(refm), freq="M")
            stamp = pd.Timestamp(year=int(y)+1911, month=int(m), day=int(d))
            calendar_dates[ref] = stamp
    # The archived pagination rolls while crawls are taken. Also check
    # the English calendar where the local-language capture skipped a row.
    for row in docs[docs.file.str.startswith("ci_en")].itertuples():
        for stamp, month in re.findall(r"(\d{4}-\d\d-\d\d) (\w+ \d{4}) Taiwan PMI", capture(row)):
            calendar_dates.setdefault(pd.Period(month, freq="M"), pd.Timestamp(stamp))

    rows = {}
    for row in docs[docs.file.str.match(r"c(?:c|i|nc|tx)\d{6}\.txt")].itertuples():
        ref = pd.Period(row.file[-10:-4], freq="M")
        stamp = max(calendar_dates[ref], ref.end_time.normalize())
        t = capture(row)
        if row.published and row.file.startswith("ctx"):
            stamp = max(stamp, pd.Timestamp(row.published))
        assert stamp < (ref+2).start_time
        if row.file.startswith("ctx"):
            match = re.search(r"(?:至|指數為|PMI|PMI registered) ?(\d{2}\.\d) *(?:%|percent)", t)
            assert match, row.file
        else:
            match = re.search(r"PMI at (\d+\.?\d*)%", t)
            assert any(ref.strftime(fmt).lower() in t.lower() for fmt in ("%B %Y", "%b %Y")), row.file
        value = float(match[1])
        if ref in rows:
            assert rows[ref][0] == value, row.file
        rows[ref] = value, stamp, row.source
    x = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    assert x.index.equals(pd.period_range(x.index.min(), x.index.max(), freq="M"))
    dated = panel("PMI", "TWN", x[0], x[1], x[2], "CIER issue and NDC calendar", "first")
    prefix = current[current.date < dated.date.min()]
    return pd.concat([prefix, dated], ignore_index=True)


def normalize(t):
    return " ".join(t.replace("®", "").replace("™", "").replace("*", "")
                    .replace("PMl", "PMI").replace("Novemeber", "November").split())


def headline(t, ref):
    # Explicit headline first. Check the grammar of current/previous month
    # comparisons, including “below the neutral level of 50.0 in ...”.
    q = t[:2900]
    m = re.search(r"(?:Manufacturing PMI(?: Index)? at|headline PMI (?:at|posted|stood at)|"
                  r"PMI (?:posted|registered|rose to|fell to)) (\d{2}\.\d)", q, re.I)
    if m:
        return float(m[1])
    m = re.search(r"\b(\d{2}\.\d) (?:in|during|for) " + ref.strftime("%B"), q, re.I)
    if m and (m[1] != "50.0" or "high of " in q[m.start()-11:m.start()] or
              "posted " in q[m.start()-11:m.start()] or
              "up from" in q[m.end():m.end()+15]):
        return float(m[1])
    m = re.search(r"(?:(?<!compared )to(?: a level of)?|reaching) (\d{2}\.\d)", q, re.I)
    if m:
        return float(m[1])
    prev = (ref-1).strftime("%B")
    nums = [m for m in re.finditer(r"\b(\d{2}\.\d)\b", q) if m[1] != "50.0"]
    for m in nums:
        before, after = q[m.start()-78:m.start()], q[m.end():m.end()+82]
        if re.search(r"(?:from|" + prev + r".{0,18}) $", before, re.I):
            continue
        if re.search("^ (?:in|during|for|of) " + prev, after, re.I):
            continue
        if re.search(r"(?:at|to|registered|posted|was|posting|registering|of|reading|printing|"
                     r"recorded|stood at|reached|read|to stand at|reporting|recording) $", before, re.I):
            return float(m[1])
    if len(set(m[1] for m in nums)) == 1:
        return float(nums[0][1])


def quoted_previous(t, ref):
    month = (ref-1).strftime("%B")
    patterns = [
        r"(\d{2}\.\d) (?:in|during|for|of) " + month + r"\b",
        rf"\b{month}(?:’s|'s|:)(?: (?:\d{{1,2}}-month |record )?(?:high|low) of)? (\d{{2}}\.\d)",
        r"\bfrom (\d{2}\.\d)(?:\b|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, t[:2350])
        if match:
            return float(match[1])


def edition(t, euro):
    # Eurozone country rankings are released with the final area print.
    pre = r"(?:Embargoed|Data di pubblicazione|Sous embargo|Sperrfrist|No publicar|Embargo)"
    t = re.sub(r"(\d) (st|nd|rd|th) ", r"\1\2 ", t)
    t = re.sub(r"(\d) de (\w+) de (20\d\d)", r"\1 \2 \3", t)
    t = re.sub(r"(\d)([A-Z][a-z]+) (20\d\d)", r"\1 \2 \3", t)
    s = re.search(pre + r".{0,84}?(\d{1,2})(?:st|nd|rd|th|°|er|\.)? (\w+) (20\d{2})", t, re.I)
    if not s or s[2].lower() not in MONTHS:
        return
    stamp = pd.Timestamp(year=int(s[3]), month=MONTHS[s[2].lower()], day=int(s[1]))
    if stamp.day > 10 and (euro or stamp.month != 12 or stamp.day < 28):
        return
    return stamp


def parse_document(file, text):
    t = normalize(text)
    if re.search(r"J.P.Morgan Global|Composite PMI|Services PMI|Flash [A-Z]", t[:530], re.I):
        return
    area = re.search(r"Eurozone Manufacturing PMI|Manifatturiero Eurozona|Industrie Eurozone|"
                     r"manufacturière.{0,35}zone euro|manufacturero.{0,30}zona euro", t[:680], re.I)
    stamp = edition(t, bool(area))
    if stamp is None:
        return
    ref = stamp.to_period("M") - int(stamp.day <= 10)
    if area:
        m = re.search(r"(?:Eurozone Manufacturing PMI at |Eurozona (?:a )?|"
                      r"Industrie Eurozone bei |Industrie-PMI bei |zone euro.{0,24} à |zona euro.{0,20} (?:a|en) )"
                      r"(\d{2}[,.]\d)", t[:1400], re.I)
        if not m:
            return
        yield "EMU", ref, stamp, float(m[1].replace(",", ".")), "S&P euro area"
        previous_months = [lang[(ref.month - 2) % 12] for lang in NAMES]
        previous_months.append((ref-1).strftime("%b"))
        previous = "(?:" + "|".join(previous_months) + ")"
        after = t[m.end():m.end()+225]
        for pattern in (
            rf"^ ?\( ?{previous} *:? +(\d{{2}}[.,]\d)",
            rf"^ ?\( ?(\d{{2}}[.,]\d) en {previous}\)",
            rf"{previous} Final: (?:{ref.strftime('%B')} )?(\d{{2}}[.,]\d)\)",
        ):
            quote = re.search(pattern, after, re.I)
            if quote:
                yield "EMU", ref-1, stamp, float(quote[1].replace(",", ".")), "S&P recap"
                break
        for code, terms in EURO.items():
            match = re.search(r"(?:^| )(?:" + "|".join(terms) + r") (\d{2}[,.]\d)(?!\d)", t)
            if match:
                yield code, ref, stamp, float(match[1].replace(",", ".")), "S&P euro ranking"
        return
    if not file.startswith("pmp"):
        return
    code = file[3:6]
    if code == "EMU" or not re.search(CODES[code] + r".{0,15}Manufacturing", t[:1450], re.I):
        return
    if stamp.day > 10 and code != "JPN":
        return
    value = headline(t, ref)
    if value is not None:
        yield code, ref, stamp, value, "S&P final"
        prior = quoted_previous(t, ref)
        if prior is not None:
            yield code, ref-1, stamp, prior, "S&P recap"


def select(docs, capture):
    candidates = defaultdict(list)
    for row in docs[docs.file.str.startswith("pm")].itertuples():
        for code, ref, stamp, value, clock in parse_document(row.file, capture(row)):
            candidates[code, ref].append((stamp, value, clock, row.source, row.file))
    rows = {}
    for (code, ref), group in sorted(candidates.items()):
        # National reports preferred, otherwise rankings, otherwise a later recap.
        group.sort(key=lambda z: (z[2] == "S&P recap", z[2] == "S&P euro ranking", z[0], z[4]))
        stamp, value, clock, source, f = group[0]
        for date, num, note, url, other in group[1:]:
            if note != "S&P recap" and value != num:
                raise ValueError((code, ref, num, value, f, other))
        rows[code, ref] = stamp, value, clock, source, f
    return rows


def international(docs, panel, capture):
    records = select(docs, capture)
    pieces = []
    for code in sorted({c for c, ref in records}):
        x = pd.DataFrame.from_dict({ref: row for (c, ref), row in records.items() if c == code},
                                   orient="index").sort_index()
        assert x[0].is_monotonic_increasing
        available = x[0].clip(lower=x.index.end_time.normalize())
        pieces.append(panel("PMI", code, x[1], available, x[3], x[2], "first"))
    return pd.concat(pieces, ignore_index=True)


def additional_sources(cache):
    """Build the release register once from accessible, dated originals."""
    tw = {}
    for prefix in ("ctx", "cnc", "cc", "ci"):
        for f in sorted(cache.glob(f"{prefix}??????.txt")):
            if not f.name[-10:-4].isnumeric():
                continue
            ref = pd.Period(f.name[-10:-4], freq="M")
            if ref >= pd.Period("2018-04"):
                tw[ref] = f
    files = list(tw.values()) + list(cache.glob("ci_dates*.txt")) + [cache / "ci_en2.txt"]
    records = []
    for f in sorted(cache.glob("pm*txt")):
        t = " ".join(f.read_text().replace("|", " ").split())
        url = re.search(r"(?m)^URL: (\S+)", f.read_text())[1]
        for code, ref, stamp, value, clock in parse_document(f.name, t):
            records.append((code, ref, stamp, value, clock, url, f.name))
    q = pd.DataFrame(records, columns="code ref stamp value clock source file".split())
    q["priority"] = q.clock.map({"S&P final": 0, "S&P euro area": 0,
                                 "S&P euro ranking": 1, "S&P recap": 2})
    # Require concordance for same-reference direct releases. Recaps may
    # mention revisions and are used only in the absence of direct coverage.
    direct = q[q.priority < 2]
    assert direct.groupby(["code", "ref"]).value.nunique().max() == 1
    top = q.sort_values(["priority", "stamp", "file"]).drop_duplicates(["code", "ref"])
    files.extend(cache / name for name in top.file.unique())
    return files
