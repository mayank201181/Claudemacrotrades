"""US Treasury. Distinguish issue dates, face amounts, cash returned and estimates of overseas holdings."""
from __future__ import annotations

import calendar
import io
import json
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

import xlrd

from .bonds import calendar_days, debt
from .feeds import RAW, Report, following, prose, require, text, xml
from .model import DAY, flow, number

HOME = "https://home.treasury.gov"
QRA = HOME + "/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents"
AWARDS = RAW + "tonyinme/treasury-rates/master/data/treasury_auction_cache.json"
INVESTORS = HOME + "/data/investor-class-auction-allotments"
STATEMENT = "https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/detail-of-treasury-securities-outstanding"
STOCK = RAW + "hplendl/predictive-hourglass-model/main/data/mspd3.json"
RETIREMENTS = RAW + "SecondOrderEdge/duration-monitor/main/data/processed/buybacks"
TREASURY = "The United States Treasury"


def schedule(data):
    cal = xml(data)
    publication = date.fromisoformat(cal.findtext("StartDate"))
    rows = {}
    for el in cal.findall("AuctionCalendarDate"):
        if el.findtext("SecurityType") not in ("NOTE", "BOND"):
            continue
        term = el.findtext("SecurityTermWeekYear").lower()
        style = "linked" if el.findtext("TIPS") == "Y" else "floating" if el.findtext("FloatingRate") == "Y" else "fixed"
        auction, settle, mat = (el.findtext(k) for k in ("AuctionDate", "SettlementDate", "MaturityDate"))
        key = (auction[:7], term, style)
        require(key not in rows and auction <= settle and (mat is None or settle < mat), "unrecognised schedule")
        rows[key] = (auction, settle, mat)
    require(len(rows) >= 8, "empty refunding calendar")
    return publication, rows


def offers(body, publication):
    """Anticipated size by auction month, in billions. Stop at the final published row."""
    fixed = [(str(y) + "-year", "fixed") for y in (2, 3, 5, 7, 10, 20, 30)]
    require("2-Year 3-Year 5-Year 7-Year 10-Year 20-Year 30-Year FRN" in body, "changed table headings")
    values = {}
    for m in re.finditer(r"([A-Z][a-z]{2}-\d\d)" + 8 * r" (\d+)", body):
        month = datetime.strptime(m[1], "%b-%y").strftime("%Y-%m")
        for (term, style), n in zip(fixed + [("2-year", "floating")], m.groups()[1:], strict=True):
            values[month, term, style] = number(n, "billions")
    for m in re.finditer(r"([A-Z][a-z]+) (\d+)-year TIPS [\w ]*?auction size at \$(\d+) billion", body):
        month = datetime.strptime(m[1], "%B").month
        year = publication.year + (month < publication.month)
        key = (f"{year}-{month:02d}", m[2] + "-year", "linked")
        if key[0] in {item[0] for item in values}:
            values[key] = number(m[3], "billions")
    require(values, "no announced sizes")
    return values


