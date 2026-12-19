"""Japan MOF provisional merchandise trade. 上旬 = days 1–10, 上中旬 = days 1–20."""
import datetime as dt
import functools
import html
import re
import unicodedata

from .customs import SGT, compare, download, month, xml

BASE = "https://www.customs.go.jp/toukei/"
BOARD = BASE + "shinbun/happyou.htm"
CALENDAR = BASE + "calendar/calend.htm"
LABELS = {"exports": "Exports", "imports": "Imports", "balance": "Net"}
# 08:50 JST, per the release calendar. The previous month is independently dated.
CLOCK = dt.time(7, 50, tzinfo=SGT)


def _decode(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp932")


def _text(page):
    plain = html.unescape(re.sub(r"<[^>]+>", "", page))
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", plain))


def archive(page):
    # Only provisional XML. Detailed monthly figures and revised annual releases
    # share this page. The observation and release may span calendar years.
    out = {}
    pattern = r"(20\d\d)年(\d{1,2})月\((上中?旬)\)(20\d\d)年(\d{1,2})月(\d{1,2})日\(速報\)XML"
    for y, m, cut, ry, rm, rd in re.findall(pattern, _text(page)):
        day = dt.date(int(y), int(m), 10 if cut == "上旬" else 20)
        posted = dt.datetime.combine(dt.date(int(ry), int(rm), int(rd)), CLOCK)
        if out.setdefault(day, posted) != posted or not 0 < (posted.date() - day).days <= 32:
            raise ValueError("Japan Customs invalid archive")
    if not out:
        raise ValueError("No Japan Customs XML releases")
    return out


def calendar(page):
    """First two provisional dates. Allow the December release to cross years."""
    text = _text(page).partition("上旬分上中旬分月分")[2].split("確々報(", 1)[0]
    out = {}
    year = None
    for match in re.finditer(r"\((20\d\d)年\)|(\d{1,2})月分(?:令和\d+年)?(\d+)月(\d+)日(?:令和\d+年)?(\d+)月(\d+)日", text):
        if match[1]:
            year = int(match[1])
        elif year:
            m, m1, d1, m2, d2 = map(int, match.groups()[1:])
            if m1 == m and m2 == m % 12 + 1:
                out[dt.date(year, m, 10)] = dt.date(year, m, d1)
                out[dt.date(year, m, 20)] = dt.date(year + (m == 12), m2, d2)
    return out


@functools.lru_cache(maxsize=1)
def _dates():
    try:
        dates = archive(_decode(download(BOARD)))
    except Exception:
        return {}, {}
    try:
        return dates, calendar(_decode(download(CALENDAR)))
    except Exception:
        return dates, {}


def url(day):
    return BASE + f"shinbun/trade-st/{day.year}/{day:%Y%m}{day.day // 10}.xml"


def parse(data, day, posted):
    """Check both column years and cuts, growth rates and both signed balances.
    See https://www.customs.go.jp/toukei/shinbun/junbun_kako.pdf for units.
    """
    root = xml(_decode(data))
    text = unicodedata.normalize("NFKC", " ".join(root.itertext()))
    text = re.sub(r"\s+", " ", text).strip()
    if day.day not in (10, 20):
        raise ValueError("Invalid provisional period")
    cut = "上旬" if day.day == 10 else "上中旬"
    label = f"令和{day.year - 2018}年{day.month}月{cut}"
    prior = f"令和{day.year - 2019}年{day.month}月{cut}"
    title = f"令和{posted.year - 2018}年{posted.month}月{posted.day}日{label}分貿易統計(速報){label}{prior}"
    head, _, row = text.rpartition(cut)
    if re.sub(r"\s+", "", head) + cut != title:
        raise ValueError("Japan Customs publication or period mismatch")
    # XML leaf order: current, revised year-ago, YoY. Balance growth can be
    # absent when the sign crosses. Never divide by a signed balance.
    cells = re.sub(r"([△▲−-])\s*(?=\d)", "-", row).split()
    if len(cells) < 8 or not all(re.fullmatch(r"-?(?:\d{1,3}(?:,\d{3})+|\d+)", cells[i])
                                 for i in (0, 1, 3, 4, 6, 7)):
        raise ValueError("Invalid Japan Customs table")
    x, x0, im, im0, net, net0 = [int(cells[i].replace(",", "")) for i in (0, 1, 3, 4, 6, 7)]
    if min(x, x0, im, im0) <= 0 or abs(x - im - net) > 1 or abs(x0 - im0 - net0) > 1:
        raise ValueError("Japan Customs totals do not reconcile")
    for a, b, rate in ((x, x0, cells[2]), (im, im0, cells[5])):
        if not re.fullmatch(r"[+-]?\d+\.\d", rate) or abs(100 * (a / b - 1) - float(rate)) > .051:
            raise ValueError("Japan Customs growth mismatch")
    return dict(exports=float(cells[2]), imports=float(cells[5]), balance=(x - im) / 1000)


def fetch(end, now):
    dates, upcoming = _dates()
    days = [day for day, posted in dates.items() if day.day == end and posted <= now]
    if not days or month(max(days), -1) not in dates:
        raise ValueError("No consecutive Japan Customs releases")
    day = max(days)
    old = month(day, -1)
    if dates[old] >= dates[day]:
        raise ValueError("Out-of-order Japan Customs releases")
    following = month(day, 1)
    # If the calendar is unavailable, expire early, ten days after the next
    # cutoff. Never keep an old reading past a newly announced publication.
    due = upcoming.get(following, following + dt.timedelta(days=10))
    expires = dates.get(following, dt.datetime.combine(due, CLOCK))
    return compare(day, dates[day], expires, parse(download(url(day)), day, dates[day]),
                   parse(download(url(old)), old, dates[old]), LABELS, url(day), now)
