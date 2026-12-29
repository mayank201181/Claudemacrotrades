"""Fetchers for the Asia flows tab. Every source here answers from outside its home country (checked 16 Dec 2026
from a cloud machine); SEIBro (Korea residents' overseas buying) does not: since about Nov 2026 it serves a
"SERVICE NOTICE: Access Restrictions for Overseas IP Addresses" page to every non-Korean IP, so it is not read. Its
daily list of the 50 most-traded US names is read from a public Korean page that reprints it (ksd_us).

Each fetcher returns plain dicts keyed by ISO date. Units are the publisher's own; build.py converts to USD mn.
"""
import csv
import datetime as dt
import io
import json
import math
import pathlib
import re
import time
from zoneinfo import ZoneInfo

import holidays
import requests

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; MacroDesk-asiaflows/1.0)"}


def get(url, *, timeout=60, tries=3, session=None, **kw):
    err = None
    s = session or requests
    for k in range(tries):
        try:
            r = s.get(url, headers=UA, timeout=timeout, **kw)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(3 * (k + 1))
    raise err


def num(x):
    """Publisher number text -> float: commas, '+', parentheses for negatives, blanks."""
    x = str(x).strip().replace(",", "").replace("+", "")
    if not x or x in ("-", "--"):
        return None
    neg = x.startswith("(") and x.endswith(")")
    x = x.strip("()")
    try:
        v = float(x)
    except ValueError:
        return None
    return -v if neg else v


# ---------------------------------------------------------------- Korea: Naver investor trend (KRX data)
# Whole history by investor type, KRX and Nextrade (NXT, since 4 Mar 2025) separately, from the API behind
# stock.naver.com/market/stock/kr/trend/trader. KRX investor codes: 9000 foreigners, 9001 other foreigners,
# 8000 individuals, 1000-7000 institutions (financial investment, insurance, trusts, private funds, banks, other
# financial, pensions, state), 7100 other corporations (not in any of the three lines).
NAVER_TREND = ("https://stock.naver.com/api/domestic/market/trend/daily?tradeType={venue}&marketType={market}"
               "&bizdate={today}&startIdx={page}&pageSize=200")
INST_CODES = ("1000", "2000", "3000", "3100", "4000", "5000", "6000", "7000")


NXT_START = "2025-03-04"               # Nextrade's first trading day: from here a Korean day needs both venues


def _sum(v, codes):
    """Sum of the listed investor codes; None if any is absent or null (a gap, never a zero)."""
    xs = [v.get(c) for c in codes]
    return None if any(x is None for x in xs) else round(sum(xs), 2)


def naver_cash(legs):
    """One side of all investor trades on this board and venue, in 100m KRW.

    The API's *Price fields are gross money amounts, rounded by investor to
    KRW millions. Require every bucket and reconcile each net and both sides.
    """
    codes = set(INST_CODES) | {"7100", "8000", "9000", "9001"}
    if len(legs) != len(codes) or {a.get("investorGubun") for a in legs} != codes:
        return None
    buys = sells = 0
    try:
        for a in legs:
            b, s, net = (int(str(a[field])) for field in ("buyPrice", "sellPrice", "diffValue"))
            if min(b, s) < 0 or b - s != net:
                return None
            buys += b
            sells += s
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if buys and abs(buys - sells) <= min(len(codes) * 1_000_000, buys * .0001):
        return buys / 1e8
    return None


def parse_naver_trend(doc):
    """{date: {foreign, personal, institutional}} in 100m KRW from one page. A null or absent investor amount makes
    every line that includes it None; a listed day with no numbers at all is None throughout."""
    out = {}
    for r in doc.get("content") or []:
        v = {a["investorGubun"]: (None if a.get("diffValue") in (None, "") else float(a["diffValue"]) / 1e8)
             for a in r.get("netAmounts") or []}
        d = r["bizdate"]
        # _sum tests each required code for None. A day of reported zeros is valid.
        day = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        cash = naver_cash(r.get("netAmounts") or [])
        duplicate = day in out
        out[day] = dict(foreign=_sum(v, ("9000", "9001")), personal=_sum(v, ("8000",)),
                        institutional=_sum(v, INST_CODES))
        if cash and not duplicate:
            out[day]["_cash"] = cash
    return out


