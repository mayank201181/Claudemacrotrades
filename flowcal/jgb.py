"""Japanese government bond settlement dates. A dated result supersedes a plan."""
from __future__ import annotations

import io
import re
from datetime import date, datetime
from decimal import Decimal
from urllib.error import HTTPError
from urllib.parse import urljoin

import pypdf

from .bonds import JAPAN
from .feeds import Report, following, prose, require, text
from .model import DAY, flow

CALENDAR = JAPAN + "auction/calendar/"
PLAN = JAPAN + "debt_management/plan/secondcalendar261225.pdf"
REOPEN = JAPAN + "topics/press_release/20261224-02e.htm"
INFLATION = JAPAN + "topics/press_release/20261224-01e.htm"
TERMS = JAPAN + "publication/debt_management_report/2025/esaimu2025-2-2.pdf"


def cells(html):
    for tr in re.findall(r"<tr\b.*?</tr>", html, re.I | re.S):
        columns = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", tr, re.I | re.S)
        yield tr, [prose(c.encode()) for c in columns]


def english(value):
    m = re.search(r"([A-Za-z]{3})[a-z]*\s*\.?\s*(\d{1,2})\s*,\s*(20\d\d)", value)
    return date(int(m[3]), datetime.strptime(m[1], "%b").month, int(m[2]))


def planned(get):
    # Second supplementary budget, applicable only through March. The two
    # reduced 2-year sales settle in February and March. Never roll the plan.
    pdf = pypdf.PdfReader(io.BytesIO(get(PLAN))).pages[0].extract_text()
    require("2nd Supplementary Budget" in pdf and "33.2" in pdf and "2.6" in pdf, "changed issue plan")
    sizes = {"2-year": 2600, "5-year": 2500, "10-year": 2600, "20-year": 700,
             "30-year": 600, "40-year": 300, "climate": 250}
    rules = {k: (n, PLAN) for k, n in sizes.items()}
    if "250 billion yen" in prose(get(INFLATION)):
        rules["linked"] = (250, INFLATION)
    rows = prose(get(REOPEN)).split("Issues with remaining maturities of ")
    for section in rows[1:]:
        band = re.match(r"(\d+-\d+) years", section)
        amount = re.search(r"Approximately ([\d,]+) billion yen", section)
        if band and amount:
            rules[band[1]] = (int(amount[1].replace(",", "")), REOPEN)
    return rules


def accepted(data, auction, kind):
    for _, cols in cells(text(data)):
        k = next((i for i, s in enumerate(cols) if re.fullmatch(r"\d+/\d+/\d{4}", s)), None)
        if k is None or datetime.strptime(cols[k], "%m/%d/%Y").date() != auction:
            continue
        issue = datetime.strptime(cols[k+1], "%m/%d/%Y").date()
        if kind == "reopening":
            amounts = [cols[k+3]]
        else:
            amounts = [cols[k+5]]
            if kind == "fixed":
                amounts += cols[k+11:]
        amount = sum(Decimal(s.replace(",", "")) for s in amounts if s not in ("", "-", "－", "―"))
        require(issue >= auction and amount > 0, "invalid award")
        return issue, int(amount * 1_000_000_000)
    raise ValueError("missing award")


