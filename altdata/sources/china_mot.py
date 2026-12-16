"""China Ministry of Transport, weekly logistics reports. Only derived comparisons leave the job."""
import concurrent.futures as cf
import datetime as dt
import functools
import html
import re
import threading
import time

import pandas as pd
import requests

from .http import UA

URL = "https://www.mot.gov.cn/zhuanti/wuliubtbc/qingkuangtongbao_wuliu/"
ZONE = dt.timezone(dt.timedelta(hours=8))
TITLE = re.compile(r"(?:(\d{4})年)?(\d+)月(\d+)日[—–-](?:(\d{4})年)?(\d+)月(\d+)日全国物流保通保畅运行情况")


def _week(m, posted):
    y1, m1, d1, y2, m2, d2 = (int(i) if i else None for i in m.groups())
    end = dt.date(y2 or posted.year - (m2 > posted.month), m2, d2)
    start = dt.date(y1 or end.year - (m1 > m2), m1, d1)
    if end.weekday() != 6 or (end - start).days != 6 or not 0 <= (posted - end).days <= 21:
        raise ValueError("MoT expected a completed Monday-Sunday report")
    return end


def links(page):
    out = {}
    for stamp, href, label in re.findall(
            r'\[([0-9-]+)\]</span>\s*<a href="\./(\d{6}/t\d{8}_\d+\.html)" title="([^"]*)"', page):
        m = TITLE.fullmatch(label.strip())
        if m:
            out.setdefault(_week(m, dt.date.fromisoformat(stamp)), URL + href)
    if not out:
        raise ValueError("MoT weekly release index changed")
    return out


def parse(page, expected):
    title = re.search(r'name="ArticleTitle" content="([^"]+)"', page)
    posted = re.search(r'name="PubDate" content="([0-9-]+) ', page)
    m = title and TITLE.fullmatch(title[1].strip())
    if not m or not posted or _week(m, dt.date.fromisoformat(posted[1])) != expected:
        raise ValueError("MoT bulletin week mismatch")
    text = re.sub(r"\s+", "", html.unescape(re.sub("<[^>]*>", "", page.partition("<body")[2])))
    # Exclude port cargo tonnage and deliveries. Some reports omit parcel data.
    ports = re.findall(r"集装箱吞吐量约?([0-9.]+)万(?:标箱|TEU)", text)
    collected = re.findall(r"邮政快递(?:企业累计|企业|业|累计)?揽收量约?([0-9.]+)亿件", text)
    if len(ports) != 1 or len(collected) > 1 or ("揽收量" in text and not collected):
        raise ValueError("MoT missing or ambiguous units")
    teu = round(float(ports[0]) * 10000)
    items = round(float(collected[0]) * 100000000) if collected else None
    if teu <= 0 or items == 0:
        raise ValueError("MoT nonpositive count")
    return {"teu": teu, "parcels": items}


def _collect():
    deadline = time.monotonic() + 195
    clients = threading.local()

    def read(url):
        if not hasattr(clients, "session"):
            clients.session = requests.Session()
        for attempt in range(2):
            if time.monotonic() >= deadline:
                raise TimeoutError("MoT collection budget")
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
    for i in range(12):
        page = read(URL + (f"index_{i}.html" if i else ""))
        for end, url in links(page).items():
            listings.setdefault(end, url)
    dates = sorted(listings, reverse=True)[:168]
    if len(dates) < 160 or dates[0] >= dt.datetime.now(ZONE).date():
        raise ValueError("MoT short archive or future dates")
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {d: pool.submit(read, listings[d]) for d in dates}
        try:
            return {d: parse(job.result(), d) for d, job in jobs.items()}
        finally:
            for job in jobs.values():
                job.cancel()


@functools.lru_cache(maxsize=1)
def _batch():
    try:
        return _collect()
    except Exception as exc:
        return type(exc).__name__  # cache errors too, so neither panel retries the batch


def fetch(field):
    rows = _batch()
    if isinstance(rows, str):
        raise RuntimeError("MoT weekly fetch failed: " + rows)
    values = {d: pair[field] for d, pair in rows.items() if pair[field] is not None}
    if len(values) < 156 or max(rows) not in values:
        raise ValueError("MoT short history or this week's measure omitted")
    return pd.Series(values, dtype=float).sort_index()
