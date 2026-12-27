"""Other debt registers. Use outstanding balances, not turnover in the auctions."""
from __future__ import annotations

import io
import json
import re
from collections import defaultdict
from datetime import date, datetime

import openpyxl

from .bonds import EUROPE, UNION, calendar_days, debt
from .feeds import DESK, RAW, Report, following, prose, require, table
from .model import DAY, flow, number

DEBT = RAW + "Jozzanova/Bond_liquidity_dashboard/main/rawData/maturity/"
GERMAN = "https://www.deutsche-finanzagentur.de/fileadmin/user_upload/Institutionelle-investoren/berichtswesen/einzelaufstellung_en.xlsx"
FRENCH = "https://www.aft.gouv.fr/en/encours-detaille-oat"
SWISS = "https://www.efv.admin.ch/dam/en/sd-web/K9gjjBZzAoPz/ausstehende-anleihen.xlsx"
CANADIAN = "https://www.bankofcanada.ca/markets/government-securities-auctions/government-of-canada-debt-securities-in-issue/"
SECURITIES = "https://commission.europa.eu/strategy-and-policy/eu-budget/eu-borrower-investor-relations/eu-debt-securities-data_en"
STABILITY = "https://www.esm.europa.eu/investors/transactions"


def fixed(today, ccy, lines, source, archive, issuer, asof, *, semi=False, following_day=None):
    groups = defaultdict(list)
    require(lines, "empty register")
    if asof:
        require(today - 92 * DAY <= date.fromisoformat(asof) <= today, "old register")
    adjust = following_day or (lambda d: following(d, ccy))
    for mat, issued, par, rate in lines:
        if today - 12 * DAY <= mat <= today + 65 * DAY:
            groups[adjust(mat), "redemption"].append((issued or asof, par))
        if not rate or mat < today - 12 * DAY:
            continue
        months = [mat.month, (mat.month + 5) % 12 + 1] if semi else [mat.month]
        for d in calendar_days(today, months, mat.day):
            if d > mat or (issued and d <= issued):
                continue
            if issued and (d - issued).days < (165 if semi else 410):
                groups[adjust(d), "initial_coupon"].append((issued, None))
                continue
            groups[adjust(d), "coupon"].append((issued or asof, par * rate / (200 if semi else 100)))
    result = Report(as_of=asof)
    for (due, kind), legs in groups.items():
        label = "A first payment can cover an irregular period." if kind == "initial_coupon" else (
            "Gross estimate using the balance in the latest available register" + (f" at {asof}." if asof else "."))
        result.rows.append(debt(ccy.lower() + issuer.split()[-1][:3], due, ccy, kind, issuer, source,
                                "Government debt register", legs, label, other=[("Register archive", archive)]))
    return result


def germany(today, get):
    archive = DEBT + "de_einzelaufstellung_en.xlsx"
    wb = openpyxl.load_workbook(io.BytesIO(get(archive)), read_only=True, data_only=True)
    sheet = list(wb.worksheets[0].values)
    wb.close()
    heading = next(r for r in sheet if str(r[1]).strip() == "ISIN" and r[4] == "MATURITY")
    close, ix = max((str(v)[:10], i) for i, v in enumerate(heading) if re.fullmatch(r"20\d\d-\d\d-\d\d", str(v)[:10]))
    category = ""
    lines = []
    for r in sheet:
        category = r[0] or category
        if not str(r[1]).startswith("DE") or not r[ix] or re.search("strip|inflation|discount", category, re.I):
            continue
        mat, issued = (date.fromisoformat(str(r[i])[:10]) for i in (4, 3))
        if float(r[ix]) > 0:
            lines.append((mat, issued, number(r[ix]), float(r[2] or 0)))
    return fixed(today, "EUR", lines, GERMAN, archive, "Germany", close)


def france(today, get):
    archive = DEBT + "fr_encours_oat.html"
    close = json.loads(get(archive + ".meta.json"))["fetched"]
    raw = prose(get(archive))
    lines = []
    for rate, maturity, balance in re.findall(r"FR[A-Z0-9]{10} OAT ([\d.]+)\s*% (\d+ [A-Za-z]+ \d{4}) ([\d,]+\.\d\d)", raw):
        lines.append((datetime.strptime(maturity, "%d %B %Y").date(), None, number(balance), float(rate)))
    return fixed(today, "EUR", lines, FRENCH, archive, "France", close)


def canada(today, get):
    archive = DESK + "history/cad/goc_outstanding.csv"
    data = table(get(archive))
    close = max(r["asof"] for r in data)
    lines = [(date.fromisoformat(r["maturity"]), date.fromisoformat(r["issue_date"]),
              number(r["outstanding"], "millions"), float(r["coupon"])) for r in data
             if r["asof"] == close and r["instrument_type"] == "BD-FIX"]
    return fixed(today, "CAD", lines, CANADIAN, archive, "Canada", close, semi=True)


