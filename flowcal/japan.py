"""Japan Exchange filings. Read issuer payment facts, never the record date as the day cash arrives.

The disclosure index is public. Its 'uploaded' files are copies of the
exchange originals. Parse only a bounded summary, never extract a zip to disk.
"""
from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from urllib.parse import quote
from zipfile import ZipFile

import pypdf

from .feeds import RAW, Report, require, xml
from .model import DAY, HERE, dividend, number

ARCHIVE = RAW + "yukizi1113/tdnet/"
PIN = "dcdc3d7ff3a9d7d4f6cdd52cd75a995c7f92aaea"
INDEX = "https://api.github.com/repos/yukizi1113/tdnet/contents/XBRL"
EXCHANGE = "https://www.release.tdnet.info/inbs/"
JP_DATE = r"((?:20\d\d|令和\d{1,2})年\d{1,2}月\d{1,2}日)"
MEMBER = {"CurrentYearInstant": "YearEndMember", "CurrentAccumulatedQ1Instant": "FirstQuarterMember",
          "CurrentAccumulatedQ2Instant": "SecondQuarterMember", "CurrentAccumulatedQ3Instant": "ThirdQuarterMember"}


def compact(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def japanese_date(s):
    if re.fullmatch(JP_DATE, s):
        y, m, d = map(int, re.findall(r"\d+", s))
        return date(y + (2018 if "令和" in s else 0), m, d)
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        return date.fromisoformat(s)
    return None


def statement(raw, ticker):
    with ZipFile(io.BytesIO(raw)) as z:
        files = [f for f in z.infolist() if "/Summary/" in f.filename and f.filename.endswith("-ixbrl.htm")]
        if not files:
            return None
        require(len(files) == 1 and files[0].file_size <= 8_000_000, "invalid summary")
        html = z.read(files[0])
    if b":DividendPayableDateAsPlanned" not in html:
        return None
    root = xml(html)
    facts, dividends, shares = {}, {}, {}
    for el in root.iterfind(".//*[@name]"):
        ctx, unit = el.get("contextRef", ""), el.get("unitRef")
        if not ctx.startswith("Current"):
            continue
        key = el.get("name").split(":")[-1]
        value = compact("".join(el.itertext())).replace(",", "")
        if key in {"DividendPayableDateAsPlanned", "FilingDate", "SecuritiesCode"}:
            facts[key] = value
            if key == "DividendPayableDateAsPlanned":
                facts["term"] = ctx
        elif (key == "DividendPerShare" and unit == "JPYPerShares" and ctx.startswith("CurrentYearDuration_")
              and ctx.endswith("_NonConsolidatedMember_ResultMember")):
            dividends[ctx.split("_")[1]] = value
        elif (key == "TotalDividendPaidAnnual" and unit == "JPY"
              and ctx == "CurrentYearDuration_AnnualMember_NonConsolidatedMember_ResultMember"
              and re.fullmatch(r"\d+(\.\d+)?", value) and float(value) > 0):
            facts["total"] = number(value) * 10 ** int(el.get("scale", 0))
        elif (unit == "Shares" and el.get("scale") == "0" and value.isdigit()
              and ctx.endswith("Instant_NonConsolidatedMember_ResultMember")):
            if key == "NumberOfIssuedAndOutstandingSharesAtTheEndOfFiscalYearIncludingTreasuryStock":
                shares[ctx.split("_")[0], "issued"] = int(value)
            if key == "NumberOfTreasuryStockAtTheEndOfFiscalYear":
                shares[ctx.split("_")[0], "own"] = int(value)
    pay = japanese_date(facts.get("DividendPayableDateAsPlanned", ""))
    content = compact("".join(root.itertext()))
    visible = re.search(r"配当金?支払開始(?:予定)?日:?" + JP_DATE, content)
    term = facts.get("term")
    per = dividends.get(MEMBER.get(term), "")
    if (not pay or not visible or pay != japanese_date(visible[1]) or facts.get("SecuritiesCode") not in (ticker, ticker + "0")
            or not re.fullmatch(r"\d+(\.\d+)?", per) or float(per) <= 0):
        return None
    record = root.find(f".//*[@id='{term}']/{{*}}period/{{*}}instant")
    if record is None:
        return None
    # Never treat an annual total as a single instalment of a multi-payment year.
    single = term == "CurrentYearInstant" and per == dividends.get("AnnualMember") and all(
        re.fullmatch(r"(?:0(?:\.0+)?)?", dividends.get(k, "")) for k in list(MEMBER.values())[1:])
    gross, estimate = facts.get("total") if single else None, False
    issued, own = shares.get((term, "issued"), 0), shares.get((term, "own"), -1)
    if (not gross and issued > own >= 0 and "発行済株式数(普通株式)" in content and "株式併合" not in content
            and ("株式分割" not in content or (ticker, record.text) == ("9279", "2026-10-31"))):
        gross, estimate = round(number(per) * (issued - own), 2), True
    return pay, record.text, gross, estimate


def resolution(data):
    """The left column is this distribution. Ignore all previous-year columns."""
    pages = pypdf.PdfReader(io.BytesIO(data)).pages[:2]
    labels = []
    days, totals = set(), set()
    for mode in ("layout", "plain"):
        lines = [compact(s) for p in pages for s in p.extract_text(extraction_mode=mode).splitlines() if s.strip()]
        for j, line in enumerate(lines):
            if re.fullmatch(r"(?:効力発生日|配当金?支払開始(?:予定)?日|配当(?:金|額)?(?:の)?総額)(?:\(予定\))?", line):
                line += "".join(lines[j+1:j+3])
            labels.append(line)
        for line in labels:
            day = re.match(r"(?:効力発生日(?:\(予定\))?|配当金?支払開始(?:予定)?日|支払開始(?:予定)?日)" + JP_DATE, line)
            total = re.match(r"配当(?:金|額)?(?:の)?総額([\d,]+(?:\.\d+)?)(百万円|万円|千円|億円|円)", line)
            if day:
                days.add(japanese_date(day[1]))
            if total:
                totals.add(number(total[1]) * {"百万円": 1e6, "万円": 1e4, "千円": 1e3, "億円": 1e8, "円": 1}[total[2]])
        if days and totals:
            break
    if len(days) == len(totals) == 1:
        return days.pop(), totals.pop()
    return None


def manifest(get, version, category, folder):
    require(re.fullmatch(r"\d{8}(?:_Part\d+)?", folder), "unexpected disclosure day")
    base = f"{ARCHIVE}{version}/{category}/{folder}/"
    data = json.loads(get(base + "manifest.json"))
    require(data["folder"] == folder and data["items"], "missing disclosure index")
    items = {}
    for r in data["items"]:
        if r.get("status") != "uploaded" or not r.get("github_path"):
            continue
        path = r["github_path"]
        require(path.startswith(f"{category}/{folder}/") and ".." not in path, "unexpected disclosure link")
        url = ARCHIVE + version + "/" + quote(path)
        items[r["file_id"]] = (r["ticker"], r["title"], url)
    return items


def payment(ticker, name, filing, published, source, facts, *, extra=None):
    due, period, amount, estimate = facts
    url = EXCHANGE + filing + ".zip"
    links = [("Filed accounts archive", source)]
    note = ("Our estimate multiplies the cash per share by ordinary shares outside the company." if estimate else
            "The company reports one annual payment." if amount else "The company gives a scheduled payment day.")
    if extra:
        fileid, pdf_url, (day, total) = extra
        require(day == due, "resolution and accounts differ")
        amount, estimate = total, False
        links += [("Filed resolution archive", pdf_url), ("Exchange accounts", url)]
        url = EXCHANGE + fileid + ".pdf"
        note = "The board resolution gives the total and confirms the scheduled payment day."
    return dividend(f"jp:{ticker}:{period}", due, "JPY", name, url, "Japan Exchange filing",
                    amount=amount, estimate=estimate, status="expected", note=note,
                    public=published, by=True, other=links)


def catalog():
    with (HERE / "filings.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def initial(today, get):
    """Reopen C29's original exchange documents, with no payment dates stored in the index."""
    if today > date(2027, 3, 3):
        return Report()
    filings = catalog()
    folders = {("XBRL", r["folder"]) for r in filings if r["folder"]}
    folders.update(("tekigikaizi", r["cash_folder"]) for r in filings if r["cash_folder"])
    with ThreadPoolExecutor(4) as pool:
        refs = {k: pool.submit(manifest, get, PIN, *k) for k in sorted(folders)}
        documents = {}
        for r in filings:
            ticker = r["code"]
            if r["filing"]:
                target, _, url = refs["XBRL", r["folder"]].result()[r["filing"]]
                require(target == ticker, "wrong filing")
                documents[r["filing"]] = (url, pool.submit(get, url))
            if r["cash_filing"]:
                target, _, pdf = refs["tekigikaizi", r["cash_folder"]].result()[r["cash_filing"]]
                require(target == ticker, "wrong dividend resolution")
                documents[r["cash_filing"]] = (pdf, pool.submit(get, pdf))
    report = Report()
    for r in filings:
        day = datetime.strptime((r["folder"] or r["cash_folder"])[:8], "%Y%m%d").date()
        report.as_of = max(report.as_of or "", str(day))
        extra = None
        if r["cash_filing"]:
            pdf, raw = documents[r["cash_filing"]]
            parsed = resolution(raw.result())
            require(parsed, f"resolution missing for {r['code']}")
            extra = r["cash_filing"], pdf, parsed
        if not r["filing"]:
            report.rows.append(dividend("jp:" + r["code"] + ":" + r["cash_filing"], parsed[0], "JPY", r["name"],
                                        EXCHANGE + r["cash_filing"] + ".pdf", "Japan Exchange resolution",
                                        amount=parsed[1], status="expected", public=day, by=True,
                                        note="Effective date in the resolution. Bank credit can follow.",
                                        other=[("Resolution archive", pdf)]))
            continue
        url, data = documents[r["filing"]]
        facts = statement(data.result(), r["code"])
        require(facts, f"payment missing for {r['code']}")
        report.rows.append(payment(r["code"], r["name"], r["filing"], day, url, facts, extra=extra))
    return report


def recent(today, get, previous=None):
    """Discover new results. Reopen unexpired disclosures from earlier runs too."""
    listing = json.loads(get(INDEX))
    folders = {r["name"]: datetime.strptime(r["name"][:8], "%Y%m%d").date() for r in listing
               if r.get("type") == "dir" and re.fullmatch(r"\d{8}(?:_Part\d+)?", r["name"])}
    latest = max(folders.values())
    require(today - 14 * DAY <= latest <= today, "old Japanese filing directory")
    again = {r["disclosure"] for r in (previous or []) if r.get("disclosure") and r["date"] >= str(today - 3 * DAY)}
    names = {r["code"]: r["name"] for r in catalog()}
    group = {}
    for folder, published in sorted(folders.items()):
        if published < today - 7 * DAY and not any(k.startswith(folder + "/") for k in again):
            continue
        files = manifest(get, "main", "XBRL", folder)
        for filing, (ticker, title, url) in files.items():
            tag = folder + "/" + filing
            if not (published >= today - 7 * DAY or tag in again):
                continue
            if ("決算短信" in title and "訂正" not in title and re.fullmatch(r"0812\d{14}", filing)
                    and re.fullmatch(r"\d{3}[\dA-Z]", ticker)):
                group[tag] = (published, filing, ticker, url)
    require(again.issubset(group), "disclosure missing from archive")

    def parse(item):
        tag, (published, filing, code, url) = item
        facts = statement(get(url), code)
        if not facts or facts[0] < today - 3 * DAY:
            return None
        name = names.get(code, "Tokyo listing " + code)
        row = payment(code, name, filing, published, url, facts)
        row["disclosure"] = tag
        return row

    with ThreadPoolExecutor(4) as pool:
        rows = [r for r in pool.map(parse, group.items()) if r]
    return Report(rows, str(latest), "New accounts in the last seven days plus earlier active notices")
