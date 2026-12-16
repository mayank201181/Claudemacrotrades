"""Fetchers for the Asia flows tab. Every source here answers from outside its home country (checked 16 Dec 2026
from a cloud machine); SEIBro (Korea residents' overseas buying) does not: since about Nov 2026 it serves a
"SERVICE NOTICE: Access Restrictions for Overseas IP Addresses" page to every non-Korean IP, so it is not used.

Each fetcher returns plain dicts keyed by ISO date. Units are the publisher's own; build.py converts to USD mn.
"""
import csv
import datetime as dt
import io
import re
import time
from zoneinfo import ZoneInfo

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
def naver_day(market, day):
    """KOSPI or KOSDAQ net buying by investor on one day, in 100m KRW (억원). None on a non-trading day
    (Naver answers all zeros)."""
    r = get(f"https://m.stock.naver.com/api/index/{market}/trend?bizdate={day:%Y%m%d}", timeout=30)
    j = r.json()
    v = dict(personal=num(j.get("personalValue")), foreign=num(j.get("foreignValue")),
             institutional=num(j.get("institutionalValue")))
    if all(not x for x in v.values()):
        return None
    return v


# ---------------------------------------------------------------- Taiwan: TWSE BFI82U
TWSE_FOREIGN = "Foreign Investors include Mainland Area Investors"


def parse_twse(j):
    if j.get("stat") != "OK":
        return None
    out = {}
    for row in j.get("data", []):
        name = row[0]
        if name.startswith(TWSE_FOREIGN):
            out["foreign"] = num(row[3])
        elif name == "Foreign Dealers":
            out["foreign_dealers"] = num(row[3])
        elif name.startswith("Securities Investment Trust"):
            out["trusts"] = num(row[3])
    if out.get("foreign") is None:
        return None
    out["foreign"] += out.get("foreign_dealers") or 0.0
    return out


def twse_day(day):
    """Net buying by foreign investors (incl. foreign dealers) on the TWSE, in TWD. None on holidays.
    TWSE's firewall answers weekend dates with a security page, so callers ask for weekdays only."""
    r = get(f"https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate={day:%Y%m%d}&response=json", timeout=30)
    if not r.text.lstrip().startswith("{"):
        raise RuntimeError("TWSE security page")
    return parse_twse(r.json())


# ---------------------------------------------------------------- India: NSDL daily FPI trends
NSDL = "https://www.fpi.nsdl.co.in/web/Reports/"
DATE_RE = re.compile(r"^\d{2}-[A-Z][a-z]{2}-\d{4}$")


def _tokens(html):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", "|", t).replace("&nbsp;", " ")
    return [x.strip() for x in t.split("|") if x.strip()]


def parse_nsdl(html):
    """Daily FPI net investment (USD mn as NSDL converts it, and INR crore) per reporting date: equity, debt
    (every Debt* category: General limit, VRR, FAR), and total. NSDL reports T-1 trades on date T."""
    tok = _tokens(html)
    out, cur, cat = {}, None, None
    i = 0
    while i < len(tok):
        x = tok[i]
        if x.startswith("Daily Trends in FPI Derivative"):
            break
        if x.lower().startswith("total for"):          # archive month summary: not a reporting date
            cur, cat = None, None
            i += 1
            continue
        if DATE_RE.match(x) and i + 1 < len(tok) and tok[i + 1] in ("Equity", "Debt", "Debt-General Limit"):
            cur = dt.datetime.strptime(x, "%d-%b-%Y").date().isoformat()
            out[cur] = dict(equity=0.0, debt=0.0, total=None, equity_inr=0.0, debt_inr=0.0)
            cat = None
        elif cur and (x in ("Equity", "Hybrid", "Mutual Funds", "AIFs") or x.startswith("Debt")):
            cat = x
        elif cur and x in ("Sub-total", "Total"):
            nums = [num(v) for v in tok[i + 1:i + 5]]
            if len(nums) == 4 and all(v is not None for v in nums):
                if x == "Total":
                    out[cur]["total"] = nums[3]
                    cat = None
                elif cat == "Equity":
                    out[cur]["equity"] += nums[3]
                    out[cur]["equity_inr"] += nums[2]
                elif cat and cat.startswith("Debt"):
                    out[cur]["debt"] += nums[3]
                    out[cur]["debt_inr"] += nums[2]
                i += 4
        i += 1
    return {d: v for d, v in out.items() if v["total"] is not None}


def nsdl_latest():
    return parse_nsdl(get(NSDL + "Latest.aspx", timeout=60, tries=4).text)


def nsdl_month(day):
    """NSDL archive: every reporting date of day's month up to day (one postback per month)."""
    s = requests.Session()
    u = NSDL + "Archive.aspx"
    h = get(u, session=s, timeout=60, tries=4).text
    form = dict(re.findall(r'name="(__[A-Z]+)" id="__[A-Z]+" value="([^"]*)"', h))
    d = day.strftime("%d-%b-%Y")
    form.update(__EVENTTARGET="btnSubmit1", __EVENTARGUMENT="", hdnDate=d, txtDate=d)
    err = None
    for k in range(3):
        try:
            r = s.post(u, data=form, headers=UA, timeout=90)
            r.raise_for_status()
            return parse_nsdl(r.text)
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(4 * (k + 1))
    raise err