def naver_bulk(market, since):
    """KOSPI or KOSDAQ net buying by investor, KRX + NXT summed, 100m KRW, trade dates from since. From NXT_START a
    day without an NXT row is a gap (None), never KRX alone; an empty NXT feed fails the source (carried rows stay)."""
    today = dt.date.today().strftime("%Y%m%d")
    venues = {}
    for venue in ("KRX", "NXT"):
        rows, page = {}, 0
        while page < 40:
            got = parse_naver_trend(get(NAVER_TREND.format(venue=venue, market=market, today=today, page=page),
                                        timeout=60).json())
            if not got:
                break
            for d in rows.keys() & got.keys():
                got[d].pop("_cash", None)
            rows.update({d: v for d, v in got.items() if d >= since})
            if min(got) < since:
                break
            page += 1
            time.sleep(0.3)
        venues[venue] = rows
    krx, nxt = venues["KRX"], venues["NXT"]
    if not krx:
        raise RuntimeError(f"no Naver KRX rows for {market}")
    if any(d >= NXT_START for d in krx) and not nxt:
        raise RuntimeError(f"no Naver NXT rows for {market}")
    out = {}
    # Either venue proves a session existed. Never let an NXT-only print be
    # classified as a closed day by the downstream calendar.
    for d in sorted(krx.keys() | {d for d in nxt if d >= NXT_START}):
        k = krx.get(d, {})
        n = nxt.get(d) if d >= NXT_START else dict(foreign=0.0, personal=0.0, institutional=0.0)
        o = {}
        for f in ("foreign", "personal", "institutional"):
            o[f] = None if n is None or k.get(f) is None or n[f] is None else round(k[f] + n[f], 2)
        o["foreign_nxt"] = None if n is None else n["foreign"]
        if k.get("_cash") and (d < NXT_START or (n and n.get("_cash"))):
            o["_cash"] = k["_cash"] + (n["_cash"] if d >= NXT_START else 0)
        out[d] = o
    return out


# ---------------------------------------------------------------- Taiwan: TWSE BFI82U
TWSE_FOREIGN = "Foreign Investors include Mainland Area Investors"


def _twse_scope(doc):
    """Both BFI82U and FMTQIK must explicitly cover the same trading sessions."""
    endings = ("cover regular, odd-lot, after-hour fixed price, and block trading, ",
               "cover regular trading, odd-lot, after-hour fixed price, block trading, ")
    notes = {str(note).strip().lower() for note in doc.get("notes") or []}
    return any(prefix + text + "but exclude auction and tender offers." in notes
               for prefix in ("statistics ", "the statistics ", "statistics of today ") for text in endings)


def twse_cash(day):
    """Daily one-sided exchange turnover, TWD. Never retain index levels."""
    doc = get(f"https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={day:%Y%m%d}&response=json",
              timeout=15, tries=3).json()
    if (doc.get("stat") != "OK" or doc.get("date") != day.strftime("%Y%m%d")
            or doc.get("fields", [])[:3] != ["Date", "Trade Volume", "Trade Value"]
            or doc.get("hints") != "(NT$,Share)" or not _twse_scope(doc)):
        raise ValueError("TWSE turnover scope or date unavailable")
    out = {}
    for row in doc["data"]:
        d = dt.datetime.strptime(row[0], "%Y/%m/%d").date()
        if d.isoformat() in out or (d.year, d.month) != (day.year, day.month):
            raise ValueError("ambiguous TWSE turnover date")
        if d <= day:
            out[d.isoformat()] = num(row[2])
    return out


def parse_twse(j):
    if j.get("stat") != "OK":
        status = str(j.get("stat", "")).lower()
        if any(text in status for text in ("沒有符合條件的資料", "no data", "no record")):
            return None
        raise ValueError("TWSE returned an unrecognised status")
    out = {}
    for row in j.get("data", []):
        name = row[0]
        if name.startswith(TWSE_FOREIGN) and "foreign dealers excluded" in name.lower():
            out["foreign"] = num(row[3])
        elif name == "Foreign Dealers":
            out["foreign_dealers"] = num(row[3])
        elif name.startswith("Securities Investment Trust"):
            out["trusts"] = num(row[3])
    if any(out.get(k) is None or not math.isfinite(out[k]) for k in ("foreign", "foreign_dealers")):
        raise ValueError("TWSE foreign total needs both investors and dealers")
    out["foreign"] += out["foreign_dealers"]
    if (j.get("fields") == ["Item", "Total Buy", "Total Sell", "Difference"]
            and j.get("hints") == "(NT$)" and _twse_scope(j)):
        legs = [r for r in j["data"] if r[0] == "Foreign Dealers" or r[0].startswith(TWSE_FOREIGN)]
        if len(legs) == 2 and all(all(x is not None and math.isfinite(x) and x >= 0
                                       for x in (num(r[1]), num(r[2])))
                                  and num(r[1]) - num(r[2]) == num(r[3]) for r in legs):
            out["_scope"] = True
            out["_floor"] = max(sum(num(r[i]) for r in legs) for i in (1, 2))
    return out


