"""Rebuild the dated Norway ledger from compact official source evidence.

python prepare_norway.py --input norway_input.csv --out notices.csv
Optional --api PATH checks the saved rows against a fresh local ANN_FX_SPU CSV.
The CSV input contains the bank's Norwegian SDMX rows in published column order,
plus verbatim monthly terms (whitespace normalized), press URLs and clocks.
No market data or network access. Non-calendar corrections become separate rows.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import re
from datetime import date, timedelta
from pathlib import Path

from dateutil.easter import easter

API = "https://data.norges-bank.no/api/data/ANN_FX_SPU?format=csv&locale=no"
TABLE = "https://www.norges-bank.no/en/topics/statistics/foreign-exchange-transactions-daily/"
CLOCK = "https://www.norges-bank.no/en/topics/liquidity-and-markets/faq-exchange-transactions/"
ANNUAL = {
    "1999": "https://www.norges-bank.no/globalassets/upload/import/english/publications/annual_report/1999/ar-1999.pdf?v=09032017122116",
    "2000": "https://www.norges-bank.no/globalassets/upload/import/english/publications/annual_report/2000/ar-2000.pdf?ft=.pdf&v=09032017122116",
    "2001": "https://www.norges-bank.no/globalassets/upload/publikasjoner/arsberetning/2001/hele-2001.pdf?v=09032017122447",
    "2002": "https://www.norges-bank.no/globalassets/upload/publikasjoner/arsberetning/2002/hele-2002.pdf",
    "2003": "https://www.norges-bank.no/globalassets/upload/publikasjoner/arsberetning/2003/hele-2003.pdf?v=09032017122448",
}
REUTERS = (
    "https://github.com/damilare-osunleke/news_facts/blob/"
    "24b08d65483131b1647afbc53596f74ee5542edd/output/Norway.csv"
)
FIELDS = (
    "id,authority,currency,kind,sign,news,hour,zone,start,end,total,pace,pace_ccy,"
    "daily_m,motive,expected,stopped_early,original,source,sentence,notes,"
    "month,prior_nok_m,prior_original,prior_source,delta_nok_m,change50,"
    "time_basis,announced_range_basis,official_link,secondary_check,"
    "release_class,firm_news,date_basis,date_conflict,api_news,api_start,"
    "api_mismatch,government_nok_m,funding_nok_m,net_nok_m,prior_id,"
    "estimated_days,replaced_on,ex_post_end,ex_post_skip,ex_post_source,fetched"
).split(",")


def workdays(ym, first=1, last=None):
    """Expected Oslo sessions, matching the QuantLib Norway calendar (1.44).
    https://github.com/lballabio/QuantLib/blob/ab4cb476d35f7275834bc05b47d1324403d1823b/ql/time/calendars/norway.cpp
    """
    y, m = map(int, ym.split("-"))
    fixed = {(1, 1), (5, 1), (5, 17), (12, 25), (12, 26)}
    if y >= 2002:
        fixed.add((12, 24))
    days = (date(y, m, i) for i in range(first, (last or calendar.monthrange(y, m)[1]) + 1))
    return [
        d
        for d in days
        if d.weekday() < 5 and (m, d.day) not in fixed and (d - easter(y)).days not in (-3, -2, 1, 39, 50)
    ]


def month_before(month):
    return (date.fromisoformat(month + "-01") - timedelta(days=1)).isoformat()[:7]


def material_change(old, now):
    if old is None:
        return ""
    # A zero to nonzero change is a new start. A move to zero is a pause.
    if old == now:
        return "no"
    return "yes" if old * now <= 0 or 2 * abs(now - old) >= abs(old) else "no"


def parse_api(line):
    """The series signs are for foreign currency. Invert for demand for NOK."""
    fields = line.split(";")
    if len(fields) != 12 or fields[0:6] != ["FX_SPU", "Valutatransaksjoner", "0", "Null", "6", "Millioner"]:
        raise ValueError("ANN_FX_SPU series or units")
    _, _, _, _, _, _, news, level, valid, month, side, label = fields
    if (side, label) not in {("B", "Kjøp"), ("S", "Salg")} or not level.isdigit():
        raise ValueError("ANN_FX_SPU side or amount")
    value = int(level) * (1 if side == "S" else -1)
    start = valid[:10]
    if (
        valid != start + "T00:00:00"
        or month != start[:7]
        or news[:7] not in {month_before(month), month}
        or date.fromisoformat(news) > date.fromisoformat(start)
    ):
        raise ValueError("ANN_FX_SPU time fields")
    return news, start, month, value


def amounts(term):
    return [int(re.sub(r"[ ,]", "", n)) for n in re.findall(r"(\d+(?:[ ,]\d{3})*) million", term)]


def check_terms(month, government, terms, legs):
    """Independently compare the operative words with the official series."""
    funding = 0
    if month >= "2025-03":
        # Both legs are present in every recovered release from March 2025.
        gov, div = legs.split(". ", 1)
        if "sell foreign exchange" not in div or "dividends" not in div:
            raise ValueError("Missing distribution sale")
        (funding,) = amounts(div)
        if funding != (126 if month < "2026-03" else 124):
            raise ValueError("Distribution schedule")
        if amounts(gov) != [abs(government)] or ("will sell" in gov) != (government > 0):
            raise ValueError("Gross government transaction")
        net = government + funding
        if (
            amounts(terms) != [abs(net)]
            or ("daily net sales" in terms) != (net > 0)
            or ("daily net purchases" in terms) != (net < 0)
        ):
            raise ValueError("Press release net amount or side")
    elif terms:
        if government == 0:
            if not re.search(r"\b(not|no|ikke|ikkje|zero)\b", terms):
                raise ValueError("Missing zero notice")
        else:
            side = r"\b(sell|sales?|selje)\b" if government > 0 else r"\b(purchases?|kjøpe)\b"
            if not re.search(side, terms) or amounts(terms)[-1:] != [abs(government)]:
                raise ValueError(f"Press release mismatch {month}")
    return funding


def resolve_clock(doc, api_news, is_revision):
    if doc["press_day"]:
        if not doc["press_url"].startswith("https://www.norges-bank.no/"):
            raise ValueError("Expected original Norges Bank notice")
        day, hour = doc["press_day"], doc["press_time"]
        if day == "1999-03-25":
            return day, "", "archive shows 00:00, actual time unknown"
        if hour == "10:37":
            return day, hour, "correction adding December end, initial time unknown"
        if not re.fullmatch(r"\d\d:\d\d", hour):
            raise ValueError("Publication time missing")
        return day, hour, "Norwegian press timestamp" if doc["clock_url"] else "published press timestamp"
    if is_revision:
        return api_news, "", "unscheduled revision, unknown time"
    return api_news, "10:00", "scheduled only, see bank FAQ"


def motive(ym, revision):
    if revision:
        return {
            "2003-05": "Lower forecast of Petroleum Fund allocation in revised budget",
            "2008-10": "Reduced monthly allocation to the Government Pension Fund Global",
            "2020-03": "Fiscal response to COVID-19, higher spending and lower revenue",
            "2020-11": "Reduced transfers from the Government Pension Fund Global",
            "2021-11": "Higher petroleum cash flow reduced the required transfer",
        }[ym]
    if ym >= "2026-03":
        return "Fiscal conversion plus funding of government dividends and interest"
    if ym >= "2025-03":
        return "Fiscal conversion plus funding of government dividends"
    return "Petroleum revenue conversion for government spending or foreign saving"


def make_row(doc, prior):
    api_news = api_start = ""
    if doc["api_row"]:
        api_news, api_start, ym, government = parse_api(doc["api_row"])
        valid = api_start
        role = "revision" if prior and prior["month"] == ym else "monthly"
    else:
        if prior or doc["press_day"] != "1999-03-25" or "2-6 billion" not in doc["other_terms"]:
            raise ValueError("Unidentified non-series event")
        ym, government, valid, role = "1999-03", -20, "1999-03-25", "restart"
    rev = role == "revision"
    news, hour, time_basis = resolve_clock(doc, api_news, rev)
    original = bool(doc["press_day"])
    if date.fromisoformat(news) > date.fromisoformat(valid):
        raise ValueError("Announcement after start")
    if original and not doc["terms"]:
        raise ValueError("Missing primary terms")
    if original and role != "restart":
        m = int(ym[5:])
        norwegian = (
            "na januar februar mars april mai juni juli august september oktober november desember".split()[
                m
            ]
        )
        headline = doc["headline"].lower()
        if calendar.month_name[m].lower() not in headline and norwegian not in headline:
            raise ValueError("Headline month disagrees with announcement series")
    if api_news and original and news != api_news:
        if not (ym.endswith("-01") and news[:7] == api_news[:7] and news < api_news):
            raise ValueError("Unexpected notice-date conflict")
    funding = check_terms(ym, government, doc["terms"], doc["other_terms"])
    net = government + funding
    sign = (net > 0) - (net < 0)
    terms = doc["terms"] + " " + doc["other_terms"]
    cutoff = None
    if ym.endswith("-12") and net and original:
        match = re.search(r"(\d{1,2})(?:th|\.)? (?:of )?(?:December|desember)", terms)
        if not match:
            raise ValueError(f"December cut-off missing {ym}")
        cutoff = int(match[1])
    days = workdays(ym, int(valid[-2:]), cutoff)
    first, last = days[0].isoformat(), days[-1].isoformat()
    if cutoff and int(last[-2:]) != cutoff:
        raise ValueError("Stated end is not an Oslo session")
    conflict = date.fromisoformat(news) not in workdays(news[:7])
    note = []
    if not original:
        note.append("Official dated announcement series only. Press text not recovered.")
    if conflict:
        note.append("API news date fell on Good Friday. Actual publication unresolved.")
    if not original and ym.endswith("-01"):
        note.append("Year-end API day unverified. Some later January notices were issued earlier.")
    if api_news and news != api_news:
        note.append(f"Published {news}, earlier than API {api_news}.")
    if valid != first:
        note.append(f"Official validity {valid} rolled to first open Oslo day.")
    if not net:
        note.append("Zero-flow policy window. Only the signed change is directional.")
    if rev:
        note.append("Intramonth revision. Prior is the pace it replaced.")
    if funding:
        note.append(f"Government {government:+} plus funding {funding:+} = net {net:+}m NOK/day.")
    if role == "restart":
        note.append("Same-day restart. Bank reserved the right to skip days.")
    if ym == "2000-01":
        note.append("No dated December 1999 notice. Retrospective pace omitted from delta.")
    if ym == "2017-12":
        note.append("Reissue added 15 December cut-off omitted in earlier notice.")
    if ym == "2020-03" and rev:
        note.append("Fiscal operation separate from discretionary market intervention.")
    if ym == "2022-09":
        note.append("Reuters reported the DNB forecast on the day. Excluded as a pre-event feature.")
    if doc["clock_url"]:
        note.append("Norwegian notice confirms publication time.")
    source = doc["press_url"] or API
    volume = f"~{len(days) * abs(net)}m NOK ({len(days)} estimated Oslo days)" if net else "0 NOK"
    if role == "restart":
        volume += ". 1999 plan NOK 2–6bn"
    continuous = prior and prior["month"] in {ym, month_before(ym)}
    old = prior["net_nok_m"] if continuous else None
    if old is not None and prior["news"] >= news:
        raise ValueError("Noncausal prior")
    risk = (
        "DNB forecast NOK 2500m/day of NOK sales, consensus unknown"
        if ym == "2022-09"
        else (
            "unscheduled, expectation unknown"
            if rev or role == "restart"
            else "scheduled release, amount expectation unknown"
        )
    )
    start_basis = "Stated restart" if role == "restart" else "API valid from"
    if first != valid:
        start_basis += ", next Oslo session"
    end_basis = "stated cut-off" if cutoff else "estimated last Oslo session"
    return dict(
        id="NO" + ym.replace("-", "") + ("R" if rev else ""),
        authority="Norges Bank",
        currency="NOK",
        kind="spot",
        sign=sign,
        news=news,
        hour=hour,
        zone="Europe/Oslo",
        start=first,
        end=last,
        total=volume,
        pace=f"{'buy' if net > 0 else 'sell'} NOK {abs(net)}m/day" if net else "flat NOK 0",
        pace_ccy="NOK",
        daily_m=abs(net),
        motive=motive(ym, rev),
        expected=risk,
        stopped_early="unknown",
        original="yes" if original else "no",
        source=source,
        sentence=doc["terms"] or doc["api_row"],
        notes=" ".join(note),
        month=ym,
        prior_nok_m=old,
        prior_original=prior["original"] if continuous else "",
        prior_source=prior["source"] if continuous else "",
        delta_nok_m=net - old if old is not None else None,
        change50=material_change(old, net),
        time_basis=time_basis,
        announced_range_basis=start_basis + ", " + end_basis,
        official_link=source,
        secondary_check=(
            doc["clock_url"]
            or (
                REUTERS
                if ym == "2022-09"
                else ANNUAL["1999"]
                if role == "restart"
                else API
                if original
                else TABLE
            )
        ),
        release_class=role,
        firm_news="yes" if original else "no",
        date_basis="press issue" if original else "ANN_FX_SPU TIME_PERIOD",
        date_conflict="yes" if conflict else "no",
        api_news=api_news,
        api_start=api_start,
        api_mismatch=("yes" if api_news != news else "no") if original and api_news else "",
        government_nok_m=government,
        funding_nok_m=funding,
        net_nok_m=net,
        prior_id=prior["id"] if continuous else "",
        estimated_days=len(days),
        replaced_on="",
        ex_post_end="",
        ex_post_skip="",
        ex_post_source="",
        fetched=doc["fetched"],
    )


def hindsight(rows):
    """Audit-only fields. Never rewrite initial exposure with later information."""
    for k, row in enumerate(rows):
        ym = row["month"]
        if row["release_class"] == "revision":
            prev = rows[k - 1]
            last = max(d.isoformat() for d in workdays(ym) if d.isoformat() < row["start"])
            prev["notes"] += " Original pace superseded. Ex-post fields are audit only."
            prev["notes"] = prev["notes"].strip()
            prev.update(
                replaced_on=row["start"],
                ex_post_end=last,
                stopped_early="yes",
                ex_post_source=row["source"],
            )
        if ym in {"2000-12", "2001-12", "2002-12"}:
            annual = ANNUAL[ym[:4]]
            last = workdays(ym)[-4] if ym == "2000-12" else workdays(ym, last=23)[-1]
            row.update(ex_post_end=last.isoformat(), ex_post_source=annual)
            row["notes"] += " Annual report records a year-end pause, announcement end unknown."
        if ym in {"2001-04", "2002-03"}:
            exception = (easter(int(ym[:4])) - timedelta(days=4)).isoformat()
            row.update(ex_post_skip=exception, ex_post_source=ANNUAL[ym[:4]])
            if row["end"] == exception:
                row.update(ex_post_end=workdays(ym)[-2].isoformat())
        if ym == "2003-05" and row["release_class"] == "revision":
            row["ex_post_source"] = ANNUAL["2003"]


def build(path):
    result = []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for doc in csv.DictReader(f):
            result.append(make_row(doc, result[-1] if result else None))
    monthly = [r["month"] for r in result if r["release_class"] == "monthly"]
    if monthly != [f"{y}-{m:02}" for y in range(2000, 2027) for m in range(1, 13)]:
        raise ValueError("Incomplete monthly chronology")
    if len(result) != len({r["id"] for r in result}) or len(result) != 330:
        raise ValueError("Missing or duplicate revision or restart")
    hindsight(result)
    return result


def validate_api(input_path, api_path):
    """Optional byte-independent check against a locally supplied official export."""
    with input_path.open(encoding="utf-8-sig") as f:
        saved = [parse_api(r["api_row"]) for r in csv.DictReader(f) if r["api_row"]]
    with api_path.open(encoding="utf-8-sig") as f:
        raw = list(csv.reader(f, delimiter=";"))
    actual = [parse_api(";".join(r)) for r in raw[1:] if r and r[9] <= "2026-12"]
    if saved != actual:
        raise ValueError("The bank export differs from the recorded vintage")


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path(__file__).with_name("norway_input.csv"))
    p.add_argument("--api", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.api:
        validate_api(args.input, args.api)
    rows = build(args.input)
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    run()
