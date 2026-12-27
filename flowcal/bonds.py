"""Cash dates from dated stocks of bonds, separate from new issues."""
from __future__ import annotations

import calendar
import io
import re
from collections import defaultdict
from datetime import date, datetime
from fractions import Fraction

import openpyxl
import xlrd

from .feeds import DESK, Report, following, require, xml
from .model import DAY, flow, number

GILTS = DESK + "logs/gbp/raw/dmo_d1a.xml"
BRITAIN = "https://www.dmo.gov.uk/data/xml/D1A"
UK_HOLDERS = "https://www.dmo.gov.uk/media/rtfb2i0z/jul-sep26.pdf"
JAPAN = "https://www.mof.go.jp/english/policy/jgbs/"
JGB = JAPAN + "auction/past_auction_results/Auction_Results_for_JGBs.xls"
MATURITIES = "https://www.mof.go.jp/jgbs/reference/appendix/maturity.xlsx"
JP_HOLDERS = JAPAN + "reference/Others/holdings01.pdf"
EUROPE = DESK + "history/eur/esm_transactions_outstanding.csv"
UNION = DESK + "history/eur/eu_qlik_outstanding.csv"

LABELS = {"coupon": "pays fixed interest", "redemption": "repays principal",
          "variable_coupon": "pays variable interest", "linked_redemption": "repays inflation-linked principal",
          "initial_coupon": "makes a first interest payment"}


def debt(code, day, ccy, kind, name, url, publisher, legs, note, *, other=(), share=None, **kw):
    dates, amounts = zip(*legs)
    amount = round(sum(amounts), 2) if all(amounts) else None
    if not amount:
        share = None
    bonds = f"{len(legs)} bond" + ("s" if len(legs) > 1 else "")
    return flow(f"{code}:{kind}:{day}", day, ccy, "official_" + kind, name, name, "Bondholders",
                f"{name} {LABELS[kind]} on {bonds}.", url, publisher,
                amount=amount, estimate=bool(amount), share=share, basis="our estimate" if share else "not known",
                note=note, public=max(dates) if all(dates) else None, by=True, other=other,
                reason="Holders can keep the currency or reinvest the proceeds.", **kw)


def calendar_days(today, months, day):
    for year in (today.year - 1, today.year, today.year + 1):
        for m in months:
            d = date(year, m, min(day, calendar.monthrange(year, m)[1]))
            if today - 12 * DAY <= d <= today + 65 * DAY:
                yield d


def gilt_rate(name):
    rate = name.split("%")[0].strip()
    parts = {"¼": .25, "½": .50, "¾": .75, "⅛": .125, "⅜": .375, "⅝": .625, "⅞": .875}
    if rate[-1] in parts:
        return float(rate[:-1].strip() or 0) + parts[rate[-1]]
    return sum(float(Fraction(p)) for p in rate.split())