def twse_day(day):
    """Net buying by foreign investors (incl. foreign dealers) on the TWSE, in TWD. None on holidays.
    TWSE's firewall answers weekend dates with a security page, so callers ask for weekdays only."""
    r = get(f"https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate={day:%Y%m%d}&response=json", timeout=30)
    if not r.text.lstrip().startswith("{"):
        raise RuntimeError("TWSE security page")
    doc = r.json()
    if doc.get("stat") == "OK" and str(doc.get("date")) != day.strftime("%Y%m%d"):
        raise ValueError("TWSE returned a different or missing trade date")
    return parse_twse(doc)


# ---------------------------------------------------------------- India: NSDL daily FPI trends
NSDL = "https://www.fpi.nsdl.co.in/web/Reports/"
DATE_RE = re.compile(r"^\d{2}-[A-Z][a-z]{2}-\d{4}$")


def _tokens(html):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    t = re.sub(r"</?(?:br|font|span|b|strong)\b[^>]*>", " ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "|", t).replace("&nbsp;", " ")
    return [x.strip() for x in t.split("|") if x.strip()]


# These are categories. "Debt schemes" is a route inside Mutual Funds. Matching
# a prefix used to add the *entire* funds subtotal to bond flows.
DEBT = {"Debt", "Debt-General Limit", "Debt-VRR", "Debt-FAR"}
ROUTES = {"Stock Exchange": "secondary", "Primary market & others": "primary"}


def _fpi_amount(values):
    """(purchases, sales, net in INR crore, net USD mn). Missing is never flat."""
    if len(values) != 4 or not all(re.fullmatch(r"[+-]?[\d,]+(?:\.\d+)?|\([\d,]+(?:\.\d+)?\)", v)
                                   for v in values):
        return None
    amounts = tuple(map(num, values))
    if any(v is None or not abs(v) < 1e9 for v in amounts):
        return None
    buy, sell, net, usd = amounts
    if min(buy, sell) < 0 or abs(buy - sell - net) > 0.011 or net * usd < 0:
        return None
    return amounts


def _fpi_day(categories, total, reference):
    """Require a dated subtotal. Retain valid aggregates even if the split is unavailable."""
    if reference is not None:
        for leg in categories.values():
            for k, amounts in leg.items():
                # NSDL publishes the conversion alongside the report. Allow
                # rounding but quarantine a sign or factor-of-ten error.
                if amounts and not math.isclose(amounts[2] * 10, amounts[3] * reference,
                                                abs_tol=0.02 * reference, rel_tol=0.001):
                    leg[k] = None
    equity = categories.get("Equity", {}).get("subtotal")
    debt = {k: v.get("subtotal") for k, v in categories.items() if k in DEBT}
    if (("Debt" in debt and "Debt-General Limit" in debt)
            or any(k.startswith("Debt-") and k not in DEBT for k in categories)
            or any(v is None for v in debt.values())):
        debt = {}
    # Current reports separate funds and all three debt routes. A missing
    # category is not a reported zero. Check the whole table to within
    # half a last decimal per printed subtotal (including the grand total).
    if "Mutual Funds" in categories or "AIFs" in categories:
        subs = [leg.get("subtotal") for leg in categories.values()]
        tolerance = (len(subs) + 1) * 0.005 + 1e-8
        if (set(debt) != DEBT - {"Debt"} or None in subs
                or any(abs(sum(column) - t) > tolerance for column, t in zip(zip(*subs), total))):
            debt = {}
    row = dict(equity=equity[3] if equity else None, equity_inr=equity[2] if equity else None,
               debt=round(sum(v[3] for v in debt.values()), 2) if debt else None,
               debt_inr=round(sum(v[2] for v in debt.values()), 2) if debt else None,
               total=total[3], nsdl_v2=True)
    # The splits are transient inputs. Only the dated comparisons leave the build.
    a, b = (categories.get("Equity", {}).get(k) for k in ("secondary", "primary"))
    if equity and a and b and all(abs(x + y - z) < 0.011 for x, y, z in zip(a, b, equity)):
        row["_equity"] = dict(secondary=a[3], primary=b[3])
    if set(debt) == DEBT - {"Debt"}:
        row["_debt"] = dict(far=debt["Debt-FAR"][3], general=debt["Debt-General Limit"][3], vrr=debt["Debt-VRR"][3])
    return row


def parse_nsdl(html):
    """Daily custodian-confirmed FPI net, dated by report. Exclude month totals and derivatives."""
    from html import unescape

    tok = [" ".join(unescape(x).split()) for x in _tokens(html)]
    out, duplicates, cur, cat = {}, set(), None, None
    for i, x in enumerate(tok):
        if x.startswith("Daily Trends in FPI Derivative"):
            break
        # Exclude an unexpected unit, e.g. crore replacing the final USD
        # column. The archive can split the header across HTML elements.
        if x == "Reporting Date" and "Net Investment" in " ".join(tok[i:i + 12]):
            if not re.search(r"US\s*(?:\(?\$\)?|D)\s*(?:millions?|mn)\b", " ".join(tok[i:i + 12]), re.I):
                raise ValueError("Unrecognised NSDL investment unit")
        if x.lower().startswith("total for"):
            cur = None
        elif DATE_RE.match(x) and i + 1 < len(tok) and tok[i + 1] in {"Equity", *DEBT}:
            cur = dt.datetime.strptime(x, "%d-%b-%Y").date().isoformat()
            categories, cat, reference = {}, None, None
        elif cur and (m := re.fullmatch(r"Rs\.?\s*(\d+(?:\.\d+)?)", x)):
            reference = float(m[1])
            if not 0 < reference < 1e4:
                raise ValueError("Invalid NSDL conversion")
        elif cur and (x in ("Equity", "Hybrid", "Mutual Funds", "AIFs", "Debt") or x.startswith("Debt-")):
            cat = x
            categories.setdefault(cat, {})
        elif cur and x == "Total":
            total = _fpi_amount(tok[i + 1:i + 5])
            if cur in out:
                duplicates.add(cur)
            if total:
                out[cur] = _fpi_day(categories, total, reference)
            cur = None
        elif cur and cat and (x == "Sub-total" or x in ROUTES):
            k = ROUTES.get(x, "subtotal")
            leg = categories[cat]
            leg[k] = None if k in leg else _fpi_amount(tok[i + 1:i + 5])
    return {d: row for d, row in out.items() if d not in duplicates}


def nsdl_latest():
    return parse_nsdl(get(NSDL + "Latest.aspx", timeout=60, tries=4).text)


def nsdl_month(day, *, recheck=False):
    """NSDL archive: every reporting date of day's month up to day (one postback per month)."""
    s = requests.Session()
    u = NSDL + "Archive.aspx"
    h = get(u, session=s, timeout=10 if recheck else 60, tries=1 if recheck else 4).text
    form = dict(re.findall(r'name="(__[A-Z]+)" id="__[A-Z]+" value="([^"]*)"', h))
    d = day.strftime("%d-%b-%Y")
    form.update(__EVENTTARGET="btnSubmit1", __EVENTARGUMENT="", hdnDate=d, txtDate=d)
    err = None
    for k in range(1 if recheck else 3):
        try:
            r = s.post(u, data=form, headers=UA, timeout=10 if recheck else 90)
            r.raise_for_status()
            return parse_nsdl(r.text)
        except Exception as e:  # noqa: BLE001
            if recheck:
                raise
            err = e
            time.sleep(4 * (k + 1))
    raise err


# ---------------------------------------------------------------- Japan: MOF weekly securities transactions
MOF = "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv"
PERIOD_RE = re.compile(r"(\d{4})\s*[．.]\s*(\d{1,2})\s*[．.]\s*(\d{1,2})\s*[〜～~]\s*"
                       r"(?:(\d{4})\s*[．.]\s*)?(\d{1,2})\s*[．.]\s*(\d{1,2})")


def parse_mof(text):
    """Weekly net purchases in 100m JPY, keyed by the week's last day (Saturday). Columns: residents' purchases of
    foreign equity (3) and long-term debt (6); non-residents' purchases of Japanese equity (14) and long-term debt
    (17). Positive = net acquisition."""
    out = {}
    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue
        m = PERIOD_RE.search(row[0])
        if not m or len(row) < 18:
            continue
        y, m1, d1, y2, m2, d2 = map(int, m.groups(default="0"))
        end = dt.date(y2 or y + (m2 < m1), m2, d2)
        if end - dt.date(y, m1, d1) != dt.timedelta(days=6) or end.weekday() != 5:
            raise ValueError("Unexpected MOF weekly period")
        vals = dict(res_equity=num(row[3]), res_bonds=num(row[6]), nonres_equity=num(row[14]),
                    nonres_bonds=num(row[17]))
        if any(v is None for v in vals.values()):
            continue
        out[end.isoformat()] = vals
    return out


def mof_weekly():
    raw = get(MOF, timeout=60).content
    rows = parse_mof(raw.decode("cp932", errors="replace"))
    if not rows:
        raise ValueError("No weekly MOF periods in response")
    return rows


# ---------------------------------------------------------------- Hong Kong: Stock Connect southbound (Eastmoney)
EM_URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_DEAL_HISTORY"
          "&columns=TRADE_DATE,NET_DEAL_AMT,BUY_AMT,SELL_AMT&source=WEB&sortColumns=TRADE_DATE&sortTypes=-1"
          "&pageSize=500&pageNumber={page}&filter=(MUTUAL_TYPE%3D%22{kind}%22)")


