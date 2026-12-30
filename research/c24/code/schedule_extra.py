"""Earlier dated notices. Only extract forward references, never next observed dates."""
from __future__ import annotations

import csv
import io
import re
import subprocess
from datetime import UTC, date, datetime

from schedule_core import DAY, iso, local_date
from schedule_primary import compact, parse_date


def brazil(src, book):
    names = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
    for row in src.csv("br_copom_dates.csv"):
        number = int(row["minute"])
        book.add("local_cb", "BR", row["end_date"], f"br_copom_dates.csv:{number}")
        if not 42 <= number <= 199:
            continue
        # Portuguese minutes through June 2016 contain an explicit notice of
        # the next meeting. The first date is generally the presentation day.
        key = f"br_ata{number:03}.txt"
        text = compact(src.text(key))
        notice = re.search(r"volt(?:aria|ará) a (?:se reunir|reunir-se) em "
                           r"(\d{1,2})[º°]? de (\w+)(?: de (20\d\d))?", text, re.I)
        d, month, year = notice.groups()
        published = iso(row["publish_date"])
        nxt = date(int(year or published.year), names.index(month.lower()) + 1, int(d))
        if not year and nxt < published:
            nxt = nxt.replace(year=nxt.year + 1)
        if "dia seguinte" in text[notice.end():notice.end() + 175]:
            nxt += DAY
        assert 1 <= (nxt - published).days <= 75
        book.add("local_cb", "BR", nxt, key, published, span=75)


# EIA outlook edition -> explicit upcoming OPEC appointment.
STEO = {
    199911: 20000327, 200009: 20000910, 200101: 20010117, 200106: 20010703,
    200206: 20020626, 200209: 20020919, 200306: 20030611, 200309: 20030924,
    200312: 20040210, 200502: 20050316, 200610: 20061018, 200708: 20070911,
    200710: 20071205, 200811: 20081217, 200901: 20090315, 200905: 20090528,
    200906: 20090909, 200910: 20091222, 201001: 20100316, 201002: 20100317,
    201004: 20101014, 201711: 20171130,
}
# Chinese public wire archive. Key = dated file, one-based CSV row incl header.
NEWS = {
    (20190628, 7): 20190701, (20190912, 19): 20191204, (20200605, 286): 20200618,
    (20200910, 70): 20200917, (20201204, 186): 20210625, (20210304, 355): 20210406,
    (20210428, 386): 20210601, (20210902, 442): 20211004, (20211021, 341): 20211104,
    (20211105, 450): 20211202, (20220506, 476): 20220602, (20220626, 68): 20220630,
    (20220729, 445): 20220803, (20220927, 319): 20221005, (20221122, 347): 20221204,
    (20230519, 444): 20230603, (20230605, 325): 20231126, (20230930, 152): 20231004,
    (20231123, 339): 20231130, (20240104, 373): 20240201, (20240302, 153): 20240601,
    (20241003, 225): 20241201, (20241206, 422): 20241210, (20241211, 408): 20250528,
    (20250404, 317): 20250505, (20250529, 478): 20251130, (20250616, 323): 20250706,
    (20250729, 243): 20250803, (20250804, 451): 20250907, (20260202, 429): 20260301,
    (20260302, 528): 20260405, (20260406, 139): 20260607, (20260430, 56): 20260503,
    (20260608, 610): 20261129, (20260608, 628): 20260705,
}


def opec(src, book):
    dates = {parse_date(code, "%b%y").strftime("%Y%m"): parse_date(published, "%m/%d/%Y")
             for published, code in re.findall(
                 r'<td>\s*(\d+/\d+/\d{4})\s*</td>\s*<td><a class="ico_pdf" href="archives/(\w{3}\d\d)\.pdf"',
                 src.text("steo"))}
    for month, slot in STEO.items():
        key = f"outlook_{month}"
        text = subprocess.check_output(["pdftotext", "-f", "1", "-l", "11", "-layout", "-", "-"],
                                       input=src.body(key))
        day = iso(str(slot))
        assert re.search(day.strftime("%B ") + str(day.day) + r"\b", compact(text.decode()), re.I)
        book.add("opec", "XX", day, key, dates[str(month)], span=31)
    book.retire("opec", "XX", "2010-03-16", dates["201002"] + DAY)
    for (file_day, i), slot in NEWS.items():
        key = f"j_{file_day}.csv"
        row = list(csv.reader(io.StringIO(src.text(key))))[i - 1]
        day = iso(str(slot))
        assert f"{day.month}月{day.day}日" in row[1]
        known = max(iso(str(file_day)), iso(row[0][:10]))
        book.add("opec", "XX", day, f"{key}:{i}", known, span=31)
    book.retire("opec", "XX", "2023-11-26", "2023-11-24")
    assert "提前至5月3日" in src.text("j_20250503.csv")
    book.retire("opec", "XX", "2025-05-05", "2025-05-04")
    for number, known, day in ((4, "2026-08-02", "2026-09-06"), (0, "2026-08-02", "2026-10-04"),
                               (5, "2026-06-07", "2026-11-29")):
        key = f"notice_opec5_{number}"
        assert iso(day).strftime("%-d %B %Y") in src.text(key)
        book.add("opec", "XX", day, key, known, span=31)
    # OPEC archival release with next standalone conference date in its title.
    for i, row in enumerate(src.csv("opec2"), 2):
        if row["headline"] == "189th OPEC Conference to take place on 10 December":
            book.add("opec", "XX", "2024-12-10", f"opec2:{i}", row["published_date"], span=14)


