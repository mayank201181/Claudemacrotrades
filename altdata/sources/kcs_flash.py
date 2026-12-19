"""Korea Customs press board, provisional trade days 1–10 and 1–20. KOGL Type 1.
Use one shared, time-bounded pull for all four series. No API keys or archive files.
"""
import concurrent.futures as cf
import datetime as dt
import functools
import html
import re
import threading
import time
from urllib.parse import urlencode

import pandas as pd
import requests

from .http import UA

BASE = "https://www.customs.go.kr/kcs/na/ntt/"
BOARD = BASE + "selectNttList.do?mi=2891&bbsId=1362"
ZONE = dt.timezone(dt.timedelta(hours=9))
WINDOW = re.compile(r"(20[0-9]{2}|[0-9]{2})년([0-9]+)월1일[~∼～-](?:([0-9]+)월)?(10|20)일수출입현황")


def _text(s):
    return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]*>", " ", s)))


def _date(m):
    y, month, end_month, day = m.groups()
    if end_month and int(end_month) != int(month):
        raise ValueError("KCS period spans months")
    return dt.date(2000 + int(y) % 100, int(month), int(day))


def links(page):
    out = {}
    for a in re.findall(r"<a\s[^>]*>", page, re.I):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', a))
        match = WINDOW.search(_text(attrs.get("title", "")))
        if not match or attrs.get("data-bbs") != "1362" or attrs.get("data-mi") != "2891":
            continue
        d = _date(match)
        url = BASE + "selectNttInfo.do?" + urlencode(dict(
            bbsId=1362, mi=2891, nttSn=attrs["data-id"], nttSnUrl=attrs["data-url"]))
        if d in out and url != out[d]:
            raise ValueError("KCS ambiguous release")
        out[d] = url
    if not out:
        raise ValueError("KCS no public trade links")
    return out


def release(page, expected):
    title = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
    match = title and WINDOW.search(_text(title[1]))
    if not match or _date(match) != expected:
        raise ValueError("KCS release date mismatch")
    body = _text(page).partition("상세보기표")[2].partition("첨부파일")[0]
    stamp = re.search(r"등록일(\d{4}\.\d{2}\.\d{2})", body)
    if not stamp or not 1 <= (dt.date.fromisoformat(stamp[1].replace(".", "-")) - expected).days <= 14:
        raise ValueError("KCS invalid posting date")
    return body, dt.date.fromisoformat(stamp[1].replace(".", "-"))


def tables(page):
    for row in re.findall(r"<tr\b[^>]*>((?:(?!<tr\b).)*?)</tr>", page, re.I | re.S):
        yield [_text(c) for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)]


def parse(page, expected):
    body, _ = release(page, expected)
    # The first paired headline is cumulative merchandise trade. 억 달러 = USD 100m.
    pair = re.search(r"수출(?:은)?([\d,]+)억달러.{0,80}?수입(?:은)?([\d,]+)억달러", body)
    if not pair:
        raise ValueError("KCS missing aggregate trade")
    approx = [int(x.replace(",", "")) * 100 for x in pair.groups()]
    if min(approx) <= 0:
        raise ValueError("KCS nonpositive total")
    if "단위:백만달러" not in body:
        return tuple(approx)
    # Last column is year to date. Only use the penultimate column when confirmed
    # by the monthly heading and when it agrees with the rounded current-period lead.
    amounts, header = {}, False
    for cells in tables(page):
        if len(cells) == 5 and cells[-2].startswith("당월") and cells[-1].startswith("연간누계"):
            header = True
        if header and len(cells) == 6 and re.fullmatch(r"수[출입](?:\(전년동기대비증감률\))?", cells[0]):
            amount = int(cells[-2].split("(")[0].replace(",", ""))
            amounts[cells[0][:2]] = amount
            if len(amounts) == 2:
                break
    precise = [amounts.get("수출", 0), amounts.get("수입", 0)]
    if any(abs(a - b) > 50 for a, b in zip(precise, approx)):
        raise ValueError("KCS detail conflicts with headline")
    return tuple(precise)


def _collect():
    deadline = time.monotonic() + 185
    clients = threading.local()

    def read(url):
        if not hasattr(clients, "session"):
            clients.session = requests.Session()
        for attempt in range(2):
            if time.monotonic() >= deadline:
                raise TimeoutError("KCS collection budget")
            try:
                response = clients.session.get(url, headers=UA, timeout=15)
                if response.status_code in (502, 503, 504) and not attempt:
                    time.sleep(2)
                    continue
                response.raise_for_status()
                return response.content.decode("utf-8-sig")
            except requests.Timeout:
                if attempt:
                    raise

    listings = {}
    # Four pages of at most 50 board entries. Do not walk the full archive in a live build.
    for page in range(1, 5):
        query = urlencode(dict(searchType="sj", searchValue="수출입 현황", listCo=50, currPage=page))
        for d, url in links(read(BOARD + "&" + query)).items():
            if listings.setdefault(d, url) != url:
                raise ValueError("KCS ambiguous board date")
    dates = sorted(listings, reverse=True)[:80]
    if len(dates) < 74 or dates[0] >= dt.datetime.now(ZONE).date():
        raise ValueError("KCS insufficient releases or future data")
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {d: pool.submit(read, listings[d]) for d in dates}
        try:
            # Keep only the latest two pages per cut for the daily-average
            # comparison and attachment links. No second archive traversal.
            recent = {d for end in (10, 20) for d in [x for x in dates if x.day == end][:2]}
            rows = {}
            for d, job in jobs.items():
                page = job.result()
                rows[d] = (*parse(page, d), page if d in recent else None, listings[d])
            return rows
        finally:
            for job in jobs.values():
                job.cancel()


@functools.lru_cache(maxsize=1)
def _batch():
    try:
        return _collect()
    except Exception as exc:
        return type(exc).__name__  # cache failures too; do not re-fetch per series or log response bodies


def fetch(day, flow):
    rows = _batch()
    if isinstance(rows, str):
        raise RuntimeError("KCS release fetch failed: " + rows)
    values = {d: pair[{"export": 0, "import": 1}[flow]] for d, pair in rows.items() if d.day == day}
    if len(values) < 37 or (max(values).year - min(values).year) * 12 + max(values).month - min(values).month + 1 != len(values):
        raise ValueError("KCS gap in monthly release windows")
    return pd.Series(values, dtype=float).sort_index()
