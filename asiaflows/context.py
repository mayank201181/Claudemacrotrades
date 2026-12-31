"""Independent dates and measures beside cash flows. No rate or futures history in the carry."""
import csv
import datetime as dt
import io
import json
import math
import re
from functools import lru_cache
from zoneinfo import ZoneInfo

import holidays
import requests

from .sources import UA

SGT = ZoneInfo("Asia/Singapore")
NY = ZoneInfo("America/New_York")
DAY = dt.timedelta(days=1)
# Good Friday was an XSIF early close but a full holiday for the repo fixings.
# https://www.newyorkfed.org/markets/opolicy/operating_policy_260312a
NO_SOFR = {dt.date(2026, 4, 3)}
TAIFEX = ("https://www.taifex.com.tw/cht/3/futContractsDateDown?"
          "queryStartDate={start}&queryEndDate={end}&commodityId=TXF")
HKMA = ("https://api.hkma.gov.hk/public/market-data-and-statistics/daily-monetary-statistics/"
        "daily-figures-interbank-liquidity?fields=end_of_date,closing_balance,hibor_fixing_1m&pagesize=100")
FED = "https://markets.newyorkfed.org/api/rates/secured/{}/last/90.csv"
PANELS = {"tw_foreign": ("tx",), "hk_southbound": ("hk_balance", "hibor_sofr", "hibor_sofrai"),
          "in_fpi_equity": ("in_equity",), "in_fpi_debt": ("in_debt",)}
VENUES = {"tx": ("XTAI",), "in_equity": ("XNSE",), "in_debt": ("XNSE",), "hk_balance": ("XHKG",),
          "hibor_sofr": ("XHKG", "XSIF"), "hibor_sofrai": ("XHKG", "XSIF")}


@lru_cache(maxsize=32)
def _closed(venue, year):
    return holidays.financial_holidays(venue, years=year)


def _open(d, *venues):
    return (d.weekday() < 5 and not ("XSIF" in venues and d in NO_SOFR)
            and all(d not in _closed(v, d.year) for v in venues))


def mof_release(saturday):
    """Day the finance ministry publishes the week ending `saturday`: the fourth business day of the following week,
    normally Thursday. A week with fewer than four (New Year, Golden Week) has no release and joins the next one.
    Matches every date in the ministry's schedule for January to July 2027 (tests/test_asiaflows.py)."""
    if saturday.weekday() != 5:
        raise ValueError("Expected a Saturday")
    while True:
        week = [saturday + dt.timedelta(days=n) for n in range(2, 7)]
        opened = [d for d in week if _open(d, "XJPX")]
        if len(opened) >= 4:
            return opened[3]
        saturday += dt.timedelta(weeks=1)


def trade_day(report):
    """NSDL files confirmed trades "on and up to the previous trading day(s)" (its note on Latest.aspx), so a report's
    flow belongs to the NSE session before the date printed on it."""
    d = dt.date.fromisoformat(report) - DAY
    while not _open(d, "XNSE"):
        d -= DAY
    return str(d)


def release(key, day):
    """Regular publication cutoffs, Singapore time. SOFR T+1 refers to the US calendar alone."""
    if key.startswith("in_"):             # a session's trades come out in the next session's report
        day += DAY
        while not _open(day, "XNSE"):
            day += DAY
    if key.startswith("hibor_"):
        if key == "hibor_sofr":
            day += DAY
            while not _open(day, "XSIF"):
                day += DAY
        return dt.datetime.combine(day, dt.time(8), NY).astimezone(SGT)
    # TAIFEX circular 1100201981, section 2(6). TX closes at 13:45 and
    # publishes open interest around 15:00. The TWSE cash report is separate.
    at = {"tx": dt.time(15), "hk_balance": dt.time(19)}.get(key, dt.time(21))
    return dt.datetime.combine(day, at, SGT)


def schedule(key, now, taiwan_closed=()):
    def session(d):
        return _open(d, *VENUES[key]) and not (key == "tx" and str(d) in taiwan_closed)

    d = now.astimezone(SGT).date()
    while not session(d) or release(key, d) > now:
        d -= DAY
    next_day = d + DAY
    while not session(next_day):
        next_day += DAY
    base = d - 7 * DAY
    while not session(base):
        base -= DAY
    return dict(id=key, expected=str(d), compared_to=str(base), available_at=release(key, d).isoformat(),
                expires_at=release(key, next_day).isoformat(), next_as_of=str(next_day))


def _contracts(x):
    if not re.fullmatch(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)", x.strip()):
        raise ValueError("Missing contract count")
    value = int(x.replace(",", ""))
    if abs(value) >= 1_000_000_000:
        raise ValueError("Invalid contract count")
    return value