def parse_em(doc):
    res = doc.get("result") or {}
    out = {}
    for r in res.get("data") or []:
        v = r.get("NET_DEAL_AMT")
        out[r["TRADE_DATE"][:10]] = None if v is None else float(v)      # a null is a gap, not a closure
    return out, int(res.get("pages") or 0)


def hk_southbound(since):
    """Mainland investors' net buying of Hong Kong stocks via Stock Connect (Shanghai + Shenzhen southbound), HKD mn
    by trade date, from Eastmoney's mirror of HKEX daily statistics (matches HKEX data_tab_daily buy/sell turnover).
    HKEX's own daily files only go back ~6 months."""
    legs = {}
    for kind, leg in (("002", "sse"), ("004", "szse")):
        page, pages, rows = 1, 1, {}
        while page <= pages:
            got, pages = parse_em(get(EM_URL.format(page=page, kind=kind), timeout=60).json())
            rows.update(got)
            if not got or min(got) < since:
                break
            page += 1
            time.sleep(0.5)
        legs[leg] = rows
    out = {}
    # A date with a record in either leg was a trading day; if a leg is absent or null the day is kept with None
    # (a missing session, so windows over it are withheld), never treated as a closure (Codex P1).
    for d in sorted(set(legs["sse"]) | set(legs["szse"])):
        if d < since:
            continue
        a, b = legs["sse"].get(d), legs["szse"].get(d)
        out[d] = dict(south=None if a is None or b is None else round(a + b, 2), sse=a, szse=b)
    if not out:
        raise RuntimeError("no Eastmoney southbound rows")
    return out


