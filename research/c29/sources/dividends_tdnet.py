"""Japanese pay days from dated TDnet corporate disclosures, mirrored verbatim."""
from __future__ import annotations

import json
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import quote

from dividends import CUT, LAST, RAW, day, event, number, units
from dividends_records import EDINET

MIRROR = "yukizi1113/tdnet"
VERSION = "dcdc3d7ff3a9d7d4f6cdd52cd75a995c7f92aaea"
URL = f"{RAW}{MIRROR}/{VERSION}/"
FOLDERS = {"XBRL": "4fcf06ce6b757011d393c35b92b4a298dcce43f3",
           "tekigikaizi": "b54e4700599aa3892023cbf072e47bb30d937a71"}
DATE = r"(?:20\d\d|令和\d{1,2})年\d{1,2}月\d{1,2}日"
CASH_RELEASE = (r"剰余金の配当|期末配当金の支払|配当金支払|配当金の効力発生|"
                r"期末配当金の決定|中間配当金の決定|剰余金配当|中間配当金支払")
OWNERSHIP = ("3099 3382 6501 6503 6702 6752 6758 7201 7203 7261 7267 7269 7270 "
             "7532 8001 8002 8031 8053 8058 8267 9432 9433 9434 9983").split()
# The split notes in these statements were checked manually. Both
# the period-end counts and DPS are on the post-split basis.
PRIOR_SPLITS = {
    ("8001", "2026-03-31"): "2026-01-01",
    ("8001", "2026-09-30"): "2026-01-01",
    ("8267", "2026-08-31"): "2025-09-01",
    ("9279", "2026-10-31"): "2026-09-01",
}


