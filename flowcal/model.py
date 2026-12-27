"""Payment conventions shared by the readers and the publisher. No prices in rows."""
from __future__ import annotations

import csv
import json
import math
import re
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

HERE = Path(__file__).parent
SGT = ZoneInfo("Asia/Singapore")
NY = ZoneInfo("America/New_York")
DAY = timedelta(days=1)
TURNOVER = json.loads((HERE / "bis2025.json").read_text())
PAST = json.loads((HERE / "past.json").read_text())
BIS = "https://www.bis.org/publications/202509-commentary-otc-derivatives.pdf"
ZONES = {
    "JPY": "Asia/Tokyo", "KRW": "Asia/Seoul", "TWD": "Asia/Taipei", "IDR": "Asia/Jakarta", "HKD": "Asia/Hong_Kong",
    "CNH": "Asia/Hong_Kong", "INR": "Asia/Kolkata", "SGD": "Asia/Singapore", "PHP": "Asia/Manila", "THB": "Asia/Bangkok",
    "USD": "America/New_York", "CAD": "America/Toronto", "GBP": "Europe/London", "CHF": "Europe/Zurich",
    "EUR": "Europe/Berlin", "AUD": "Australia/Sydney", "NZD": "Pacific/Auckland", "SEK": "Europe/Stockholm",
    "RUB": "Europe/Moscow", "NOK": "Europe/Oslo", "BRL": "America/Sao_Paulo", "MXN": "America/Mexico_City",
}
FOREIGN = {"company", "exchange", "press estimate", "our estimate", "not known"}
UNITS = {"units": 1, "thousands": 1000, "millions": 1_000_000, "billions": 1_000_000_000}


def number(value, unit="units"):
    """Scale the publisher's stated units exactly once. Unknown cash stays null."""
    if value in (None, "", "not published"):
        return None
    n = float(str(value).replace(",", "")) * UNITS[unit]
    if not 0 < n < 1e18 or not math.isfinite(n):
        raise ValueError("invalid cash")
    return int(n) if n.is_integer() else n


def iso(d):
    return date.fromisoformat(str(d)).isoformat()


def stamp(now):
    return now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def business(d):
    return d.weekday() < 5 and (d.month, d.day) not in ((1, 1), (12, 25))


def last_close(now):
    local = now.astimezone(NY)
    d = local.date() - (DAY if local.hour < 17 else timedelta())
    while not business(d):
        d -= DAY
    return d


def website(s):
    u = urlsplit(s)
    if (u.scheme != "https" or not u.hostname or u.username or u.password or u.port
            or re.search(r"[\s\\\x00-\x1f]", s)):
        raise ValueError("invalid source link")
    return s


def singapore(day, zone, clock=None):
    # A day-only notice has no timestamp. Show both possible Singapore
    # business dates if the local working day crosses midnight there.
    at = [time.fromisoformat(clock)] * 2 if clock else [time(9), time(17)]
    return tuple(str(datetime.combine(day, t, ZoneInfo(zone)).astimezone(SGT).date()) for t in at)


def flow(key, day, currency, kind, name, payer, recipient, event, url, publisher, *,
         amount=None, estimate=False, share=None, basis="not known", note="", side="unknown", reason="",
         status="certain", public=None, by=False, other=(), zone=None, clock=None, timing="", fixed_usd=None,
         prior=None, reference=None):
    """A stable key identifies a payment even if its day changes. share is a fraction."""
    day = date.fromisoformat(str(day))
    start, end = singapore(day, zone or ZONES[currency], clock)
    if not re.fullmatch(r"[\w:./-]+", key) or currency not in ZONES or not all((payer, recipient, event, url, publisher, reason)):
        raise ValueError("incomplete flow")
    if side not in ("buys", "sells", "unknown") or status not in ("certain", "expected", "estimated"):
        raise ValueError("direction or date")
    amount, fixed_usd, share = number(amount), number(fixed_usd), number(share)
    if basis not in FOREIGN or (share is None) != (basis == "not known"):
        raise ValueError("missing foreign basis")
    if share and (share > 1 or not note or not (amount or fixed_usd)):
        raise ValueError("unbacked foreign amount")
    if public and iso(public) > str(day):
        raise ValueError("publication after payment")
    if prior:  # For an annual forecast, only last year's cash is allowed.
        if kind != "dividend" or not prior.get("amount") or iso(prior["date"])[:4] != str(day.year - 1):
            raise ValueError("forecast needs prior payment")
        if amount or share or fixed_usd or status != "expected":
            raise ValueError("no current cash on forecasts")
        prior = {"date": iso(prior["date"]), "amount": number(prior["amount"])}
    return dict(id=key, date=str(day), sg_date=start, sg_end=end, currency=currency, kind=kind, name=name,
                payer=payer, recipient=recipient, event=event, side=side, reason=reason, amount=amount,
                estimate=bool(estimate), fraction=share, foreign_basis=basis, note=note,
                status=status, first_public=iso(public) if public else None, known_by=bool(public and by),
                url=website(url), publisher=publisher, links=[[label, website(href)] for label, href in other],
                timing=timing or "The exchange day is open. Holders may keep the money or have hedged already.",
                prior=prior, fixed_usd=fixed_usd, reference=reference)