# ---------------------------------------------------------------- Vietnam: foreign net on HOSE (VNDirect)
def vn_foreign(since):
    """Foreign investors' net buying on HOSE (VNINDEX), VND, by trade date, from VNDirect's market data API (matches
    the CafeF daily foreign trading report)."""
    url = ("https://api-finfo.vndirect.com.vn/v4/foreigns?q=code:VNINDEX~tradingDate:gte:" + since +
           "&sort=tradingDate:desc&size=5000")
    out = {}
    for r in get(url, timeout=60).json().get("data") or []:
        v = r.get("netVal")
        out[r["tradingDate"][:10]] = dict(foreign=None if v is None else float(v), buy=r.get("buyVal"), sell=r.get("sellVal"))
    if not out:
        raise RuntimeError("no VNDirect foreign rows")
    return out


# ---------------------------------------------------------------- Philippines: PSE weekly report (daily net foreign)
PSE_URL = "https://documents.pse.com.ph/wp-content/uploads/sites/15/{y}/{m:02d}/page01_PSEWeeklyReport{wy}_wk{wk:02d}.pdf"
_PSE_ROW = re.compile(r"^(\d{2})-([A-Z][a-z]{2})(?:-(\d{2}))?\b(.*)$")
_MON = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}


def pse_cash(blocks):
    """Reconcile the two same-date page-one rows. Return one-sided PHP thousands."""
    if len(blocks) != 2:
        return None
    foreign, market = blocks
    # pypdf can omit both foreign gross legs and the market component
    # columns. The printed activity % independently checks the total.
    if (len(foreign), len(market)) not in ((9, 3), (11, 9)):
        return None
    number = r"\d+(?:,\d{3})*(?:\.\d+)?"
    if (not re.fullmatch(r"\d{1,3}\.\d{2}", foreign[-1])
            or any(not re.fullmatch(fr"-?{number}|\({number}\)", v) for v in foreign+market)):
        return None
    flow, trades = list(map(num, foreign[6:])), list(map(num, market))
    if (any(v is None or not math.isfinite(v) or not v.is_integer() for v in flow[:-1]+trades)
            or min(trades) < 0 or min(trades[-3:]) <= 0):
        return None
    net, gross, percent = flow[-3:]
    total = trades[-2]
    if (abs(net) > gross or (gross+abs(net))*1000 > 2*total or not 0 <= percent <= 100
            or (percent == 0 and len(flow) != 5)
            or abs(50000*gross/total - percent) > .00500001):
        return None
    if len(flow) == 5:
        buy, sell = flow[:2]
        if (min(buy, sell) < 0 or abs(buy-sell-net) > 1 or abs(buy+sell-gross) > 1
                or any(abs(trades[i]+trades[i+3]-trades[i+6]) > int(i == 1) for i in range(3))):
            return None
    return total / 1000


