"""Dated issuer publications, public calendar snapshots and standing rules."""
from __future__ import annotations

import html
import re
from datetime import date, datetime

from schedule_core import ASOF, DAY, END, START, ZONES, cb_event, cpi_event, iso, local_date


def compact(text):
    return " ".join(text.split())


def plain(text):
    return compact(html.unescape(re.sub("<[^>]+>", " ", text)))


def parse_date(text, pattern="%B %d, %Y"):
    return datetime.strptime(text, pattern).date()


def c14(src, book):
    calendar = src.json("c14")
    pins = {i: datetime.fromisoformat(r["commit_utc"]) for i, r in enumerate(src.csv("c03_pins"), 2)}
    # C14 starts on UTC date + 1. C24 stamps issuer-local midnight, which
    # can precede a late UTC commit. Delay captures *and their revisions*.
    usable = {}
    for country, kind, first, day, label, key, retired in calendar["dates"]:
        if key.startswith("pin:"):
            cc = "EU" if country == "EA" else country
            local = local_date(cc, pins[int(key.split(":")[1])]) + DAY
            token = country, label, first
            usable[token] = max(usable.get(token, iso(first)), local)
    for country, kind, first, last in calendar["monitored"]:
        cc = "EU" if country == "EA" else country
        if kind == "meeting" and cc != "CN":
            book.cover(cb_event(cc), cc, first, last, "c14")
    for country, kind, known, day, label, key, retired in calendar["dates"]:
        cc = "EU" if country == "EA" else country
        # C14's known is first eligible day. C24 stores the publication day.
        day, known = iso(day), usable.get((country, label, known), iso(known)) - DAY
        if retired:
            retired = min(day, usable.get((country, label, retired), iso(retired)))
        scope, quality = 0, "verified"
        if kind == "meeting" and "speech" not in label and cc != "CN":
            event = cb_event(cc)
            if key == "AU-first-Tue":
                quality = "rule"
                if day < date(2008, 2, 1):
                    day += DAY  # Wednesday announcement slot before the 2008 change
        elif label == "US payrolls":
            event = "payrolls"
            scope = 45 if key.startswith("USNFP") else 14
        elif label in (country + " CPI", "EA HICP", "SE CPIF"):
            event = cpi_event(cc)
            scope = 14
        else:
            continue
        book.add(event, cc, day, "c14:" + key, known, retired, quality=quality, span=scope)


BLS_NOTICE = re.compile(
    r"(?:Consumer Price Index(?: data)?|Employment Situation)(?: news release)? "
    r"for \w+(?: 20\d\d)? (?:is|are) scheduled (?:to be (?:released|published)|for release) "
    r"on (\w+),? (\w+ \d{1,2})(?:, (20\d\d))?[, ]{0,4}(?:at )?8:30", re.I)


def bls(src, book):
    """Read the next announced date in each original document, never date[i+1]."""
    for key in src.keys("official_") + src.keys("earlier_empsit"):
        event = "us_cpi" if "cpi" in key else "payrolls"
        text = compact(src.text(key)).replace("Feb- ruary", "February")
        if key.startswith("official_"):
            day = parse_date(key[-12:-4], "%m%d%Y")
        else:
            day = parse_date(re.search(r"October \d+, 20\d\d", text[:700])[0])
        check = day.strftime("%B") + r" 0?" + str(day.day) + r",? *" + str(day.year)
        assert re.search(check, text[:1100], re.I), key
        book.add(event, "US", day, key)
        if key == "official_cpi_10242025.txt":
            # Funding lapse. No dated next-release sentence in this edition.
            assert not BLS_NOTICE.search(text)
            continue
        [(weekday, short, year)] = BLS_NOTICE.findall(text)
        nxt = parse_date(short + " " + (year or str(day.year)), "%B %d %Y")
        if nxt < day:
            nxt = nxt.replace(year=nxt.year + 1)
        assert weekday.lower() == nxt.strftime("%A").lower() and 10 <= (nxt - day).days <= 60
        book.add(event, "US", nxt, key, day, span=60)