def funding(today, get):
    menu = text(get(QRA))
    xml_path = re.search(r"(/system/files/\d+/TentativeAuctionScheduleQ([1-4])(\d{4})\.xml)", menu)
    release = re.search(r"(/news/press-releases/[\w-]+)[\"']?>\s*Policy Statement", menu)
    schedule_url, proposal = HOME + xml_path[1], HOME + release[1]
    publication, dates = schedule(get(schedule_url))
    require(today - 120 * DAY <= publication <= today, "stale refunding release")
    sizes = offers(prose(get(proposal)), publication)
    q = int(xml_path[2])
    previous = HOME + f"/system/files/221/TentativeAuctionScheduleQ{q-1 or 4}{int(xml_path[3]) - (q == 1)}.xml"
    # The earlier calendar and third-party awards are supplementary. An outage
    # must not invalidate a published schedule. Always identify the evidence used.
    earlier, prior, awards, gaps = None, {}, {}, []
    try:
        earlier, prior = schedule(get(previous))
    except (OSError, ValueError, TypeError):
        gaps.append("Prior quarter unavailable")
    try:
        for r in json.loads(get(AWARDS)):
            if r["securityType"] not in ("Note", "Bond") or not r["totalParAwardedInsideOfOfferingAmount"]:
                continue
            auction = r["competitiveAuctionCloseDate"][:10]
            if auction > str(today):
                continue
            key = (auction[:7], r["originalSecurityTerm"].lower(),
                   "linked" if r["inflationProtected"] == "Yes" else "floating" if r["floatingRate"] == "Yes" else "fixed")
            if key in dates and (not dates[key][2] or r["maturityDate"][:10] == dates[key][2]):
                par = sum(int(Decimal(r["totalParAwarded" + side + "OfOfferingAmount"] or "0"))
                          for side in ("Inside", "Outside"))
                awards[key] = (r["issueDate"][:10], par)
    except (OSError, ValueError, TypeError, KeyError):
        gaps.append("Auction results unavailable")
    report = Report(as_of=str(publication), coverage=". ".join(gaps))
    for key, (auction, day, mat) in dates.items():
        if not str(today - 4 * DAY) <= day <= str(today + 65 * DAY):
            continue
        _, term, style = key
        evidence = [("Quarterly financing statement", proposal)]
        known = publication
        if key in prior and prior[key][1] == day and prior[key][2] in (None, mat):
            known = earlier
            evidence.append(("Earlier calendar", previous))
        day, amount = awards.get(key, (day, sizes.get(key)))
        exact = key in awards
        if exact:
            evidence.append(("Treasury results archive", AWARDS))
        detail = {"linked": "inflation-linked", "floating": "floating-rate", "fixed": "fixed-rate"}[style]
        measure = ("Awarded face amount" if exact else "Planned face amount" if amount
                   else "Only the settlement date is on the calendar")
        report.rows.append(flow("us-issue:" + ":".join(key), day, "USD", "bond_settlement", "Treasury settlement",
                                "Bond buyers", TREASURY, f"Buyers pay for {term} {detail} United States government debt.",
                                schedule_url, "Treasury auction calendar", amount=amount, estimate=bool(amount and not exact),
                                note=f"{measure}. Cash paid includes any adjustments. Overseas purchases are undisclosed.",
                                reason="Buyers can use existing dollars.", status="certain" if exact else "expected",
                                public=known, by=True, other=evidence))
    return report


def allocations(get):
    link = re.search(r"(/system/files/\d+/[\w-]+-IC-Coupons\.xls)\b", text(get(INVESTORS)))
    url = HOME + link[1]
    sheet = xlrd.open_workbook(file_contents=get(url)).sheet_by_index(0)
    require("Foreign" in sheet.cell_value(3, 12) and "Total" in sheet.cell_value(3, 5), "allocation headings")
    result = defaultdict(list)
    for i in range(4, sheet.nrows):
        row = sheet.row_values(i)
        if re.fullmatch(r"912[A-Z0-9]{6}", str(row[3])):
            result[row[3]].append((row[5], row[12]))
    require(result, "empty allocations")
    return url, result


def retirements(snapshot, today, get):
    import pyarrow.parquet as parquet

    def data(suffix, fields):
        raw = io.BytesIO(get(RETIREMENTS + suffix + ".parquet"))
        table = parquet.read_table(raw, columns=fields.split(), use_threads=False)
        require(0 < table.num_rows < 1e6, "unexpected retirement table")
        return table.to_pylist()

    days = {}
    for op in data("", "operation_date settlement_date par_accepted"):
        if snapshot < op["settlement_date"].date() <= today:
            days[op["operation_date"].date()] = Decimal(str(op["par_accepted"]))
    by_day = defaultdict(Decimal)
    retired = defaultdict(Decimal)
    for r in data("_security_details", "operation_date cusip_nbr par_amt_accepted"):
        d = r["operation_date"].date()
        if d in days and r["par_amt_accepted"] is not None:
            n = Decimal(str(r["par_amt_accepted"]))
            by_day[d] += n
            retired[r["cusip_nbr"]] += n
    require(all(by_day[d] == n for d, n in days.items()), "retired par mismatch")
    return retired, max(days, default=snapshot)


def overseas_fraction(lines, shares):
    """Apply each security's auction share to the cash still outstanding after retirements."""
    foreign = total = 0
    for code, _, cash, _ in lines:
        issues = shares.get(code)
        if not cash or not issues or not all(isinstance(p, (int, float)) and p > 0 and
                                               isinstance(v, (int, float)) and 0 <= v <= p for p, v in issues):
            return None
        fraction = sum(v for _, v in issues) / sum(p for p, _ in issues)
        foreign += fraction * float(cash)
        total += float(cash)
    return foreign / total if foreign else None