def parse_pse(text, wy, wk, *, include_cash=False):
    """Daily rows of the PSEi table on page 1 of the PSE weekly report: {date: {"foreign": net foreign buying, PHP
    thousand}} and the days marked "Trading Holiday" (a date line with no numbers). The first table on the page is the
    PSEi + Daily Foreign Transactions block; its numeric tokens are open, high, low, close, change, % change, net
    foreign, total foreign, foreign activity % (pypdf drops the buying and selling columns)."""
    rows, closed, blocks = {}, set(), {}
    for line in text.splitlines():
        m = _PSE_ROW.match(line.replace("|", " ").strip())
        if not m:
            continue
        dd, mon, yy, rest = m.groups()
        month = _MON.get(mon)
        if not month:
            continue
        y = 2000 + int(yy) if yy else wy - (month == 12 and wk <= 2) + (month == 1 and wk >= 52)
        day = dt.date(y, month, int(dd))
        if day.isocalendar()[:2] != (wy, wk) or day.weekday() > 4:
            continue                                   # dates elsewhere on the page (other tables, as-of notes)
        d = day.isoformat()
        blocks.setdefault(d, []).append(rest.split() if yy else [])
        if d in rows or d in closed:
            continue                                   # later tables on the page repeat the dates
        toks = [t for t in rest.split() if re.fullmatch(r"\(?-?[\d,]+(?:\.\d+)?\)?", t)]
        if not toks:
            closed.add(d)
        elif len(toks) >= 8:
            i = 8 if len(toks) == 11 else 6
            rows[d] = dict(foreign=num(toks[i]), total=num(toks[i+1]))
    units = re.search(r"Daily Foreign Transactions\s*\(in\s+([^)]+)\)", text, re.I)
    if include_cash and (not units or " ".join(units[1].lower().split()) == "thousand php"):
        for d, row in rows.items():
            cash = pse_cash(blocks[d])
            if cash is not None:
                row["_cash"] = cash
    return rows, closed


def pse_week(wy, wk):
    """One ISO week's PSE weekly report, or None if it is not posted. It is filed under the month of that week's
    Friday (published that Friday ~16:00-18:30 SGT); the next and previous month folders are tried too."""
    import pypdf                                    # only this source needs it
    fri = dt.date.fromisocalendar(wy, wk, 5)
    tries = [fri, fri + dt.timedelta(days=10), fri - dt.timedelta(days=10)]
    for t in tries:
        r = requests.get(PSE_URL.format(y=t.year, m=t.month, wy=wy, wk=wk), headers=UA, timeout=60)
        if r.status_code == 404 or not r.content.startswith(b"%PDF"):
            continue
        r.raise_for_status()
        text = pypdf.PdfReader(io.BytesIO(r.content)).pages[0].extract_text()
        return parse_pse(text, wy, wk, include_cash=True)
    return None


# ---------------------------------------------------------------- Korea: residents buying US stocks (KSD settlements)
# Korea Securities Depository (KSD, SEIBro) settlements of US stocks and ETFs, USD, by KSD settlement date. KSD books a
# US trade on the next weekday in Seoul, Korean and US holidays included, and the day after a US market holiday is
# zero. The page reprints KSD's 50 most-traded US names each day with purchases and sales. Against KSD's own totals
# for all US stocks (190 days, 5 Jan to 16 Nov 2026) the net of the 50 has a correlation of 0.98 a day and 0.94 over 20
# days. It gives direction and timing; a 20-day sum misses the total by USD 0.6bn on average and 2.3bn at worst.
KSD_PAGE = "https://grpick.com/whales/korean-retail"
KSD_SEED = pathlib.Path(__file__).with_name("ksd_us_seed.csv")
KSD_TOP = 50


