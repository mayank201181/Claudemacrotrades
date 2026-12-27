"""Central bank allotments, maturities and calendar-based hedge reviews."""
from __future__ import annotations

import calendar
import io
import re
from collections import defaultdict
from datetime import date, datetime
from functools import partial

import holidays
import openpyxl
import pypdf

from .feeds import DESK, Report, require, table, text
from .model import DAY, flow, number

ECB = "https://data-api.ecb.europa.eu/service/data/OMO/B.U2.T.OT....USD?startPeriod=2007-01-01&format=csvdata"
HISTORY = "https://www.ecb.europa.eu/mopo/implement/omo/html/top_history.en.html"
BOE = "https://www.bankofengland.co.uk/-/media/boe/files/markets/"
STERLING = BOE + "sterling-monetary-framework/indexed-long-term-repo-omos-by-operation.xlsx"
SHORT = BOE + "other-market-operations/short-term-repo-omos-by-operation.xlsx"
DOLLARS = BOE + "other-market-operations/us-dollar-repo-operational-results.xlsx"
JAPAN = DESK + "history/jpy/boj_ops_v04.csv"
BOJ = "https://www.boj.or.jp/en/statistics/boj/fm/ope/index.htm"
HEDGES = "https://www.msci.com/index/methodology/latest/Hedged"


def repayment(key, day, currency, bank, zone, amount, public, url, note, *, by=False, other=(), status="certain"):
    return flow(key, day, currency, "official_repo", bank, "Borrowing banks", bank,
                f"Banks repay {'dollars' if currency == 'USD' else 'sterling'} to {bank}.", url, bank,
                zone=zone, amount=amount, public=public, by=by, status=status, note=note, other=other,
                reason="Banks can refinance or use existing cash.",
                timing="This is a funding maturity. No exchange is required on that day.")


def eurosystem(today, get):
    rows = table(get(ECB))
    latest = max(r["TIME_PERIOD"] for r in rows)
    require(today - 10 * DAY <= date.fromisoformat(latest) <= today, "old daily balances")
    results = Report(as_of=latest)
    tenders = {}
    for r in rows:
        require(r["UNIT"] == r["CURRENCY"] == "USD" and r["UNIT_MULT"] == "6", "changed dollar units")
        if not r["ALLOTTED_AMOUNT"] or float(r["ALLOTTED_AMOUNT"]) == 0:
            continue
        key = r["TENDER_REF"]
        require(key.isdigit(), "invalid tender number")
        terms = (r["MATURITY_DATE"], r["SETTLEMENT_DATE"], number(r["ALLOTTED_AMOUNT"], "millions"))
        require(tenders.setdefault(key, terms) == terms and terms[1] < terms[0], "conflicting daily balances")
    for key, (due, start, value) in tenders.items():
        if due >= str(today - 3 * DAY):
            results.rows.append(repayment("ecb:" + key, due, "USD", "the Eurosystem", "Europe/Berlin", value,
                                          start, ECB, f"European Central Bank operation {key}, funded on {start}. "
                                          "The daily series rounds to millions of dollars.", by=True,
                                          other=[("European Central Bank operation history", HISTORY)]))
    return results


def england(today, get, url):
    """Use the allotment column only. Scheduled facilities with no bids create no maturity."""
    wb = openpyxl.load_workbook(io.BytesIO(get(url)), read_only=True, data_only=True)
    dollar = url == DOLLARS
    groups = defaultdict(list)
    latest = None
    rows = wb.worksheets[0].iter_rows(max_col=7, values_only=True)
    titles = next(row for row in rows if row[0] == "Operation date")
    imat, ivalue = (3, 6) if dollar else (2, 3)
    require("Maturity" in titles[imat] and ("$mn" if dollar else "£mn") in titles[ivalue], "changed allocation units")
    for row in rows:
        if not isinstance(row[0], datetime):
            continue
        start, due, amount = row[0].date(), row[imat].date(), row[ivalue]
        if start < today - 250 * DAY:
            continue
        require(start < due and amount is not None, "incomplete operation")
        latest = max(start, latest or start)
        if amount and today - 3 * DAY <= due <= today + 65 * DAY:
            groups[due].append((start, number(amount, "millions")))
    wb.close()
    require(latest and today - 28 * DAY <= latest <= today, "old lending file")
    result = Report(as_of=str(latest))
    for d, legs in groups.items():
        label = "dollar" if dollar else "six-month" if url == STERLING else "short-term"
        dates = ", ".join(str(a) for a, _ in legs)
        result.rows.append(repayment(f"boe:{label}:{d}", d, "USD" if dollar else "GBP", "the Bank of England",
                                     "Europe/London", sum(x for _, x in legs), max(x for x, _ in legs), url,
                                     f"Gross {label} loans from {dates}, before replacement borrowing.", by=True))
        if not dollar:
            result.rows[-1]["event"] = f"Banks repay {label} sterling loans to the Bank of England."
    return result