def issues(today, get):
    report = Report()
    plan = planned(get) if date(2026, 12, 25) <= today <= date(2027, 3, 31) else {}
    start = today.replace(day=1) - DAY * 2
    months = {d.strftime("%y%m") for d in (start, today, today + 32 * DAY, today + 60 * DAY)}
    months.update((today.replace(day=1) + DAY * n).strftime("%y%m") for n in (31, 62))
    for mm in sorted(months):
        first = datetime.strptime(mm, "%y%m").date()
        if first > today + 65 * DAY or first < today - 43 * DAY:
            continue
        base = CALENDAR + mm + "e.htm"
        try:
            page = text(get(base))
        except HTTPError as exc:
            if exc.code == 404 and first > today + 15 * DAY:
                continue
            raise
        posted = date.fromisoformat(re.search(r'<meta name="date" content="([0-9-]+)"', page)[1])
        report.as_of = max(str(posted), report.as_of or "")
        body = prose(page.encode())
        require("Auction Date" in body and "Auction Result" in body, "no ministry table")
        for tr, fields in cells(page):
            if "Detail" not in tr or len(fields) < 3 or "discount" in fields[1].lower():
                continue
            auction = english(fields[0])
            title = fields[1].lower()
            tenor = re.search(r"\d+-year", title)
            band = re.search(r"([\d.]+-[\d.]+) years", title)
            if "liquidity" in title and band:
                key, kind, name = band[1], "reopening", "additional Japanese bonds"
            elif tenor:
                key, kind = tenor[0], "fixed"
                name = key + " Japanese government bonds"
                if "climate" in title:
                    key, kind, name = "climate", "climate", "Japanese climate transition bonds"
                elif "inflation" in title:
                    key, kind, name = "linked", "linked", "inflation-linked Japanese bonds"
            else:
                continue
            if auction < today - 15 * DAY:
                continue
            raw_day = (date(auction.year + auction.month // 12, auction.month % 12 + 1, 1)
                       if key == "2-year" else auction + DAY)
            day = following(raw_day, "JPY")
            public, status, amount, url = posted, "estimated", None, base
            evidence = [("Ministry settlement conventions", TERMS)]
            if date(2027, 1, 1) <= auction <= date(2027, 3, 31) and key in plan:
                size, ref = plan[key]
                amount = size * 1_000_000_000
                evidence.append(("Ministry issuance plan", ref))
            matches = [urljoin(base, u) for u in re.findall(r'href="([^"]+)"', tr)]
            notice = next((u for u in matches if "/auct20" in u and u.startswith(CALENDAR)), None)
            results = [u for u in matches if "/eresul20" in u and u.startswith(CALENDAR)]
            # The second ordinary result includes noncompetitive round two.
            # For reopenings the second link only lists the individual bonds.
            result = results[0 if kind == "reopening" else -1] if results else None
            if notice:
                terms = prose(get(notice)).split("Provisional Translation")[-1]
                public = min(public, english(terms))
                if "Issue Date" in terms:
                    day = english(terms.split("Issue Date")[-1])
                    status = "expected"
                evidence.append(("Auction announcement", notice))
            if result:
                day, amount = accepted(get(result), auction, kind)
                url, status = result, "certain"
                evidence.append(("Auction calendar", base))
            if day < today - 3 * DAY:
                continue
            label = "Awarded face amount including reported noncompetitive allocations." if result else (
                "Planned face amount. Payment follows the ministry’s settlement convention." if amount else
                "The ministry’s calendar gives the auction day. Payment follows its settlement convention.")
            report.rows.append(flow(f"jp-issue:{mm}:{key}", day, "JPY", "bond_settlement", "Japanese bond settlement",
                                    "Bond buyers", "The Japanese government", f"Buyers pay for {name}.", url,
                                    "Ministry of Finance", amount=amount, estimate=bool(amount and not result), note=label,
                                    public=public, by=True, other=evidence, status=status,
                                    reason="Buyers may have yen already. Foreign awards are unknown."))
    return report


LOANS = "https://www.mof.go.jp/jgbs/auction/calendar/"


def loans(today, get):
    """Six-month local transfers and one-year energy loans from the ministry's auction results."""
    import unicodedata

    result = Report()
    # Look back by tenor plus the gap from auction to disbursement.
    anchors = {today - 12 * DAY, today + 19 * DAY, today + 47 * DAY, today + 65 * DAY}
    for prefix, months, purpose in (("kari", 6, "local government transfers"), ("energy", 12, "energy policy")):
        folders = {date(d.year - (d.month <= months), (d.month - months - 1) % 12 + 1, 1)
                   for d in anchors}
        for month in sorted(folders):
            base = LOANS + month.strftime("%y%m") + ".htm"
            page = text(get(base))
            require("入札" in page, "no lending calendar")
            for tr, _ in cells(page):
                paths = [urljoin(base, path) for path in re.findall(r'href="([^"]+)"', tr)]
                links = {m[1]: (m[2], url) for url in paths if url.startswith(LOANS + "kariire/")
                         and (m := re.search(prefix + r"-(offer|result)(\d{6})\.htm$", url))}
                if not all(k in links for k in ("result", "offer")):
                    continue
                day, href = links["result"]
                published, notice = links["offer"]
                content = "".join(unicodedata.normalize("NFKC", prose(get(href))).split())
                match = re.search(r"償還期限令和(\d+)年(\d+)月(\d+)日", content)
                if not match:
                    continue
                end = date(int(match[1]) + 2018, int(match[2]), int(match[3]))
                if not today - 3 * DAY <= end <= today + 65 * DAY:
                    continue
                total = 0
                for raw in re.findall(r"募入決定額([\d兆億万,]+)円", content):
                    for digits, unit in re.findall(r"(\d+)([兆億万]?)", raw.replace(",", "")):
                        total += int(digits) * {"兆": 10**12, "億": 10**8, "万": 10**4, "": 1}[unit]
                require(total > 0, "unrecognised loan unit")
                result.rows.append(flow(f"jp-loan:{prefix}:{day}", end, "JPY", "loan_redemption",
                                        "Japanese Treasury loan", "Ministry of Finance", "Lending banks",
                                        f"Japan repays a bank loan for {purpose}.", href, "Ministry of Finance",
                                        amount=total, public=datetime.strptime(published, "%y%m%d").date(), by=True,
                                        reason="Banks can keep the funds in yen.",
                                        note="Face amount awarded. The payment returns cash to the banking system.",
                                        other=[("Loan terms", notice)]))
    return result