def ksd_after_us_holiday(day):
    """True when the weekday before day was a US market holiday: nothing traded, so KSD has nothing to settle."""
    p = day - dt.timedelta(days=1)
    while p.weekday() > 4:
        p -= dt.timedelta(days=1)
    return p in holidays.financial_holidays("XNYS", years=p.year)


def _ksd_net(items):
    """Net purchases in USD mn of one day's 50 names. None unless the list is whole and every line adds up."""
    if len(items) != KSD_TOP or len({x["isin"] for x in items}) != KSD_TOP:
        return None
    net = 0.0
    for x in items:
        b, s, n = (float(x[k]) for k in ("buyAmtUsd", "sellAmtUsd", "netBuyAmtUsd"))
        if not all(map(math.isfinite, (b, s, n))) or min(b, s) < 0 or abs(b - s - n) > 2:
            return None
        net += n
    return round(net / 1e6, 2)


def parse_ksd(page):
    """{KSD settlement date: {net}} from one page: the month's list, and the day on show, which the page prints apart
    (its list leaves out settlement dates that are US holidays). Empty when the page says the day on show is not
    complete yet, which includes the empty day after a US holiday."""
    text = "".join(json.loads(f'"{p}"') for p in
                   re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', page, flags=re.S))
    read = json.JSONDecoder().raw_decode
    out = {}
    m = re.search(r'\{"days":\[(?:\]|\{"date")', text)
    if not m:
        raise ValueError("KSD page layout changed: no day list")
    side = {m[1]: read(text, m.end())[0] for m in re.finditer(r'"(buys|sells)":(?=\[)', text)}

    def row(x):                       # the day on show is listed as pointers into its two tables: "$13:...:buys:0"
        if isinstance(x, str):
            name, n = x.split(":")[-2:]
            return side[name][int(n)]
        return x
    for day in read(text, m.start())[0]["days"]:
        net = None if day.get("incomplete") else _ksd_net([row(x) for x in day["items"]])
        if net is not None:
            out[day["date"]] = dict(net=net)
    shown = re.findall(r'"selectedSettlementDate":"(\d{4}-\d{2}-\d{2})"', text)
    if len(set(shown)) == 1 and shown[0] not in out:
        net = _ksd_net([x for rows in side.values() for x in rows])
        if net is not None:
            out[shown[0]] = dict(net=net)
    return out


def ksd_seed():
    """2026 history. KSD's total for all US stocks to 16 Nov (basis total), then the 50 names (top50). 26 Nov is what
    brings November to KSD's published month total (month). closed = the day after a US market holiday."""
    with KSD_SEED.open(newline="") as f:
        return {r["date"]: dict(net=float(r["net"])) for r in csv.DictReader(f)}


def ksd_us(raw, through):
    """Refresh raw in place up to through, the last finished settlement day."""
    for d, row in ksd_seed().items():
        raw.setdefault(d, row)
    recent = [through - dt.timedelta(days=n) for n in range(21, -1, -1)]
    recent = [d for d in recent if d.weekday() < 5]

    def take(url):
        raw.update({d: v for d, v in parse_ksd(get(url).text).items() if d <= str(through)})
        for d in recent:
            if str(d) not in raw and ksd_after_us_holiday(d):
                raw[str(d)] = dict(net=0.0)
        return [d for d in recent if str(d) not in raw]
    missing = take(KSD_PAGE)
    if missing:                       # the page is empty while a day is incomplete, and starts afresh each month
        trade = missing[0] - dt.timedelta(days=1)
        while trade.weekday() > 4:
            trade -= dt.timedelta(days=1)
        take(f"{KSD_PAGE}?date={trade}")          # by US trade date; answers with that whole month


# Bank of Korea balance of payments, monthly: foreign equities bought by households and non-financial firms (item
# BOPF21142000), USD mn net. The official check on the KSD line. The public sample key returns 10 rows a call.
BOK = "https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/301Y013/M/{a}/{b}/BOPF21142000"
BOK_START = (2007, 1)


def bok_households(raw, today):
    """Refresh the last 10 months every run and fill older blocks of 10 months once."""
    n0, n1 = (y * 12 + m - 1 for y, m in (BOK_START, (today.year, today.month)))
    ym = lambda n: f"{n // 12}{n % 12 + 1:02d}"  # noqa: E731
    have = {int(k[:4]) * 12 + int(k[5:]) - 1 for k in raw}
    blocks = [(n1 - 10, n1 - 1)] + [(a, min(a + 9, n1 - 11)) for a in range(n0, n1 - 10, 10)
                                    if not set(range(a, min(a + 9, n1 - 11) + 1)) <= have]
    for a, b in blocks:
        rows = get(BOK.format(a=ym(a), b=ym(b)), timeout=30).json()["StatisticSearch"]["row"]
        for r in rows:
            v = num(r["DATA_VALUE"])
            if v is not None and r["UNIT_NAME"].strip() == "백만달러":
                raw[f"{r['TIME'][:4]}-{r['TIME'][4:]}"] = dict(hh=v)


# ---------------------------------------------------------------- FX: completed 17:00 New York closes
NY = ZoneInfo("America/New_York")


def _chart(sym, query, timeout=60):
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?{query}", timeout=timeout)
    return r.json()["chart"]["result"][0]


def completed_fx(daily, hourly, now, *, require_hourly=False):
    """Completed 17:00 New York closes keyed by ISO New York date (AGENTS.md: FX closes at 17:00 NY; a live quote must
    never stand in for a close). From the hourly bars: the close of the bar that starts 16:00 NY (or the last earlier
    bar of that day when 16:00 has no trade), once that day's 17:00 close has passed. Older days (before the hourly history, ~730 days) use the same proxy as Drivers: the next calendar
    day's daily open, weekdays only, so a Monday open never stands in for Friday. Unfinished sessions are never
    included."""
    out = {}
    tz = ZoneInfo(daily.get("meta", {}).get("exchangeTimezoneName") or "UTC")
    q = daily["indicators"]["quote"][0]
    opens = {}
    for t, o in zip(daily.get("timestamp") or [], q.get("open") or []):
        d = dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone(tz).date()
        if o and o > 0 and math.isfinite(o) and d not in opens:
            opens[d] = float(o)
    hq = (hourly.get("indicators", {}).get("quote") or [{}])[0]
    # Thin pairs (VND) often have no 16:00 bar: then the last finished bar of that New York day before 17:00 is the
    # close (the last traded rate at the close), never a bar from after 17:00 or an unfinished one.
    native, at = {}, {}
    for t, c in zip(hourly.get("timestamp") or [], hq.get("close") or []):
        start = dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone(NY)
        close = start.replace(hour=17, minute=0, second=0, microsecond=0)
        if (start + dt.timedelta(hours=1) <= min(now, close) and c and c > 0 and math.isfinite(c)
                and start >= at.get(start.date(), start)):
            native[start.date()], at[start.date()] = float(c), start
    if require_hourly and not any(d.weekday() < 5 and dt.datetime(d.year,d.month,d.day,17,tzinfo=NY) <= now
                                  for d in native):
        raise ValueError("No completed hourly FX observations")
    cut = min(native) if native else None
    for d, o in opens.items():
        prev = d - dt.timedelta(days=1)
        if prev.weekday() < 5 and (cut is None or prev < cut) and (prev + dt.timedelta(days=1)) <= now.astimezone(NY).date():
            out[prev.isoformat()] = o
    for d, c in native.items():
        if d.weekday() < 5 and dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY) <= now:   # that day has closed
            out[d.isoformat()] = c
    return dict(sorted(out.items()))


def yahoo_fx(sym, now=None):
    """Completed 17:00 NY closes of a Yahoo FX symbol (e.g. KRW=X = KRW per USD) since 2005 (the MOF weekly series
    runs from 2005), keyed by ISO date."""
    now = now or dt.datetime.now(dt.timezone.utc)
    daily = _chart(sym, f"period1=1104537600&period2={int(time.time())}&interval=1d")
    hourly = _chart(sym, "range=730d&interval=60m")
    for doc, allowed in ((daily, ("1d",)), (hourly, ("60m", "1h"))):
        meta = doc.get("meta") or {}
        # Yahoo can return the full USD pair for a short alias, e.g. JPY=X.
        if meta.get("symbol") not in (sym, "USD"+sym) or meta.get("dataGranularity") not in allowed:
            raise ValueError(f"Unexpected FX instrument or interval for {sym}")
    out = completed_fx(daily, hourly, now, require_hourly=True)
    if not out:
        raise RuntimeError(f"no completed Yahoo closes for {sym}")
    return out