short_term = partial(england, url=SHORT)
long_term = partial(england, url=STERLING)
dollar_funding = partial(england, url=DOLLARS)


def bank_of_japan(today, get):
    all_ops = table(get(JAPAN))
    latest = max(r["date"] for r in all_ops)
    require(today - 12 * DAY <= date.fromisoformat(latest) <= today, "old operations file")
    result = Report(as_of=latest)
    for op in all_ops:
        if op["kind"] != "usd_funds" or op["end"] < str(today - 3 * DAY):
            continue
        if not op["allotted"]:
            result.coverage = "Bank of Japan dollar allotment unconfirmed"
            continue
        if float(op["allotted"]) > 0:
            result.rows.append(repayment("boj:" + op["date"], op["end"], "USD", "the Bank of Japan", "Asia/Tokyo",
                                         number(op["allotted"], "millions"), op["date"], BOJ,
                                         f"Dollar loan funded on {op['start']}.", by=True, other=[("Operations archive", JAPAN)]))
    return result


def hedges(today):
    """One review per currency, never duplicate the quarter and month ends."""
    result = []
    exchange = holidays.financial_holidays("XNYS", years=[today.year, today.year + 1])
    for y in (today.year, today.year + 1):
        for m in range(1, 13):
            d = date(y, m, calendar.monthrange(y, m)[1])
            while d.weekday() >= 5 or d in exchange:
                d -= DAY
            if not today - 3 * DAY <= d <= today + 65 * DAY:
                continue
            quarter = m % 3 == 0
            period = "quarter" if quarter else "month"
            for ccy in "AUD CAD CHF EUR GBP JPY NOK NZD SEK".split():
                result.append(flow(f"hedge:{ccy}:{y}-{m:02d}", d, ccy, "hedge_" + period, "Hedge review",
                                   "Funds holding American shares", "Currency dealers and funds",
                                   f"Funds may adjust their {ccy} hedges at {period} end.",
                                   HEDGES, "Index provider’s currency hedging method", status="estimated",
                                   zone="America/New_York", reason="The change in hedge size is unknown.",
                                   timing="Last New York trading day. Funds can adjust earlier or leave hedges unchanged.",
                                   note="Calendar estimate only. Each fund sets its own hedge."))
    return result


NIKKEI = "https://indexes.nikkei.co.jp"
NEWS = NIKKEI + "/en/nkave/newsroom"


def index_notices(today, get):
    """An equity substitution does not establish a cross-border payment.

    Surface upcoming review dates in coverage. Only a separate, sourced estimate
    in the register can turn such a notice into a dated passive-cash row.
    """
    index = text(get(NEWS))
    release = re.findall(r'href="(/en/nkave/archives/news/(\d{8})E_\d+\.pdf)"', index)
    require(release, "missing index newsroom")
    latest = max(datetime.strptime(stamp, "%Y%m%d").date() for _, stamp in release)
    require(today - 45 * DAY <= latest <= today, "old index newsroom")
    changes = set()
    count = 0
    for path, stamp in sorted(set(release), reverse=True):
        published = datetime.strptime(stamp, "%Y%m%d").date()
        if published < today - 32 * DAY or count == 20:
            break
        pdf = pypdf.PdfReader(io.BytesIO(get(NIKKEI + path)))
        content = re.sub(r"\s+", "", pdf.pages[0].extract_text())
        require("Nikkei" in content, "unreadable index notice")
        count += 1
        for match in re.finditer(r"(?:Constituents?change|EffectiveDate)\(([A-Z][a-z]+\d{1,2},20\d\d)\)", content, re.I):
            change = datetime.strptime(match[1], "%B%d,%Y").date()
            if change >= today:
                changes.add(str(change))
    note = f"Read {count} recent notices. Index changes need a separate estimate of overseas fund trades."
    if changes:
        note += " Effective dates under review include " + ", ".join(sorted(changes)) + "."
    return Report(as_of=str(latest), coverage=note, url=NEWS)