def service(today, get):
    raw = json.loads(get(STOCK))["data"]
    bonds = {x["security_class2_desc"]: x for x in raw
             if x["outstanding_amt"] != "null" and re.fullmatch(r"912[A-Z0-9]{6}", x["security_class2_desc"])
             and x["security_class1_desc"] in ("Notes", "Bonds", "Floating Rate Notes", "Inflation-Protected Securities")}
    dates = {r["record_date"] for r in bonds.values()}
    require(len(dates) == 1 and len(bonds) > 200, "invalid debt register")
    close = date.fromisoformat(dates.pop())
    require(today - 52 * DAY <= close <= today, "superseded debt register")
    retired, through = retirements(close, today, get)
    investor_url, shares = allocations(get)
    groups = defaultdict(list)
    for code, r in bonds.items():
        issue, maturity = (date.fromisoformat(r[k]) for k in ("issue_date", "maturity_date"))
        if maturity < today - 12 * DAY:
            continue
        par = Decimal(r["outstanding_amt"]) * 1_000_000 - retired[code]
        require(par > 0, "negative face")
        indexed = r["security_class1_desc"] == "Inflation-Protected Securities"
        floating = r["security_class1_desc"] == "Floating Rate Notes"
        if maturity <= today + 65 * DAY:
            kind = "linked_redemption" if indexed else "redemption"
            groups[following(maturity, "USD"), kind].append((code, issue, None if indexed else par, 1))
        for j in range(1, 5):
            md = r[f"interest_pay_date_{j}"]
            if md == "null":
                continue
            month, day = map(int, md.split("/"))
            for d in calendar_days(today, [month], day):
                if month == 2 and day == 28 and maturity.day == calendar.monthrange(maturity.year, maturity.month)[1]:
                    d = d.replace(day=calendar.monthrange(d.year, 2)[1])
                if issue < d <= maturity:
                    rate = None if indexed or floating else Decimal(r["interest_rate_pct"]) / 200
                    kind = "coupon" if rate else "variable_coupon"
                    groups[following(d, "USD"), kind].append((code, issue, par * rate if rate else None, rate))
    result = Report(as_of=str(close))
    for (day, kind), lines in groups.items():
        basis = f"Debt outstanding at {close}, less repurchases through {through}."
        other = [("Statement archive", STOCK), ("Repurchases by security", RETIREMENTS + "_security_details.parquet"),
                 ("Operation totals", RETIREMENTS + ".parquet")]
        proxy = overseas_fraction(lines, shares)
        if proxy:
            basis += (" Our estimate uses each bond’s original overseas auction share, weighted by the "
                      "payment still due. Actual holdings can change.")
            other.append(("Treasury investor allotments", investor_url))
        legs = [(issued, cash) for _, issued, cash, _ in lines]
        result.rows.append(debt("us", day, "USD", kind, TREASURY, STATEMENT, "Treasury monthly statement",
                                legs, basis, other=other, share=proxy))
    return result


def bond_repurchases(today, get):
    """Only the settlement. An announced ceiling is never a paid amount."""
    import pyarrow.parquet as parquet

    menu = text(get(QRA))
    path = re.search(r"(/system/files/\d+/[\w-]*[Bb]uyback[\w-]*\.xml)", menu)
    href = HOME + path[1]
    cal = xml(get(href))
    published, _ = schedule(get(HOME + re.search(r"(/system/files/\d+/TentativeAuctionScheduleQ\d{5}\.xml)", menu)[1]))
    timetable = cal.findall("BuybackCalendarDate")
    require(timetable and published <= today, "no bond repurchase calendar")
    data = parquet.read_table(io.BytesIO(get(RETIREMENTS + ".parquet")),
                              columns=["operation_date", "settlement_date", "par_accepted"], use_threads=False)
    actual = {r["operation_date"].date().isoformat(): (str(r["settlement_date"].date()), r["par_accepted"])
              for r in data.to_pylist()}
    result = Report(as_of=str(published))
    for entry in timetable:
        op, due = (entry.findtext(k) for k in ("OperationDate", "SettlementDate"))
        if not str(today - 3 * DAY) <= due <= str(today + 65 * DAY):
            continue
        due, amount = actual.get(op, (due, None))
        if amount == 0:
            continue
        cap = number(entry.findtext("MaximumPurchaseAmountDollars"))
        note = ("Face amount accepted. Final cash depends on the bonds delivered." if amount else
                f"The operation on {op} has a face limit of {cap:,} dollars. Final purchases can be smaller or zero.")
        result.rows.append(flow("us-repurchase:" + op, due, "USD", "bond_repurchase",
                                "Treasury bond repurchase", TREASURY, "Bond sellers",
                                f"{TREASURY} plans to pay for bonds it buys back on {op}.", href, "Treasury schedule",
                                amount=amount, note=note, reason="Sellers may keep the dollars.",
                                status="certain" if amount else "expected", public=published, by=True,
                                other=[("Results archive", RETIREMENTS + ".parquet")] if amount else []))
    return result