# ---------------------------------------------------------------- Japan: MOF weekly securities transactions
MOF = "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv"
PERIOD_RE = re.compile(r"(\d{4})\s*[．.]\s*(\d{1,2})\s*[．.]\s*(\d{1,2})\s*[〜～~]\s*(\d{1,2})\s*[．.]\s*(\d{1,2})")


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
        y, m1, _d1, m2, d2 = map(int, m.groups())
        end = dt.date(y + (1 if m2 < m1 else 0), m2, d2)
        vals = dict(res_equity=num(row[3]), res_bonds=num(row[6]), nonres_equity=num(row[14]),
                    nonres_bonds=num(row[17]))
        if any(v is None for v in vals.values()):
            continue
        out[end.isoformat()] = vals
    return out


def mof_weekly():
    raw = get(MOF, timeout=60).content
    return parse_mof(raw.decode("cp932", errors="replace"))


# ---------------------------------------------------------------- Hong Kong: Stock Connect southbound (Eastmoney)
EM_URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_DEAL_HISTORY"
          "&columns=TRADE_DATE,NET_DEAL_AMT,BUY_AMT,SELL_AMT&source=WEB&sortColumns=TRADE_DATE&sortTypes=-1"
          "&pageSize=500&pageNumber={page}&filter=(MUTUAL_TYPE%3D%22{kind}%22)")


def parse_em(doc):
    res = doc.get("result") or {}
    out = {}
    for r in res.get("data") or []:
        if r.get("NET_DEAL_AMT") is None:
            continue
        out[r["TRADE_DATE"][:10]] = float(r["NET_DEAL_AMT"])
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
    for d in sorted(set(legs["sse"]) | set(legs["szse"])):
        if d < since or d not in legs["sse"] or d not in legs["szse"]:
            continue
        out[d] = dict(south=round(legs["sse"][d] + legs["szse"][d], 2), sse=legs["sse"][d], szse=legs["szse"][d])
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
        if r.get("netVal") is not None:
            out[r["tradingDate"][:10]] = dict(foreign=float(r["netVal"]), buy=r.get("buyVal"), sell=r.get("sellVal"))
    if not out:
        raise RuntimeError("no VNDirect foreign rows")
    return out


# ---------------------------------------------------------------- FX: completed 17:00 New York closes
NY = ZoneInfo("America/New_York")


def _chart(sym, query, timeout=60):
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?{query}", timeout=timeout)
    return r.json()["chart"]["result"][0]


def completed_fx(daily, hourly, now):
    """Completed 17:00 New York closes keyed by ISO New York date (AGENTS.md: FX closes at 17:00 NY; a live quote must
    never stand in for a close). From the hourly bars: the close of the bar that starts 16:00 NY, once that bar has
    finished. Older days (before the hourly history, ~730 days) use the same proxy as Drivers: the next calendar
    day's daily open, weekdays only, so a Monday open never stands in for Friday. Unfinished sessions are never
    included."""
    out = {}
    tz = ZoneInfo(daily.get("meta", {}).get("exchangeTimezoneName") or "UTC")
    q = daily["indicators"]["quote"][0]
    opens = {}
    for t, o in zip(daily.get("timestamp") or [], q.get("open") or []):
        d = dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone(tz).date()
        if o and d not in opens:
            opens[d] = float(o)
    hq = (hourly.get("indicators", {}).get("quote") or [{}])[0]
    native = {}
    for t, c in zip(hourly.get("timestamp") or [], hq.get("close") or []):
        start = dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone(NY)
        if (start.hour, start.minute) == (16, 0) and start + dt.timedelta(hours=1) <= now and c:
            native[start.date()] = float(c)
    cut = min(native) if native else None
    for d, o in opens.items():
        prev = d - dt.timedelta(days=1)
        if prev.weekday() < 5 and (cut is None or prev < cut) and (prev + dt.timedelta(days=1)) <= now.astimezone(NY).date():
            out[prev.isoformat()] = o
    for d, c in native.items():
        if d.weekday() < 5:
            out[d.isoformat()] = c
    return dict(sorted(out.items()))


def yahoo_fx(sym, now=None):
    """Completed 17:00 NY closes of a Yahoo FX symbol (e.g. KRW=X = KRW per USD) since 2005 (the MOF weekly series
    runs from 2005), keyed by ISO date."""
    now = now or dt.datetime.now(dt.timezone.utc)
    daily = _chart(sym, f"period1=1104537600&period2={int(time.time())}&interval=1d")
    hourly = _chart(sym, "range=730d&interval=60m")
    out = completed_fx(daily, hourly, now)
    if not out:
        raise RuntimeError(f"no completed Yahoo closes for {sym}")
    return out