def asia(src, book):
    assert "Friday 11 September 2015" in src.text("w_my_09072015.txt")
    book.add("local_cb", "MY", "2015-09-11", "w_my_09072015.txt", "2015-07-09", span=62)
    for code in ("sg", "my", "ph", "th", "ch"):
        key = f"world_{code}.json"
        for year, rows in src.json(key).items():
            for i, row in enumerate(rows):
                if row["end_date"] and re.fullmatch(r"\d{1,2}-\d{1,2}-\d{4}", row["end_date"]):
                    d = parse_date(row["end_date"], "%d-%m-%Y")
                    book.add("local_cb", code.upper(), d, f"{key}:{year}/{i}")


def philippines(src, book):
    # The metadata's release_date is the meeting itself. Use the governor's
    # independently published four-week lag, then defer to the following day.
    speech = compact(src.text("clip_bsp_1_1"))
    assert "8 July 2007" in speech and "a predetermined lag of four weeks" in speech
    metadata = {r["start_date"]: r for rows in src.json("world_ph.json").values() for r in rows}
    for key in src.keys("raw_ph_"):
        text = subprocess.check_output(["pdftotext", "-layout", "-f", "1", "-l", "4", "-", "-"],
                                       input=src.body(key))
        text = compact(text.decode())
        meeting = parse_date(metadata[key[7:-4]]["end_date"], "%d-%m-%Y")
        assert meeting.strftime("%-d %B %Y").lower() in text.lower(), key
        notice = re.search(r"next meeting.{10,106}?sched.{0,6}led *(?:on|for)? *"
                           r"(\d{1,2} [A-Za-z]+ 20\d\d)", text, re.I)
        if not notice:
            continue
        day = parse_date(notice[1], "%d %B %Y")
        assert 21 <= (day - meeting).days <= 63
        book.add("local_cb", "PH", day, key, meeting + 28 * DAY, quality="rule", span=35)


def boe_early(src, book):
    """The cover states the date of this publication and of the next meeting."""
    for key in src.keys("raw_gb_"):
        text = subprocess.check_output(["pdftotext", "-layout", "-f", "1", "-l", "2", "-", "-"],
                                       input=src.body(key))
        cover = compact(text.decode())[:2000]
        publication = re.search(r"Publication date:? (\d{1,2} [A-Za-z]+ \d{4})", cover, re.I)
        published = parse_date(publication[1], "%d %B %Y")
        notice = re.search(r"minutes of the (?:Committee|MPC) meeting.{0,70}?(\d{1,2} [A-Za-z]+) "
                           r"(?:\d{4} )?will be published", cover, re.I)
        announced = parse_date(notice[1] + " " + str(published.year), "%d %B %Y")
        if announced < published:
            announced = announced.replace(year=announced.year + 1)
        assert announced.weekday() in (2, 3) and 6 <= (announced - published).days <= 36
        book.add("boe", "GB", announced, key, published, span=36)


def dated_updates(src, book):
    """Only the specific cited *advance* evidence, never the scheduled flag alone."""
    key = "look_boe_2022_3"
    bbc = src.text(key)
    assert "date: '2022-09-09'" in bbc and "announced at midday on 22 September" in bbc
    book.retire("boe", "GB", "2022-09-15", "2022-09-10")
    book.add("boe", "GB", "2022-09-22", key, "2022-09-09", span=14)
    key = "paul_central_bank_snb.csv"
    for i, row in enumerate(src.csv(key), 2):
        capture = re.search(r"archive.org/web/(\d{14})/\S+ lists this assessment at (\d\d:\d\d)", row["note"])
        if not capture:
            continue
        # The archive references carry the date/time of the prior schedule
        # snapshot. The same row's press-release URL proves no advance notice.
        stamp = datetime.strptime(capture[1], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
        observed = local_date("CH", stamp)
        book.add("local_cb", "CH", row["local_date"], f"{key}:{i}", observed,
                 clock=capture[2], span=90)
    key = "paul_opec_meetings.csv"
    for i, row in enumerate(src.csv(key), 2):
        evidence = re.search(r"date announced in the previous statement "
                             r"\(https://www.opec.org/pr-detail/\d+-(\d+-\w+-\d{4}).html\)"
                             r"(?: as (\d{4}-\d\d-\d\d))?", row["note"])
        if evidence:
            published = parse_date(evidence[1], "%d-%B-%Y")
            # When a meeting moved, the earlier planned date is explicit.
            day = evidence[2] or row["local_date"]
            assert 1 < (iso(day) - published).days < 45
            book.add("opec", "XX", day, f"{key}:{i}", published, span=42)
        if row["status"] == "scheduled" and "future:" not in row["note"]:
            book.add("opec", "XX", row["local_date"], f"{key}:{i}")
    # The 29 May story explicitly gives 31 May instead of the earlier 1 June.
    assert "5月31日" in list(src.csv("j_20250529.csv"))[476]["content"]
    book.retire("opec", "XX", "2025-06-01", "2025-05-30")
    book.add("opec", "XX", "2025-05-31", "j_20250529.csv:478", "2025-05-29", span=7)