def compact(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def iso_day(text):
    text = compact(text)
    if re.fullmatch(r"20\d\d-\d\d-\d\d", text):
        return day(text).isoformat()
    if re.fullmatch(DATE, text):
        y, m, d = map(int, re.findall(r"\d+", text))
        return date(y + (2018 if text.startswith("令和") else 0), m, d).isoformat()
    return ""


def listings(a, tag):
    uri = f"https://api.github.com/repos/{MIRROR}/git/trees/{FOLDERS[tag]}"
    folders = json.loads(a.read(f"td/{tag}.json", uri))
    assert folders["sha"] == FOLDERS[tag] and not folders["truncated"]
    for item in folders["tree"]:
        folder = item["path"]
        if item["type"] != "tree" or not re.fullmatch(r"20\d{6}(?:_Part\d+)?", folder):
            continue
        path = f"{tag}/{folder}/manifest.json"
        manifest = json.loads(a.read("td/" + path, URL + path))
        stamp = day(manifest["date"]).isoformat()
        assert folder.startswith(manifest["date"]) and stamp <= CUT
        for row in manifest["items"]:
            if row["status"] != "uploaded":
                continue
            rel = row["github_path"]
            if not rel.startswith(tag + "/") or not re.fullmatch(r"\d+", row["file_id"]):
                raise ValueError("Invalid TDnet manifest row")
            yield dict(row, date=stamp, manifest=URL + path, url=URL + quote(rel))


def document(a, row):
    path = "td/docs/" + row["file_id"] + Path(row["github_path"]).suffix
    return a.local(path, row["url"])


def xml_fields(content):
    """Only the cash date and current period share facts from the summary."""
    tree = ET.fromstring(content)
    facts = {}
    dividends = {}
    total = ""
    shares = {}
    for node in tree.findall(".//*[@name]"):
        ctx = node.get("contextRef", "")
        if not ctx.startswith("Current"):
            continue
        tag = node.get("name").split(":")[-1]
        if tag in {"SecuritiesCode", "FilingDate", "FiscalYearEnd", "DividendPayableDateAsPlanned"}:
            facts[tag] = compact("".join(node.itertext()))
            if tag == "DividendPayableDateAsPlanned":
                facts["term"] = ctx
        elif (tag == "DividendPerShare" and ctx.startswith("CurrentYearDuration_")
              and ctx.endswith("_NonConsolidatedMember_ResultMember")
              and node.get("unitRef") == "JPYPerShares"):
            dividends[ctx.split("_")[1]] = compact("".join(node.itertext())).replace(",", "")
        elif (tag == "TotalDividendPaidAnnual" and node.get("unitRef") == "JPY"
              and ctx == "CurrentYearDuration_AnnualMember_NonConsolidatedMember_ResultMember"):
            amount = compact("".join(node.itertext())).replace(",", "")
            if re.fullmatch(r"\d+(?:\.\d+)?", amount) and number(amount) > 0:
                total = units(number(amount) * (number(10) ** int(node.get("scale", 0))))
        elif (node.get("unitRef") == "Shares" and node.get("scale") == "0"
              and ctx.endswith("Instant_NonConsolidatedMember_ResultMember")
              and tag in {"NumberOfIssuedAndOutstandingSharesAtTheEndOfFiscalYearIncludingTreasuryStock",
                          "NumberOfTreasuryStockAtTheEndOfFiscalYear"}):
            count = compact("".join(node.itertext())).replace(",", "")
            if count.isdigit():
                name = "issued" if tag.startswith("NumberOfIssued") else "treasury"
                shares[ctx.split("_")[0], name] = int(count)
    member = {"CurrentYearInstant": "YearEndMember", "CurrentAccumulatedQ2Instant": "SecondQuarterMember",
              "CurrentAccumulatedQ1Instant": "FirstQuarterMember", "CurrentAccumulatedQ3Instant": "ThirdQuarterMember"}
    # The instant linked to the cash-date fact identifies the period end.
    # Use this solely to pair an independently published record-date row.
    term = facts.get("term", "")
    end = tree.find(f".//*[@id='{term}']/{{*}}period/{{*}}instant")
    facts["end"] = end.text if end is not None else ""
    text = compact("".join(tree.itertext()))
    visible = re.search("配当金?支払開始(?:予定)?日:?(" + DATE + ")", text)
    facts["visible"] = iso_day(visible[1]) if visible else ""
    facts["dps"] = dividends.get(member.get(facts.get("term")), "")
    # A full-year total applies to the final payment only if that payment
    # accounts for the entire year's distribution on the ordinary shares.
    parts = ("FirstQuarterMember", "SecondQuarterMember", "ThirdQuarterMember")
    single = (facts.get("term") == "CurrentYearInstant" and facts["dps"]
              and dividends.get("AnnualMember") == facts["dps"]
              and all(re.fullmatch(r"(?:0(?:\.0+)?)?", dividends.get(k, "")) for k in parts))
    facts["annual"] = total if single else ""
    facts["shares"] = ()
    issued = shares.get((term, "issued"), 0)
    treasury = shares.get((term, "treasury"), -1)
    if issued > treasury >= 0 and facts["dps"] and facts["end"]:
        # Post-period splits can retrospectively rebase share counts without
        # changing the stated cash dividend. Keep the reported DPS but do
        # not infer aggregate cash on that basis.
        prior_split = PRIOR_SPLITS.get((facts["SecuritiesCode"][:4], facts["end"]))
        if ("発行済株式数(普通株式)" in text and "株式併合" not in text
                and ("株式分割" not in text or prior_split)):
            facts["shares"] = (issued, treasury)
    return facts


def statement(path, row):
    with zipfile.ZipFile(path) as archive:
        files = [p for p in archive.infolist() if "/Summary/" in p.filename
                 and p.filename.endswith("-ixbrl.htm")]
        if not files:
            return None
        if len(files) != 1 or files[0].file_size > 8_000_000:
            raise ValueError(f"Unexpected TDnet attachment in {path}")
        content = archive.read(files[0])
        if b":DividendPayableDateAsPlanned" not in content:
            return None
        facts = xml_fields(content)
    pay = iso_day(facts.get("DividendPayableDateAsPlanned", ""))
    # The submission tag can be attached to the financial report filing
    # date by mistake (e.g. 5721). Require the rendered payment label too.
    if not pay or pay != facts["visible"]:
        return None
    code = row["ticker"]
    if facts.get("SecuritiesCode", "") not in {code, code + "0"}:
        raise ValueError(f"TDnet stock code mismatch in {path}")
    if not re.fullmatch(r"\d+(?:\.\d+)?", facts["dps"]) or number(facts["dps"]) <= 0:
        facts["dps"] = ""
        if (code, pay) == ("9206", "2026-06-26") and b"276,281.56" in content:
            # The ordinary line is nil. The stated payment belongs to Class A.
            row = dict(row, ticker=code + "-pref")
        else:
            return None
    filing = iso_day(facts.get("FilingDate", ""))
    if filing > row["date"]:
        return None
    return dict(row, pay=pay, filing=filing, dps=facts["dps"],
                fy=facts.get("FiscalYearEnd", ""), term=facts["term"], end=facts["end"],
                shares=facts["shares"] if facts["dps"] else (),
                annual=facts["annual"] if facts["dps"] else "")


def distribution(text):
    """Match only the first (current) column, never a prior year's example."""
    dates = set()
    dates_of_record = set()
    totals = set()
    lines = [compact(line) for line in text.splitlines()]
    for i, line in enumerate(lines):
        # Some PDF tables wrap the label and its first cell. Do not
        # consume another value when the first column holds a dash.
        label = (r"(?:基準日|効力発生日|配当金?支払開始(?:予定)?日|"
                 r"支払開始(?:予定)?日|配当(?:金|額)?(?:の)?総額)(?:\(予定\))?")
        if re.fullmatch(label, line) and i + 1 < len(lines):
            line += lines[i + 1]
        rec = re.match(r"基準日(" + DATE + ")", line)
        if rec:
            dates_of_record.add(iso_day(rec[1]))
        dt = re.match(r"(?:効力発生日(?:\(予定\))?|配当金?支払開始(?:予定)?日|支払開始(?:予定)?日)("
                      + DATE + ")", line)
        if dt:
            dates.add(iso_day(dt[1]))
        total = re.match(r"配当(?:金|額)?(?:の)?総額([\d,]+(?:\.\d+)?)(百万円|万円|千円|億円|円)", line)
        if total:
            scale = {"円": 1, "千円": 1000, "万円": 10000, "百万円": 10**6, "億円": 10**8}[total[2]]
            value = number(total[1].replace(",", "")) * scale
            if value > 0:
                totals.add((units(value), total[0]))
    if len(dates) == len(totals) == 1:
        amount, evidence = totals.pop()
        record = dates_of_record.pop() if len(dates_of_record) == 1 else ""
        return dates.pop(), amount, evidence, record
    return None


def notice(path, row):
    # The cash effective date is stated in the resolution. The typed
    # scheduled payment separately corroborates it where both are available.
    p = path.with_suffix(".txt")
    if not p.exists():
        subprocess.run(["pdftotext", "-layout", "-f", "1", "-l", "2", str(path), str(p)],
                       check=True, stderr=subprocess.DEVNULL)
    found = distribution(p.read_text(encoding="utf-8"))
    if found:
        pay, amount, evidence, record = found
        if row["date"] <= pay:
            return dict(row, pay=pay, amount=amount, evidence=evidence, record=record)
    return None


def percentages(a):
    for code in OWNERSHIP:
        src = "debug/" + code + ".tsv"
        prov = "provenance/" + code + ".json"
        raw = a.read("docs/ed/data/" + src, EDINET + src)
        filing = json.loads(a.read("docs/ed/data/" + prov, EDINET + prov))["filing_date"]
        info = {line.split("\t")[0]: line.split("\t")[-1] for line in raw.splitlines()
                if "CurrentYearInstant_OrdinaryShareMember" in line}
        prefix = "jpcrp_cor:NumberOfSharesHeldNumberOfUnits"
        foreign = (int(info[prefix + "ForeignInvestorsOtherThanIndividuals"])
                   + int(info[prefix + "ForeignIndividualInvestors"]))
        total = int(info[prefix + "Total"])
        yield code, (filing, f"{number(foreign) / total:.10f}", EDINET + src + "|" + EDINET + prov)


# These release-specific tables have the current and previous dates side
# by side. Check both the period header and the current percentage column.
BRIEFS = {
    "div_jpy_4666_20270129": ("140120261215596909", "2026-12-15", 19, "26/10月期期末",
                               "外国法人等71,30341.7%", "0.417",
                               "Park24 FY October 2026. Foreign 71,303k of 171,048k issued."),
    "div_jpy_4503_20260603": ("140120260424510533", "2026-04-27", 10, "25/3期26/3期期末期末",
                               "外国法人等38.6%42.9%", "0.429", "Astellas FY March 2026."),
    "div_jpy_4503_20261201": ("140120261102562643", "2026-11-04", 10, "26/3期27/3期2Q末2Q末",
                               "外国法人等38.9%45.4%", "0.454", "Astellas September 2026."),
}


def supplement(a, row):
    serial, stamp, page_no, header, expected, pct, comment = BRIEFS[row["event_id"]]
    listing = f"tekigikaizi/{stamp.replace('-', '')}/manifest.json"
    manifest = json.loads(a.read("td/" + listing, URL + listing))
    item = next(i for i in manifest["items"] if i["file_id"] == serial)
    assert item["ticker"] == row["event_id"].split("_")[2] and stamp < row["date"]
    url = URL + quote(item["github_path"])
    pdf = a.local(f"td/briefs/{serial}.pdf", url)
    page = subprocess.check_output(["pdftotext", "-layout", "-f", str(page_no),
                                    "-l", str(page_no), str(pdf), "-"],
                                   text=True, encoding="utf-8", stderr=subprocess.DEVNULL)
    text = compact(page)
    assert header in text and expected in text.split(header)[-1]
    if serial == "140120261215596909":
        assert "合計171,048100.0%" in text.split(header)[-1]
    assert not row["foreign_share"] and row["amount"]
    row["foreign_share"] = pct
    row["metric_known"] = max(row["metric_known"], stamp)
    row["source"] += "|" + url + "|" + URL + listing
    row["note"] += (f" {comment} Foreign {number(pct) * 100:.1f}%. Supplement PDF p {page_no}, "
                    f"{stamp} {item['time']} JST.")
    return row


def select(a, rows, parser):
    # The public archive has thousands of small documents. The same source
    # order and parsing apply when the files are already cached.
    def load(row):
        return parser(document(a, row), row)

    if a.fetch:
        with ThreadPoolExecutor(3) as pool:
            yield from filter(None, pool.map(load, rows))
    else:
        yield from filter(None, map(load, rows))


def latest(series, value):
    """Last published value with the earliest timestamp in its uninterrupted run."""
    history = sorted(series, key=lambda r: (r["date"], r["time"], r["file_id"]))
    last = history[-1]
    for row in reversed(history[:-1]):
        if value(row) != value(last):
            break
        last = row
    return last


def dated_payments(statements, resolutions, ownership):
    by_term = defaultdict(list)
    by_day = defaultdict(list)
    obsolete = {}
    period_ends = defaultdict(set)
    for row in statements:
        by_term[row["ticker"], row["fy"], row["term"]].append(row)
    for rows in by_term.values():
        payment = latest(rows, lambda r: r["pay"])
        changed = latest(rows, lambda r: (r["pay"], r["dps"], r["annual"], r["shares"]))
        key = payment["ticker"], payment["pay"]
        for prev in rows:
            if prev["pay"] != payment["pay"]:
                obsolete[prev["ticker"], prev["pay"]] = payment
        by_day[key].append((payment, changed))
        if payment.get("end"):
            period_ends[payment["ticker"], payment["end"]].add(payment["pay"])
    cash = defaultdict(list)
    for r in resolutions:
        code = r["ticker"]
        if "優先" in r["title"]:
            code += "-pref"
        pay = r["pay"]
        # Some filings distinguish legal effectiveness and the first day of
        # distribution. If the resolution's record date matches the period
        # end exactly, attach its gross to the typed payment and count once.
        nearby = period_ends.get((code, r.get("record")), set())
        if len(nearby) == 1 and (code, pay) not in by_day:
            target = next(iter(nearby))
            if abs((day(pay) - day(target)).days) <= 31:
                pay = target
        if (code, pay) not in obsolete:
            cash[code, pay].append(r)

    for code, pay in sorted(set(by_day) | set(cash)):
        if pay > LAST:
            continue
        entries, releases = by_day[code, pay], cash[code, pay]
        facts = [p for p, _ in entries] + [r for r in releases if r["pay"] == pay]
        first = min(facts, key=lambda r: (r["date"], r["time"]))
        known = first["date"]
        clock = first["time"]
        urls = [first["url"]]
        note = [f"TDnet {first['file_id']} {clock} JST."]
        amount = metric = share = ""
        if entries:
            initial, terms = min(entries, key=lambda p: (p[0]["date"], p[0]["time"]))
            urls.extend([initial["url"], terms["url"]])
            note.append("Scheduled payment start.")
            if terms["dps"]:
                note.append(f"JPY {terms['dps']}/share.")
            if terms["date"] > initial["date"]:
                note.append(f"Terms updated {terms['date']}.")
            if terms["annual"] and not releases:
                metric = terms["date"]
                amount = terms["annual"]
                note.append("Annual gross. Only one distribution.")
            elif terms["shares"] and not releases:
                issued, treasury = terms["shares"]
                metric = terms["date"]
                amount = units(number(terms["dps"]) * (issued - treasury))
                note.append(f"Ordinary gross proxy. DPS × ({issued} issued less "
                            f"{treasury} treasury at {terms['end']}).")
        else:
            note.append("Resolution's cash effective date. Bank credit day unverified.")
        if releases:
            release = latest(releases, lambda r: r["amount"])
            amount = release["amount"]
            metric = release["date"]
            note.append(f"{release['evidence']} filed {metric}.")
            if release["pay"] != pay:
                note.append(f"Record {release['record']}. Legal effective {release['pay']}.")
            urls.append(release["url"])
        if code in ownership:
            reported, fraction, source = ownership[code]
            if reported <= pay:
                share = fraction
                urls.append(source)
                note.append(f"Foreign fraction by ordinary trading units, annual report {reported}.")
                metric = max(metric, reported)
        if code.endswith("-pref"):
            note.append("Preferred shares.")
            if code == "9206-pref":
                note.append("Class A only. JPY 276,281.56/share including arrears. Ordinary nil.")
        yield event("JPY", code, pay, known, f"TSE {code} {first['company']}",
                    "|".join(dict.fromkeys(urls)), " ".join(note),
                    knowledge="exact" if known <= pay else "post", amount=amount,
                    fraction=share, metric_known=max(known, metric), known_source=first["manifest"])


def combine(prior, current):
    """Keep earlier verifiable dates even when better size evidence came later."""
    if prior["known_date"] and prior["known_date"] < current["known_date"]:
        current["known_date"] = prior["known_date"]
        current["knowledge"] = prior["knowledge"]
        current["known_source"] = prior["known_source"] or prior["source"]
        current["note"] += " Earlier schedule in supplementary report."
    proxy = "Ordinary gross proxy." in current["note"]
    if prior["amount"] and (proxy or not current["amount"] or prior["metric_known"] < current["metric_known"]):
        for k in ("amount", "unit", "metric_known", "scale_basis"):
            current[k] = prior[k]
        if proxy:
            current["note"] = re.sub(r" Ordinary gross proxy\. DPS × \([^)]+\)\.", "", current["note"])
        current["source"] += "|" + prior["source"] + "|" + prior["known_source"]
        current["note"] += f" Gross per EDINET filing {prior['metric_known']}."
        if prior["foreign_share"] and not current["foreign_share"]:
            current["foreign_share"] = prior["foreign_share"]
            current["note"] += " Retrospective foreign share in EDINET."
    return current


def tdnet(a, other):
    statements = (r for r in listings(a, "XBRL") if "決算短信" in r["title"])
    releases = (r for r in listings(a, "tekigikaizi")
                if re.search(CASH_RELEASE, unicodedata.normalize("NFKC", r["title"])))
    existing = {r["event_id"]: r for r in other}
    merged = dated_payments(select(a, statements, statement), select(a, releases, notice),
                            dict(percentages(a)))
    for row in merged:
        if row["event_id"] in BRIEFS:
            row = supplement(a, row)
        earlier = existing.pop(row["event_id"], None)
        yield combine(earlier, row) if earlier else row
    yield from existing.values()