def msci(src, book):
    """Effective close, not the publication date, price cut-off or next open."""
    for key in src.keys("earlier_20"):
        pairs = re.findall(r"Geneva, (\w+ \d+, 20\d\d).{10,270}close of (?:business on )?"
                           r"(\w+ \d+, 20\d\d)", compact(src.text(key)))
        [(published, effective)] = pairs
        when, day = parse_date(published), parse_date(effective)
        assert day.strftime("%Y-%m") == key[8:15] and 7 <= (day - when).days <= 31
        book.add("msci", "XX", day, key, when)
    # Standard global quarterly review cycle, including annual/semiannual reviews.
    assert sum(event == "msci" for event, cc, d in book.forward) == 19 * 4
    book.cover("msci", "XX", "2008-01-01", END, "earlier_20")


def treasury(src, book):
    """Quarterly refunding weeks only. Exclude intervening monthly reopenings."""
    body = src.text("treasuryremarks")
    items = re.findall(r"""<a\b[^>]*?href=['"]?([^ >"']+)[^>]*>(.*?)</a>""",
                       body[body.index("field--name-field-page-body"):], re.S | re.I)
    for i, (link, name) in enumerate(items[:108]):
        assert "Quarter" in name
        key = "tsy_" + link.split("/")[-1]
        body = src.text(key)
        text = plain(body[body.index("id=content-area"):]).replace("–", "-")
        header = re.search(r"(January|February|March|April|May|June|July|August|"
                           r"September|October|November|December) \d{1,2}, 20\d\d", text[:340])
        announced = parse_date(header[0])
        year, month = 2026 - i // 4, (4 - i % 4) * 3 - 1
        assert announced.year == year and announced.month in (month, month - 1)
        if year >= 2009:
            dates = re.findall(r"(10|30)-year (?:note|bond) will be auctioned.{0,95}?"
                               r"on (\w+),?\s*(\w+)\s*(\d{1,2})", text, re.I)
            assert len(dates) == 2, key
        else:
            sentence = re.search(r"be auctioned on a yield basis.{1,500}?respectively", text, re.I)[0]
            ordered = re.findall(r"((?:Mon|Tues|Wednes|Thurs|Fri)day),?\s*(\w+)\s*(\d{1,2})",
                                 sentence, re.I)
            if key == "tsy_po15":  # single month name, three days
                assert "on February 6, 7, and 8" in sentence
                ordered = [("Tuesday", "February", "6"), ("Wednesday", "February", "7"),
                           ("Thursday", "February", "8")]
            assert len(ordered) in (2, 3), (key, ordered)
            # Early statements list the securities and their dates in the same order.
            # 30y suspension from Nov 2001. Semiannual resumption in Feb 2006.
            has_long = (year, month) < (2001, 11) or year > 2006 or (year == 2006 and month in (2, 8))
            dates = [("10", *ordered[-1 - int(has_long)])]
            if has_long:
                dates.append(("30", *ordered[-1]))
        for term, weekday, m, d in dates:
            day = parse_date(f"{m} {d} {year}", "%B %d %Y")
            assert weekday == day.strftime("%A") and day.month == month
            assert 4 <= (day - announced).days <= 12
            quality = "rule" if key == "tsy_po749" else "verified"
            book.add("auction" + term, "US", day, key, announced, quality=quality)
    for term in ("10", "30"):
        book.cover("auction" + term, "US", START, END, "treasuryremarks")


def ecb(src, book):
    for key in src.keys("ecb_"):
        day = local_date("EU", src.commit(key))
        for record in src.text(key).split("BEGIN:VEVENT")[1:]:
            if "Day 1" in record:
                continue
            raw = re.search(r"DTSTART;VALUE=DATE:(\d{8})", record)[1]
            planned = parse_date(raw, "%Y%m%d")
            book.add("ecb", "EU", planned, key, day)
    # 2 June 2023 commit replaces the 1 February 2024 decision with 25 January.
    assert "20240125" in src.text("ecb_187e6058")
    book.retire("ecb", "EU", "2024-02-01", "2023-06-03")
    book.cover("ecb", "EU", "2022-08-03", END, "ecb_1977f815")


