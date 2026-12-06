"""US Treasury five- and ten-year on-the-run notes from dated FedInvest EOD clean prices."""

import json
import re
import time
from calendar import monthrange
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET

import QuantLib as ql
import requests
from dateutil.relativedelta import relativedelta
from scipy.optimize import brentq

from hybrid.transport import SHARED

from .chart_archive import atomic_bytes, private_dir

BASE = "https://www.treasurydirect.gov/GA-FI/FedInvest/"
AUCTIONS = "https://www.treasurydirect.gov/TA_WS/securities/search"
MAX_ISSUE_AGE = {5: 34, 10: 100}  # Monthly 5Y and quarterly 10Y original issues.


def _coupon_yield(rate, maturity, settlement, price):
    """Bond-equivalent annual YTM in percent, regular semiannual coupons ACT/ACT.

    TreasuryDirect's EODPrice excludes accrued interest. Coupon days are the
    unadjusted contractual dates, retaining month end when the note matures EOM.
    """
    coupon = 100 * rate / 2
    eom = maturity.day == monthrange(maturity.year, maturity.month)[1]
    k, previous, following = 0, maturity, None
    while previous > settlement:
        following = previous
        k += 1
        previous = maturity - relativedelta(months=6 * k)
        if eom:
            previous = previous.replace(
                day=monthrange(previous.year, previous.month)[1]
            )
    if following is None or price <= 0:
        raise ValueError("Invalid note price or payment schedule")
    fraction = (following - settlement).days / (following - previous).days
    dirty = price + coupon * (1 - fraction)

    def residual(yield_pct):
        period = 1 + yield_pct / 200
        return (
            sum(coupon / period ** (fraction + i) for i in range(k))
            + 100 / period ** (fraction + k - 1)
            - dirty
        )

    return brentq(residual, -10, 50)


def _timeout(deadline):
    budget = min(SHARED.remaining(), deadline - time.monotonic())
    if budget < 1:
        raise TimeoutError("TreasuryDirect source budget expired")
    return min(10, budget / 2), min(18, budget / 2)


def _price(session, day, issue, calendar, deadline):
    r = session.get(BASE + "selectSecurityPriceDate", timeout=_timeout(deadline))
    r.raise_for_status()
    csrf = re.search(r'name="_csrf"\s+value="([^"]+)"', r.text)
    if not csrf:
        raise ValueError("Missing TreasuryDirect price request form")
    r = session.post(
        BASE + "securityPriceDetail",
        data={
            "priceDateDay": day.day,
            "priceDateMonth": day.month,
            "priceDateYear": day.year,
            "fileType": "xml",
            "xml": "XML FORMAT",
            "_csrf": csrf[1],
        },
        headers={"Referer": r.url},
        timeout=_timeout(deadline),
    )
    r.raise_for_status()
    if len(r.content) > 2_000_000 or not r.content.lstrip().startswith(b"<?xml"):
        raise ValueError("Unexpected TreasuryDirect response")
    matches = [
        s
        for s in ET.fromstring(r.content).findall(".//Security")
        if s.findtext("Cusip") == issue["cusip"]
        and s.findtext("PriceDate") == day.isoformat()
        and s.findtext("SecurityType") == "MARKET BASED NOTE"
    ]
    if len(matches) != 1:
        raise ValueError("Missing unique dated TreasuryDirect note")
    security = matches[0]
    maturity = datetime.strptime(security.findtext("MaturityDate"), "%m/%d/%Y").date()
    rate = float(security.findtext("Rate"))
    if (
        maturity.isoformat() != issue["maturityDate"][:10]
        or abs(rate * 100 - float(issue["interestRate"])) > 1e-7
    ):
        raise ValueError(
            "TreasuryDirect auction and pricing files disagree on note identity"
        )
    settled = calendar.advance(ql.Date.from_date(day), 1, ql.Days).to_date()
    return _coupon_yield(rate, maturity, settled, float(security.findtext("EODPrice")))


def observed(root, start, end, *, tenor):
    maximum_age = MAX_ISSUE_AGE[tenor]
    label = f"US Treasury FedInvest on-the-run {tenor}Y note"
    term = f"{tenor}-Year"
    # A cold chart can begin with the available recent dates. Do not substitute
    # fitted par-history for this individual security or download years of XML per run.
    if end < start:
        return {}, {"provider": label}
    deadline = time.monotonic() + 55
    first = max(start, end - timedelta(days=21))
    calendar = ql.UnitedStates(ql.UnitedStates.GovernmentBond)
    directory = private_dir(root / "raw" / "fed-invest")
    stamped = directory / f"nominal-{tenor}y-eod-v1.json"
    values = {}
    if stamped.is_file():
        cached = json.loads(stamped.read_bytes())
        if cached.get("tenor") != tenor or not isinstance(cached.get("dates"), dict):
            raise ValueError("FedInvest private archive has inconsistent note identity")
        values = cached["dates"]
    days = [
        d.to_date()
        for d in calendar.businessDayList(
            ql.Date.from_date(first), ql.Date.from_date(end)
        )
    ]
    todo = [d for d in days if d.isoformat() not in values or d == end]
    if todo:
        with requests.Session() as session:
            params = {
                "format": "json",
                "type": "Note",
                "reopening": "No",
                "dateFieldName": "issueDate",
                "startDate": (first - timedelta(days=maximum_age + 7)).strftime(
                    "%m/%d/%Y"
                ),
                "endDate": end.strftime("%m/%d/%Y"),
                "pagesize": 100,
                "pagenum": 0,
            }
            res = session.get(AUCTIONS, params=params, timeout=_timeout(deadline))
            res.raise_for_status()
            payload = res.json()
            if not isinstance(payload, list) or len(payload) >= params["pagesize"]:
                raise ValueError(
                    "Incomplete TreasuryDirect nominal-note auction lookup"
                )
            notes = [
                s
                for s in payload
                if s["securityType"] == "Note"
                and s["originalSecurityTerm"] == term
                and s["securityTerm"] == term
                and s["floatingRate"] == "No"
                and s["inflationProtected"] == "No"
                and s["reopening"] == "No"
                and s["interestRate"]
            ]
            for day in reversed(todo):
                if min(SHARED.remaining(), deadline - time.monotonic()) < 1:
                    break
                # Do not take an old monthly / quarterly CUSIP
                # when an auction response has stopped updating.
                floor = (day - timedelta(days=maximum_age)).isoformat()
                eligible = [
                    s for s in notes if floor <= s["issueDate"][:10] <= day.isoformat()
                ]
                if eligible:
                    issue = max(eligible, key=lambda s: s["issueDate"])
                    try:
                        value = _price(session, day, issue, calendar, deadline)
                    except (requests.RequestException, ValueError, ET.ParseError):
                        continue
                    values[day.isoformat()] = {
                        "cusip": issue["cusip"],
                        "percent": value,
                    }
        if values:
            atomic_bytes(
                stamped,
                json.dumps(
                    {"tenor": tenor, "dates": values}, allow_nan=False, sort_keys=True
                ).encode(),
            )
    return {
        d: row["percent"]
        for d, row in values.items()
        if start.isoformat() <= d <= end.isoformat()
    }, {"provider": label}
