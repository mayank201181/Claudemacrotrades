"""Decision dates as published in advance. Source keys are resolved in calendar.md.

The schedule is frozen for this replay through 16 December 2026. MMDD are
decision days, including tentative days that were subsequently superseded.
"""
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import io
import re


# Dated release suffix -> calendar year and last day of each tentative meeting.
FOMC = {
    "199809292": (1999, "0203 0330 0518 0630 0824 1005 1116 1221"),
    "20010716": (2002, "0130 0319 0507 0626 0813 0924 1106 1210"),
    "20020705": (2003, "0129 0318 0506 0625 0812 0916 1028 1209"),
    "20030610": (2004, "0128 0316 0504 0630 0810 0921 1110 1214"),
    "20040625": (2005, "0202 0322 0503 0630 0809 0920 1101 1213"),
    "20050629": (2006, "0201 0328 0510 0629 0808 0920 1024 1212"),
    "20060720b": (2007, "0131 0321 0509 0628 0807 0918 1031 1211"),
    "20070601b": (2008, "0130 0318 0430 0625 0805 0916 1029 1216"),
    "20080603b": (2009, "0128 0317 0429 0624 0811 0922 1104 1215"),
    "20090604a": (2010, "0127 0316 0428 0623 0810 0921 1103 1214"),
    "20100528b": (2011, "0126 0315 0427 0622 0809 0920 1102 1213"),
    "20110325a": (2012, "0125 0313 0425 0620 0731 0912 1024 1211"),
    "20120516b": (2013, "0130 0320 0501 0619 0731 0918 1030 1218"),
    "20130405a": (2014, "0129 0319 0430 0618 0730 0917 1029 1217"),
    "20140605b": (2015, "0128 0318 0429 0617 0729 0917 1028 1216"),
    "20150511a": (2016, "0127 0316 0427 0615 0727 0921 1102 1214"),
    "20160628a": (2017, "0201 0315 0503 0614 0726 0920 1101 1213"),
    "20170511b": (2018, "0131 0321 0502 0613 0801 0926 1108 1219"),
    "20180525a": (2019, "0130 0320 0501 0619 0731 0918 1030 1211"),
    "20190517a": (2020, "0129 0318 0429 0610 0729 0916 1105 1216"),
    "20200702a": (2021, "0127 0317 0428 0616 0728 0922 1103 1215"),
    "20210604a": (2022, "0126 0316 0504 0615 0727 0921 1102 1214"),
    "20220624a": (2023, "0201 0322 0503 0614 0726 0920 1101 1213"),
    "20230623a": (2024, "0131 0320 0501 0612 0731 0918 1107 1218"),
    "20240809a": (2025, "0129 0319 0507 0618 0730 0917 1029 1210"),
    "20240809a/2": (2026, "0128 0318 0429 0617 0729 0916 1028 1209"),
}
# The new date is used only after the public correction. The 2020 emergency
# announcement can remove the March meeting, never create an earlier signal.
REVISIONS = {
    "20060201": ("20050909", "0131"),
    "20061024": ("20060720b", "1025"),
    "20090317": ("20090213a", "0318"),
    "20090811": ("20090213a", "0812"),
    "20090922": ("20090213a", "0923"),
    "20091215": ("20090213a", "1216"),
    "20110920": ("20110830-minutes", "0921"),
    "20120731": ("20120516b", "0801"),
    "20120912": ("20120516b", "0913"),
    "20121211": ("20120516b", "1212"),
    "20200318": ("20200315-presser", None),
}
RBA = {
    "20230725": (2024, "0206 0319 0507 0618 0806 0924 1105 1210"),
    "20240510": (2025, "0218 0401 0520 0708 0812 0930 1104 1209"),
    "20250210": (2026, "0203 0317 0505 0616 0811 0929 1103 1208"),
}
# Only dates explicitly stated in a preceding ECB policy press conference.
# These do not establish a complete calendar, so they create no negatives.
ECB = {
    "19990107": "19990121", "20001214": "20010104 20010201",
    "20090305": "20090402 20090702", "20220721": "20220908",
    "20220908": "20221027", "20221215": "20230202",
}