def lpr(src, book):
    from holidays import CN

    assert "每月20日（遇节假日顺延）9时30分" in src.text("cn_pinned")
    assert "调整为9:15" in src.text("lpr_20220120")
    assert "9:15调整为9：00" in src.text("lpr_20240722")
    workdays = CN(years=range(2019, 2028))
    for y in range(2019, 2028):
        for m in range(1, 13):
            if not (2019, 8) <= (y, m) <= (2027, 1):
                continue
            # The interbank fixing follows statutory make-up workdays too.
            d = date(y, m, 20)
            while not workdays.is_working_day(d):
                d += DAY
            # Apply each newly reported clock only to subsequent months.
            clock = "09:30" if d < date(2022, 2, 1) else (
                "09:15" if d < date(2024, 8, 1) else "09:00")
            known = max(date(2019, 8, 17), min(date(y - 1, 12, 31), ASOF))
            book.add("lpr", "CN", d, "cn_pinned", known, clock=clock, quality="rule")
    book.cover("lpr", "CN", "2019-08-20", END, "cn_pinned")


def gas(src, book):
    from holidays import US

    assert "released regularly on Thursdays, except for certain weeks with Federal holidays" in plain(
        src.text("eia_steoarchive"))
    assert "original time of 10:30 a.m." in plain(src.text("ng_20081218"))
    holidays = set(US(years=range(2002, 2028), observed=True))
    # An ad hoc day of mourning was announced in late December 2024.
    holidays.add(date(2025, 1, 9))
    special = {iso(a) + 6 * DAY: (iso(b), clock) for a, b, clock in
               src.json("eia_pinned")["exceptions"] if iso(b) > date(2026, 9, 30)}
    day = date(2002, 5, 16)
    while day <= END:
        first, last = day - 3 * DAY, day + 3 * DAY
        holiday_week = any(first + n * DAY in holidays for n in range(5))
        if day >= date(2026, 10, 1):
            # Posted schedule as of September, before the late December change.
            d, clock = special.get(day, (day, "10:30"))
            key = "eia_pinned" if day.year == 2026 else "eia_20261224"
            known = local_date("US", src.commit(key))
            book.add("eia_gas", "US", d, key, known, clock=clock)
            book.cover("eia_gas", "US", first, last, key)
        elif not holiday_week:
            # Keep the ordinary Thursday slot through the temporary 2008
            # clock delay. No issuer calendar-day change is inferred from it.
            known = max(date(2002, 5, 9), date(day.year - 1, 12, 31))
            book.add("eia_gas", "US", day, "eia_steoarchive", known, quality="rule")
            book.cover("eia_gas", "US", first, last, "eia_steoarchive")
        day += 7 * DAY
    # The archived correction is after the moved release. Keep the old notice
    # in earlier replays and put the realization in the separate archive.
    assert ["2026-12-18", "2026-12-23", "12:00"] in src.json("eia_20261224")["exceptions"]
    book.retire("eia_gas", "US", "2026-12-24", "2026-12-24")
    book.add("eia_gas", "US", "2026-12-23", "eia_20261224", clock="12:00")


def countries(src, book, names):
    for key in ("policy_nov", "policy_dec", "cpi_dec"):
        known = src.commit(key)
        for i, row in enumerate(src.csv(key), 2):
            cc = names.get(row["country"])
            if cc not in ZONES or cc == "HK" and key != "cpi_dec":
                continue
            if key == "cpi_dec":
                if row["indicator"] != "cpi_yoy" or cc == "EU":
                    continue
                day, clock = row["release_date"], row["release_time_local"]
                event = cpi_event(cc)
            else:
                if row["event_type"] != "policy decision" or cc == "CN":
                    continue
                day, clock = row["decision_date"], row["decision_time_local"]
                event = cb_event(cc)
            if day:
                book.add(event, cc, day, f"{key}:{i}", local_date(cc, known),
                         clock=clock[:5] or "", span=62)