def gilts(today, get):
    nodes = xml(get(GILTS)).findall("View_GILTS_IN_ISSUE")
    stamps = {n.attrib["CLOSE_OF_BUSINESS_DATE"][:10] for n in nodes}
    require(len(nodes) > 50 and len(stamps) == 1, "incomplete gilt stock")
    asof = stamps.pop()
    require(today - 14 * DAY <= date.fromisoformat(asof) <= today, "old gilt stock")
    groups = defaultdict(list)
    announcements = {}
    for el in nodes:
        r = el.attrib
        mat = date.fromisoformat(r["REDEMPTION_DATE"][:10])
        start = date.fromisoformat(r["FIRST_ISSUE_DATE"][:10])
        indexed = "index-linked" in r["INSTRUMENT_TYPE"].lower()
        balance = None if indexed else number(r["TOTAL_AMOUNT_IN_ISSUE"], "millions")
        if today - 12 * DAY <= mat <= today + 65 * DAY:
            key = following(mat, "GBP"), "linked_redemption" if indexed else "redemption"
            published = start
            if r.get("ISIN_CODE") == "GB00BL6C7720":
                # This maturity was public before the bond itself was issued.
                published = date(2022, 8, 31)
                announcements[key] = [("Quarterly auction plans", "https://www.dmo.gov.uk/media/ktkj3rmi/pr310822.pdf"),
                                      ("Issue announcement", "https://www.dmo.gov.uk/media/ipeai4vv/pr051022.pdf")]
            groups[key].append((published, balance))
        schedule = re.fullmatch(r"(\d+) ([A-Za-z]{3})/([A-Za-z]{3})", r.get("DIVIDEND_DATES", "").strip())
        if not schedule:
            continue
        dom, *months = schedule.groups()
        months = [datetime.strptime(m, "%b").month for m in months]
        for d in calendar_days(today, months, int(dom)):
            if start < d <= mat:
                kind, cash = "variable_coupon", None
                if not indexed:
                    kind, cash = "coupon", balance * gilt_rate(r["INSTRUMENT_NAME"]) / 200
                    if (d - start).days < 160:
                        kind, cash = "initial_coupon", None
                groups[following(d, "GBP"), kind].append((start, cash))
    result = Report(as_of=asof)
    for (day, kind), legs in groups.items():
        note = f"British government debt register at {asof}. "
        other = [("Register archive", GILTS), *announcements.get((day, kind), [])]
        share = None
        if all(v for _, v in legs) and today <= date(2027, 3, 31):
            share = .334
            note += ("Our estimate uses the overseas share of all gilts in June 2026 (33.4%). "
                     "Actual holdings of these bonds can differ.")
            other.append(("Debt office ownership table", UK_HOLDERS))
        result.rows.append(debt("gb", day, "GBP", kind, "The British government", BRITAIN,
                                "Debt Management Office", legs, note.strip(), other=other, share=share))
    return result


def japanese_bonds(today, get):
    """Only two-year bonds. Use the ministry's dated stock, then auction totals for later lines."""
    stock = openpyxl.load_workbook(io.BytesIO(get(MATURITIES)), read_only=True, data_only=True)
    balances = {}
    for d, desc, issue, face, *_ in stock.worksheets[1].values:
        if isinstance(d, datetime) and "2-Year Bonds" in str(desc):
            balances[int(issue)] = (d.date(), number(face) * 1e8)
    stock.close()
    book = xlrd.open_workbook(file_contents=get(JGB))
    sheet = next(x for x in book.sheets() if x.name.strip() == "2年債")
    groups = defaultdict(list)
    latest = None
    for i in range(sheet.nrows):
        r = sheet.row_values(i)
        if not isinstance(r[0], float) or not isinstance(r[1], float):
            continue
        auction, start, mat = (xlrd.xldate_as_datetime(v, book.datemode).date() for v in r[1:4])
        latest = max(auction, latest or auction)
        if mat < today - 12 * DAY or auction > today:
            continue
        n = int(r[0])
        if n in balances:
            end, face = balances[n]
            require(end == mat, "inconsistent ministry maturity")
        else:
            face = sum(float(str(r[j]).split("/")[0]) for j in (7, 12, 13, 14)
                       if r[j] not in ("", "―", "－", "-")) * 1e8
        require(face > 0 and start < mat, "invalid Japanese bond")
        if mat <= today + 65 * DAY:
            groups[following(mat, "JPY"), "redemption"].append((auction, face))
        for d in calendar_days(today, [mat.month, (mat.month + 5) % 12 + 1], mat.day):
            if start < d <= mat:
                groups[following(d, "JPY"), "coupon"].append((auction, face * float(r[4]) / 200))
    require(balances and latest and today - 100 * DAY < latest <= today, "stale issue list")
    result = Report(as_of=str(latest))
    for (day, kind), legs in groups.items():
        # Four regular semiannual tranches. Never present a partial sum as complete.
        require(len(legs) == (1 if kind == "redemption" else 4), "incomplete two-year group")
        note = "Two-year bonds only. Ministry stock plus subsequent auction amounts. "
        other = [("Maturity register", MATURITIES)]
        share = None
        if today <= date(2027, 3, 31):
            share = .075
            note += ("Our estimate applies the September 2026 overseas share of government bonds excluding bills "
                     "(7.5%). These issues can differ.")
            other.append(("Ministry ownership table", JP_HOLDERS))
        result.rows.append(debt("jp2", day, "JPY", kind, "The Japanese government", JGB,
                                "Ministry of Finance", legs, note.strip(), other=other, share=share))
    return result