def parse_tx(data):
    """Standard TX only. Verify the signed net open contracts, never use net trading volume."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp950")
    rows = csv.DictReader(io.StringIO(text))
    fields = ["日期", "商品名稱", "身份別", "多方未平倉口數", "空方未平倉口數", "多空未平倉口數淨額"]
    columns = [x.strip() for x in rows.fieldnames or ()]
    if any(columns.count(k) != 1 for k in fields):
        raise ValueError("Missing TAIFEX open-interest fields")
    rows.fieldnames = columns
    out = {}
    for row in rows:
        if row["商品名稱"].strip() != "臺股期貨" or row["身份別"].strip() not in {"外資及陸資", "外資"}:
            continue
        d = dt.datetime.strptime(row["日期"].strip(), "%Y/%m/%d").date().isoformat()
        long, short, net = (_contracts(row[k]) for k in fields[3:])
        if d in out or min(long, short) < 0 or long - short != net or None in row:
            raise ValueError("Ambiguous TAIFEX open interest")
        out[d] = dict(contracts=long - short)
    if not out:
        raise ValueError("Missing TAIFEX foreign TX rows")
    return out


def _number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError, OverflowError):
        return None


def parse_hkma(data):
    """Closing aggregate balance in HKD millions and HKAB's one-month fixing in % p.a."""
    doc = json.loads(data)
    rows = doc["result"]["records"]
    if doc["header"]["success"] is not True or not rows or len(rows) != doc["result"]["datasize"]:
        raise ValueError("Invalid HKMA daily report")
    balance, hibor, seen = {}, {}, set()
    for row in rows:
        d = dt.date.fromisoformat(row["end_of_date"]).isoformat()
        if d in seen:
            raise ValueError("Duplicate HKMA date")
        seen.add(d)
        close, fixing = _number(row.get("closing_balance")), _number(row.get("hibor_fixing_1m"))
        if close is not None and 0 <= close < 1e8:
            balance[d] = dict(hkd_bn=close / 1000)
        if fixing is not None and -10 < fixing < 100:
            hibor[d] = fixing
    return balance, hibor


def parse_sofr(data, kind):
    """Annual percent, keyed on the published effective date, including the lagged overnight rate."""
    field = {"sofr": "Rate (%)", "sofrai": "30-Day Average SOFR"}[kind]
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if any((rows.fieldnames or []).count(k) != 1 for k in ["Effective Date", "Rate Type", field]):
        raise ValueError("Invalid NY Fed header")
    out = {}
    for row in rows:
        d = dt.datetime.strptime(row["Effective Date"], "%m/%d/%Y").date().isoformat()
        if d in out or row["Rate Type"] != kind.upper() or None in row:
            raise ValueError("Ambiguous NY Fed record")
        out[d] = _number(row[field])
    return {d: v for d, v in out.items() if v is not None and -10 < v < 100}


def download(url):
    """Single, bounded request. No retries, redirects or response bodies in logs on a refusal."""
    with requests.get(url, headers=UA, timeout=(5, 12), allow_redirects=False, stream=True) as res:
        if res.status_code in (401, 403, 429):
            raise PermissionError("Publisher unavailable")
        if res.status_code != 200:
            raise ValueError("No report")
        buf = bytearray()
        for chunk in res.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > 512_000:
                raise ValueError("Oversized report")
        return bytes(buf)


def international(end, load):
    """Isolate optional sources. Neither a refusal nor malformed input can block cash publication."""
    out = {}
    try:
        url = TAIFEX.format(start=(end - 120 * DAY).strftime("%Y%%2F%m%%2F%d"), end=end.strftime("%Y%%2F%m%%2F%d"))
        out["tx"] = parse_tx(load(url))
    except Exception as exc:
        out["tx"] = "blocked" if isinstance(exc, PermissionError) else "unavailable"
    try:
        out["hk_balance"], hibor = parse_hkma(load(HKMA))
    except Exception as exc:
        reason = "blocked" if isinstance(exc, PermissionError) else "unavailable"
        out.update(hk_balance=reason, hibor_sofr=reason, hibor_sofrai=reason)
        return out
    for kind in ("sofr", "sofrai"):
        try:
            rates = parse_sofr(load(FED.format(kind)), kind)
            out["hibor_" + kind] = {d: dict(bp=round((hibor[d] - rates[d]) * 100, 3))
                                    for d in hibor.keys() & rates.keys()}
        except PermissionError:
            out.setdefault("hibor_sofr", "blocked")
            out["hibor_sofrai"] = "blocked"
            break
        except Exception:
            out["hibor_" + kind] = "unavailable"
    return out


def compare(clock, rows):
    """Publish only a complete pair. Roll the weekly anchor for holidays, never for missing data."""
    d, base = clock["expected"], clock["compared_to"]
    if not isinstance(rows, dict) or not rows:
        return dict(clock, status="blocked" if rows == "blocked" else "unavailable")
    if not rows.get(d):
        last = max((day for day in rows if day < d and rows[day]), default=None)
        return dict(clock, as_of=last, status="behind" if last else "unavailable")
    if (not rows.get(base) or rows[base].keys() != rows[d].keys()
            or any(type(x) not in (int, float) or not abs(x) < 1e9
                   for stamp in (d, base) for x in rows[stamp].values())):
        return dict(clock, as_of=d, status="comparison_unavailable")
    measurements = {k: dict(value=v, change=round(v - rows[base][k], 3)) for k, v in rows[d].items()}
    return dict(clock, as_of=d, status="current", metrics=measurements)


def collect(now, nsdl, errors, taiwan_closed, load=None):
    """Re-use the NSDL refresh. The other three publishers have independent clocks."""
    clocks = {key: schedule(key, now, taiwan_closed) for key in VENUES}
    data = international(dt.date.fromisoformat(clocks["tx"]["expected"]), load) if load else {}
    for key, required in (("equity", {"secondary", "primary"}), ("debt", {"far", "general", "vrr"})):
        field = "_" + key
        data["in_" + key] = {trade_day(d): row[field] for d, row in nsdl.items()
                             if "nsdl" not in errors and row.get("nsdl_v2") is True and isinstance(row.get(field), dict)
                             and set(row[field]) == required}
    return {panel: [compare(clocks[k], data.get(k)) for k in ids] for panel, ids in PANELS.items()}