def dividend(key, day, currency, name, url, publisher, **fields):
    fields.setdefault("side", "sells")
    fields.setdefault("reason", "Overseas holders may sell local cash to send it home.")
    fields.setdefault("timing", "Conversion can follow payment. The day and the amount exchanged are open.")
    return flow(key, day, currency, "dividend", name, name, "Shareholders", f"{name} pays a cash dividend.",
                url, publisher, **fields)


def hand(today, path=HERE / "dates.csv"):
    result = []
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if not r["owner"] or iso(r["review"]) < iso(r["checked"]) or iso(r["checked"]) > str(today):
                raise ValueError("check owner and review date")
            row = flow(r["id"], r["date"], r["currency"], r["kind"], r["name"], r["payer"], r["recipient"],
                       r["event"], r["url"], r["publisher"], amount=r["amount"], estimate=r["estimate"] == "yes",
                       share=r["fraction"], basis=r["foreign_basis"], note=r["note"], side=r["side"], reason=r["reason"],
                       status=r["status"], public=r["first_public"], by=r["known_by"] == "yes",
                       other=json.loads(r["links"] or "[]"), zone=r["zone"] or None, clock=r["clock"] or None,
                       timing=r["timing"],
                       fixed_usd=r["fixed_usd"], prior=json.loads(r["prior"] or "null"), reference=r["reference"] or None)
            if r.get("milestone") or r.get("milestone_text"):
                if iso(r["milestone"]) >= row["date"] or not r["milestone_text"]:
                    raise ValueError("an earlier funding or conversion day needs an explanation")
                row.update(milestone=r["milestone"], milestone_text=r["milestone_text"])
            row.update(checked=r["checked"], owner=r["owner"], review=r["review"])
            result.append(row)
    return result


def cases(row, denominator, usd, foreign):
    """Descriptions of C29 days only. No inferred hit when direction is unknown."""
    if not denominator or not usd or row["prior"]:
        return None
    # Where C29 only observed gross cash (especially sovereign debt), match
    # gross against gross. Never mix the two definitions within a comparison.
    for pop, cash in (("foreign", foreign), ("gross", usd)):
        if cash:
            pct = cash * 100 / denominator
            bucket = sum(pct >= edge for edge in (.1, 1, 10, 100))
            past = PAST.get(f"{row['currency']}/{row['kind']}/{pop}/{bucket}")
            if past:
                break
    else:
        return None
    match = {"buys": past["up"], "sells": past["down"], "unknown": None}[row["side"]]
    return dict(count=past["n"], aligned=match, typical=past["typical"], size=pop,
                band=["below 0.1%", "0.1% to 1%", "1% to 10%", "10% to 100%", "100% or more"][bucket])


def size(row, conversions):
    """Amounts are in units throughout. Do not serialise the conversion rates."""
    c = row["currency"]
    legs = TURNOVER.get("CNY" if c == "CNH" else c)
    normal = sum(legs) * 1_000_000 if legs else None
    rate, when, source = conversions.get(c, (None, None, None))
    if c == "USD" or row["fixed_usd"]:
        rate, when, source = 1, None, None
    usd = row["fixed_usd"] or (round(row["amount"] * rate, 2) if row["amount"] and rate else None)
    foreign = round(usd * row["fraction"], 2) if row["fraction"] and usd else None
    if usd == 0 or foreign == 0:
        raise ValueError("cash below rounding precision")
    return dict(row, usd=usd, conversion_date=when if usd else None, conversion_source=source if usd else None,
                foreign_usd=foreign, normal_usd=normal,
                pct=100 * foreign / normal if normal and foreign and not row["prior"] else None,
                past=cases(row, normal, usd, foreign))