BOC_URL = ("https://raw.githubusercontent.com/colekorchinski/boc-sentiment/"
           "ce727a21ab77972343b662401090ebbb401bdc28/boc_statements.csv")
BOC_SHA = "eb2f2430ed29ad2086d14949b91bc74564cab0086c9684226b9a6ea0400393e4"


def following(day):
    return (date.fromisoformat(day[:8] if "-" not in day[:8] else day) + timedelta(days=1)).isoformat()


def official(add, monitor, boc):
    """Dated public announcements, not lists of realized decisions."""
    for bank, release in (("US", FOMC), ("AU", RBA)):
        for key, (year, dates) in release.items():
            monitor(bank, "meeting", f"{year}-01-01", f"{year}-12-31")
            for mmdd in dates.split():
                target = str(year) + mmdd
                old = date.fromisoformat(target).isoformat()
                update = REVISIONS.get(target) if bank == "US" else None
                cut = following(update[0]) if update else ""
                add(bank, "meeting", following(key), old, "", bank + key, cut)
                if update and update[1]:
                    new = date.fromisoformat(str(year) + update[1]).isoformat()
                    add(bank, "meeting", cut, new, "", bank + update[0])
    for key, dates in ECB.items():
        for target in dates.split():
            add("EA", "meeting", following(key), date.fromisoformat(target).isoformat(), "", "EA" + key)
    # The Board's standing timetable was explicit by the 1999 annual
    # report. Before 2008 announcements followed the meeting itself.
    monitor("AU", "meeting", "1999-08-04", "2023-12-31")
    for year in range(1999, 2024):
        for month in range(2, 13):
            first = date(year, month, 1)
            tuesday = first + timedelta(days=(1-first.weekday()) % 7)
            if tuesday > date(1999, 8, 4):
                add("AU", "meeting", "1999-08-04", tuesday.isoformat(), "", "AU-first-Tue")
    # Read only the next-announcement sentence in a *preceding* statement.
    raw = boc.read_bytes()
    if sha256(raw).hexdigest() != BOC_SHA:
        raise ValueError("Different Canada statement corpus")
    for item in csv.DictReader(io.StringIO(raw.decode("utf8"))):
        match = re.search(r"next scheduled date for (?:announcing (?:the overnight rate target|"
                          r"policy interest rates)|a Bank Rate announcement) is ([^.]+)\.", item["text"], re.I)
        if not match:
            continue
        quoted = " ".join(match[1].split())
        target = datetime.strptime(quoted, "%B %d, %Y" if "," in quoted else "%d %B %Y").date()
        day = following(item["date"])
        if not 20 < (target - date.fromisoformat(day)).days < 80:
            raise ValueError("Unexpected dated BoC notice")
        add("CA", "meeting", day, target.isoformat(), "", "CA" + item["date"])
        monitor("CA", "meeting", day, (target - timedelta(days=1)).isoformat())

# Dated prior Reserve Bank of India statements. Second dates in the same
# announcement are mid-quarter / quarterly reviews. Use the document dates,
# not two mistyped file names in the research archive (April and July 2012).
RBI = {
    "20070424": "20070731", "20070731": "20071030", "20071030": "20080129",
    "20080129": "20080429", "20080429": "20080729", "20080729": "20081024",
    "20081024": "20090127", "20090127": "20090421", "20090421": "20090728",
    "20090728": "20091027", "20091027": "20100129", "20100129": "20100420",
    "20100420": "20100727", "20100727": "20100916 20101102",
    "20101102": "20101216 20110125", "20110125": "20110317 20110503",
    "20110503": "20110616 20110726", "20110726": "20110916 20111025",
    "20111025": "20111216 20120124", "20120124": "20120315 20120417",
    "20120417": "20120618 20120731", "20120731": "20120917 20121030",
    "20121030": "20121218 20130129",
}


def india(add, monitor):
    for published, notices in RBI.items():
        day = following(published)
        suffix = date.fromisoformat(published).strftime("%d%m%y")
        file = {"170412": "070412", "310712": "300712"}.get(suffix, suffix)
        for item in notices.split():
            target = date.fromisoformat(item)
            add("IN", "meeting", day, target.isoformat(), "", "IN" + file)
        monitor("IN", "meeting", day, (target - timedelta(days=1)).isoformat())