def swiss(today, get):
    archive = DESK + "logs/chf/raw/efv_outstanding.xlsx"
    wb = openpyxl.load_workbook(io.BytesIO(get(archive)), read_only=True, data_only=True)
    rows = list(wb.worksheets[0].values)
    wb.close()
    require("placed on the market" in rows[10][5], "unexpected Swiss table")
    lines = []
    for code, title, d, rate, _, placed, *_ in rows[11:]:
        if not str(code).startswith("CH") or not isinstance(d, datetime) or not placed:
            continue
        match = re.search(r"(\d\d\.\d\d\.\d\d)/", title)
        public = datetime.strptime(match[1], "%d.%m.%y").date() if match else None
        lines.append((d.date(), public, number(placed, "millions"), float(rate) * 100))
    return fixed(today, "CHF", lines, SWISS, archive, "Switzerland", None)


def euro_loans(today, get):
    """One line per security, including reopenings once. Indicate the date assumption."""
    data = table(get(UNION))
    balances, coupons, current = {}, {}, []
    for r in data:
        if r["Instrument"] == "Bills":
            continue
        key = (r["ISIN"], r["Maturity"])
        if r["Coupon"] != "-":
            coupons[key] = float(r["Coupon"].rstrip("%"))
        if r["Outstanding amount"] != "-" and r["Date of data"] != "-":
            balances[key] = number(r["Outstanding amount"], "millions")
            current.append(datetime.strptime(r["Date of data"], "%d/%m/%Y").date())
    asof = max(current)
    require(today - 90 * DAY <= asof <= today and coupons, "old European Union register")
    groups = defaultdict(list)
    for key, amount in balances.items():
        mat = datetime.strptime(key[1], "%d/%m/%Y").date()
        if today - 12 * DAY <= mat <= today + 65 * DAY:
            groups[following(mat, "EUR"), "redemption"].append((asof, amount))
        if coupons.get(key):
            for d in calendar_days(today, [mat.month], mat.day):
                if d <= mat:
                    groups[following(d, "EUR"), "coupon"].append((asof, amount * coupons[key] / 100))
    result = Report(as_of=str(asof))
    for (due, kind), legs in groups.items():
        result.rows.append(debt("eu", due, "EUR", kind, "The European Union", SECURITIES, "European Commission",
                                legs, f"Our estimate uses the {asof} stock and assumes annual payment on the maturity anniversary.",
                                status="estimated", other=[("Bond register archive", UNION)]))
    return result


def stability(today, get):
    names = {"EFSF": "The European Financial Stability Facility", "ESM": "The European Stability Mechanism"}
    bonds = defaultdict(list)
    for r in table(get(EUROPE)):
        if r["Instrument"] == "Bond" and r["Currency"] == "EUR" and r["Issuer"] in names:
            d, issue = [datetime.strptime(r[key], "%d/%m/%Y").date() for key in ("Maturity", "Pricing/Auction")]
            bonds[r["Issuer"], r["ISIN code"], d].append((issue, float(r["Coupon %"] or 0)))
    require(bonds, "no stability bonds")
    groups = defaultdict(list)
    for (issuer, _, mat), legs in bonds.items():
        if any(v for _, v in legs):
            for d in calendar_days(today, [mat.month], mat.day):
                if min(legs)[0] < d <= mat:
                    groups[issuer, following(d, "EUR"), "coupon"].append((min(legs)[0], None))
        if today - 12 * DAY <= mat <= today + 65 * DAY:
            groups[issuer, following(mat, "EUR"), "redemption"].append((min(legs)[0], None))
    result = Report(as_of=str(max(max(legs)[0] for legs in bonds.values())))
    for (code, due, kind), legs in groups.items():
        result.rows.append(debt(code, due, "EUR", kind, names[code], STABILITY, "Issuer transactions", legs,
                                "Annual date estimated from the maturity month and day. Remaining balances are unverified.",
                                status="estimated", other=[("Transaction archive", EUROPE)]))
    return result


ISSUES = DESK + "history/eur/issuance_records.csv"
SPAIN = "https://www.tesoro.es/deuda-publica/valores-del-tesoro/valores-en-circulacion"
ITALY = "https://www.dt.mef.gov.it/it/debito_pubblico/dati_statistici/scadenze_titoli_suddivise_anno/"
AUCTION = DESK + "logs/aud/raw/aofm_tib_issuance.xlsx"
AUSTRALIA = "https://www.aofm.gov.au/securities/treasury-indexed-bonds"


def maturities(today, get):
    """Recover payment days from auctions. Reopenings cannot establish today's par."""
    groups = defaultdict(list)
    result = Report()
    last = {}
    for r in table(get(ISSUES)):
        country = r["issuer"]
        if country not in ("IT", "ES") or r["kind"] != "bond":
            continue
        issue = date.fromisoformat(r["auction"])
        mat = date.fromisoformat(r["maturity"])
        require(issue < mat, "inverted auction dates")
        last[country] = max(issue, last.get(country, date.min))
        if today - 12 * DAY <= mat <= today + 65 * DAY:
            groups[country, following(mat, "EUR")].append(issue)
    require(len(last) == 2 and today - 60 * DAY <= min(last.values()) <= max(last.values()) <= today,
            "old issuance archive")
    result.as_of = str(min(last.values()))
    for (country, due), auctions in groups.items():
        name, link = ("Italy", ITALY) if country == "IT" else ("Spain", SPAIN)
        result.rows.append(debt(country.lower(), due, "EUR", "redemption", name, link, name + " Treasury",
                                [(min(auctions), None)], "The issue archive identifies the maturity. "
                                "Offer sizes do not establish the remaining balance.",
                                other=[("Auction archive", ISSUES)], status="expected"))
    return result


