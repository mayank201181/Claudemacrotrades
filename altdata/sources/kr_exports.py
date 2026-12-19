"""KCS release detail. Workdays and YoY denominators may include revisions."""
import datetime as dt
import io
import math
import re
import unicodedata
from zipfile import ZipFile

from . import kcs_flash as kcs
from .customs import SGT, compare, download, month, xml

LABELS = {"daily": "Exports/workday", "chips": "Semiconductors", "china": "To China", "us": "To US"}
# The KCS flash bulletin is stamped 09:00 KST. Expire on the next expected
# weekday even when a local holiday might delay that publication.
CLOCK = dt.time(8, tzinfo=SGT)
FILE = "https://www.customs.go.kr/common/nttFileDownload.do?fileKey="
WORKDAYS = re.compile(r"조업일수[\[(]?\(['’‘]?(\d\d)\)(\d+(?:\.[05])?)일,"
                      r"\(['’‘]?(\d\d)\)(\d+(?:\.[05])?)일[\])]?고려시일평균수출액")
RATE = r"[△▲−+-]?\d{1,3}(?:,\d{3})*(?:\.\d+)?"


def _rate(raw):
    if not re.fullmatch(RATE, raw):
        raise ValueError("KCS invalid YoY")
    rate = float(re.sub("[△▲−]", "-", raw).replace(",", ""))
    if not math.isfinite(rate) or rate < -100:
        raise ValueError("KCS invalid decrease")
    return rate


def _cut(day):
    return rf"\(0?{day.month}\.0?1\.?[~∼～-](?:0?{day.month}\.)?{day.day}\.?\)"


def daily(text, rows, day):
    periods = WORKDAYS.findall(text)
    if len(periods) != 1 or "단위:백만달러" not in text:
        raise ValueError("KCS missing workdays or unit")
    old, n0, year, n = periods[0]
    if (int(old) != (day.year - 1) % 100 or int(year) != day.year % 100
            or not (0 < float(n0) <= day.day and 0 < float(n) <= day.day)):
        raise ValueError("KCS workday mismatch")
    # The first and fourth amounts are the two same-cut USD values. YTD
    # and previous-month columns are not eligible, even in January.
    header = False
    for cells in rows:
        if len(cells) == 5:
            header = (re.fullmatch("당월" + _cut(day), cells[0]) and cells[0] == cells[3]
                      and cells[1].startswith("연간누계") and cells[4].startswith("연간누계")
                      and cells[2].startswith("전월"))
        if header and len(cells) == 6 and re.fullmatch(r"수출(?:\(전년동기대비증감률\))?", cells[0]):
            before, current = (int(cells[i].split("(")[0].replace(",", "")) for i in (1, 4))
            if min(before, current) <= 0:
                break
            value = 100 * ((current / float(n)) / (before / float(n0)) - 1)
            # KCS calculates from unrounded amounts. Confirm the percentage
            # and sign when present. Never divide the two rounded daily leads.
            published = re.search(r"일평균수출액\[[^\]]+\](" + RATE + r")%(증가|감소|보합)", text)
            if published:
                reported = _rate(published[1])
                if abs(reported - value) > .08 or (reported != 0 and (reported < 0) != (published[2] == "감소")):
                    raise ValueError("KCS conflicting daily growth")
                return reported
            return round(value, 1)
    raise ValueError("KCS missing comparable export columns")


def attachment(page):
    # Use only an HWPX explicitly attached to this page. Build the endpoint
    # from its own file key rather than trusting arbitrary hrefs in HTML.
    keys = set()
    for anchor in re.findall(r"<a\b[^>]*>.*?</a>", page, re.I | re.S):
        if ".hwpx" in anchor.lower():
            keys.update(re.findall(r"\b[a-fA-F0-9]{32}\b", anchor))
    if len(keys) != 1:
        raise ValueError("KCS missing or ambiguous HWPX")
    return FILE + keys.pop()


def hwpx(data, day):
    def text(node):
        raw = "".join(t.text or "" for t in node.findall(".//{*}t"))
        return re.sub(r"\s+", "", unicodedata.normalize("NFKC", raw))

    with ZipFile(io.BytesIO(data)) as book:
        parts = [p for p in book.infolist() if re.fullmatch(r"Contents/section\d+\.xml", p.filename)]
        if not parts or len(parts) > 8 or sum(p.file_size for p in parts) > 8_000_000:
            raise ValueError("KCS invalid HWPX size")
        docs = [xml(book.read(p)) for p in parts]
    content = "".join(map(text, docs))
    period = kcs.WINDOW.search(content)
    if not period or kcs._date(period) != day:
        raise ValueError("KCS wrong attachment period")
    rows = [[text(cell) for cell in row.findall("{*}tc")]
            for doc in docs for row in doc.findall(".//{*}tr")]
    return content, rows


def splits(text, rows, day):
    """Use only the export half of the annex, never the import growth or share."""
    if "단위:백만달러,전년동기대비%" not in text:
        raise ValueError("KCS missing annex units")
    dates = _cut(day)
    groups = {"주요품목": {"반도체": "chips"}, "주요국가": {"중국": "china", "미국": "us"}}
    section, valid, values = {}, False, {}
    for cells in rows:
        if not cells:
            continue
        if cells[0].startswith(("수출(", "수입(")):
            right = [s for s in cells[1:] if s]
            valid = (len(right) == 1 and re.fullmatch("수출" + dates, cells[0])
                     and re.fullmatch("수입" + dates, right[0]))
            section = {}
        elif cells[0] in groups:
            # Each table needs its own dated export-left heading. Never
            # reuse the product header for the country table or vice versa.
            section = groups[cells[0]] if valid and cells == [cells[0], "금액", "증감률"] * 2 else {}
            valid = False
        elif section and len(cells) == 6 and cells[0] in section:
            key = section[cells[0]]
            if key in values or not re.fullmatch(r"\d{1,3}(?:,\d{3})*", cells[1]):
                raise ValueError("KCS ambiguous export split")
            values[key] = _rate(cells[2])
    return values


def metrics(page, day):
    body, posted = kcs.release(page, day)
    values = {}
    try:
        values["daily"] = daily(body, kcs.tables(page), day)
    except ValueError:
        pass
    try:
        content, rows = hwpx(download(attachment(page)), day)
        values.update(splits(content, rows, day))
        if "daily" not in values and not WORKDAYS.search(body):
            values["daily"] = daily(content, rows, day)
    except Exception:
        # Optional attachment. The HTML daily read and all four legacy level
        # panels remain independent. No borrowing a split from an older print.
        pass
    return values, dt.datetime.combine(posted, CLOCK)


def fetch(end, now):
    releases = kcs._batch()
    if isinstance(releases, str):
        raise ValueError("KCS archive unavailable")
    day = max(d for d in releases if d.day == end)
    old = month(day, -1)
    if old not in releases:
        raise ValueError("Missing prior-month KCS release")
    current, posted = metrics(releases[day][2], day)
    prior, then = metrics(releases[old][2], old)
    if then >= posted:
        raise ValueError("Out-of-order KCS releases")
    due = month(day, 1) + dt.timedelta(days=1)
    while due.weekday() >= 5:
        due += dt.timedelta(days=1)
    return compare(day, posted, dt.datetime.combine(due, CLOCK), current, prior, LABELS, releases[day][3], now)