def australia(today, get):
    """Collapse taps by security. Australian indexed bonds have quarterly interest."""
    book = openpyxl.load_workbook(io.BytesIO(get(AUCTION)), data_only=True, read_only=True)
    lines = book["Transactions"].values
    next(lines)
    titles = next(lines)
    require(titles[2] == "Maturity" and titles[4] == "ISIN" and titles[6] == "Amount Allotted",
            "Australian issue columns")
    first, latest = {}, date.min
    for row in lines:
        if len(row) < 7 or not isinstance(row[0], datetime) or not row[4] or not row[6]:
            continue
        issue, mat, code = row[0].date(), row[2].date(), row[4].strip()
        latest = max(latest, issue)
        if mat >= today - 12 * DAY:
            first[code, mat] = min(issue, first.get((code, mat), issue))
    book.close()
    require(first and today - 100 * DAY <= latest <= today, "old Australian issue archive")
    groups = defaultdict(list)
    for (_, mat), issue in first.items():
        months = [(mat.month - 1 + 3 * i) % 12 + 1 for i in range(4)]
        for d in calendar_days(today, months, mat.day):
            if issue < d <= mat:
                due = following(d, "AUD")
                groups[due, "variable_coupon"].append((issue, None))
                if d == mat:
                    groups[due, "linked_redemption"].append((issue, None))
    result = Report(as_of=str(latest))
    for (day, kind), legs in groups.items():
        result.rows.append(debt("au", day, "AUD", kind, "Australia", AUSTRALIA, "Australian Office of Financial Management",
                                legs, "Indexed payment. The archive records issues, without a current capital adjustment.",
                                other=[("Australian auction archive", AUCTION)], status="expected"))
    return result


NZ = "https://debtmanagement.treasury.govt.nz"
NZDM = NZ + "/government-securities/nominal-bonds"
NZ_ARCHIVE = DESK + "logs/nzd/raw/nzdm_bond_"


def new_zealand(today, get):
    """Use the settlement column, including awards still awaiting settlement."""
    archive = NZ_ARCHIVE + "listing.html"
    data = get(archive)
    page = prose(data)
    require("Nominal Bonds" in page and "Announcement Tender Settlement" in page, "changed New Zealand schedule")
    stamp = re.search(r"Last updated [A-Za-z]+, (\d+ [A-Za-z]+ 20\d\d)", page)
    published = datetime.strptime(stamp[1], "%d %B %Y").date()
    require(today - 55 * DAY <= published <= today, "old New Zealand schedule")
    report = Report(as_of=str(published))
    for block in re.findall(rb"<tr\b.*?</tr>", data, re.I | re.S):
        body = prose(block)
        tender = re.match(r"(\d{3,5}) ", body)
        if not tender:
            continue
        days = [datetime.strptime(d, "%d %b %Y").date() for d in re.findall(r"\b\d{1,2} [A-Z][a-z]{2} 20\d\d", body)]
        if len(days) < 2:
            continue
        due = days[-1]
        if not today - 3 * DAY <= due <= today + 65 * DAY:
            continue
        key = tender[1]
        links = [("Tender calendar archive", archive)]
        if len(days) == 3:
            amount = number(re.match(r"\d{3,5} ([\d,.]+) ", body)[1], "millions")
            estimate, public, url = True, min(published, days[-2]), NZDM
        else:
            doc = NZ_ARCHIVE + key + ".html"
            awards = prose(get(doc))
            require(f"Nominal Bond Tender {key}" in awards, "wrong tender")
            allotted = re.findall(r"Total Amount Allocated \(\$million\) ([\d,.]+)", awards)
            require(allotted, "missing award")
            amount = sum(number(v, "millions") for v in allotted)
            estimate, public, url = False, days[-2], NZ + "/tender/nominal-bond-tender-" + key
            links.append(("Award archive", doc))
        report.rows.append(flow("nz:" + key, due, "NZD", "bond_settlement", "New Zealand government",
                                "Bond buyers", "New Zealand Treasury", "Buyers settle New Zealand government bonds.",
                                url, "New Zealand Debt Management", amount=amount, estimate=estimate,
                                public=public, by=True, status="expected" if estimate else "certain", other=links,
                                reason="Buyers may have New Zealand dollars already.",
                                note=f"Tender {key}. " + ("Planned" if estimate else "Awarded") +
                                " face amount. Overseas purchases and final cash are undisclosed."))
    return report
