"""Independent, read-only History checks. No access to the ingestion queue or its caches.

Secondary checks compare exact listed instruments and publications of the same
fixing. The daily sample instead reads the same publisher again, using a new
HTTP request and an exact session join. Neither path ever repairs a shard.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, time
from html import unescape
from io import StringIO
import json
from math import isclose, isfinite
from random import Random
import re
from threading import Lock
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from hybrid import market_sources as market
from vol import cboe

CODE = "publisher_sample"
SEED = 20261213
SAMPLE = 20
MAX_ATTEMPTS = 40
MAX_BYTES = 5_000_000
H15 = "https://www.federalreserve.gov/releases/h15/"
NYFED = "https://markets.newyorkfed.org/api/rates/secured/sofr/search.json"
NIKKEI = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv"
TWSE = "https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK"
CSI = "https://www.csindex.com.cn/csindex-home/perf/index-perf"
FRED = "https://fred.stlouisfed.org"
NAS = "https://api.nasdaq.com/api/quote/"
ECB = "https://data-api.ecb.europa.eu/service/data/YC/"
BOC = "https://www.bankofcanada.ca/valet/observations/"
ADB = "https://asianbondsonline.adb.org/xml/government_bond_yields_xml.php"
SWEA = "https://api.riksbank.se/swea/v1/Observations/"
NORGES = "https://data.norges-bank.no/api/data/GOVT_GENERIC_RATES/B..GBON?format=csv"
US_ETFS = frozenset("BIZD CPER EEM EFA EWZ FXI GLD KRE QQQ SPY TLT USO".split())
US_INDICES = {"IXIC": ("^IXIC", "COMP"), "NDX": ("^NDX", "NDX"), "SOX": ("^SOX", "SOX")}
H15_KEYS = {"DTB3", "DCPF3M", *market.SLOPES}
FRED_REFS = {"SPX": ("yahoo", "^GSPC", "SP500"), "DJI": ("yahoo", "^DJI", "DJIA"),
             "ESTR": ("countries", "EU.overnight_fix", "ECBESTRVOLWGTTRMDMNRT")}


class _DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _download(url, timeout):
    # URLs are built exclusively from constants and validated symbols below.
    # Never follow redirects, use cookies, replay headers or touch cache files.
    req = Request(url, headers={"User-Agent": "MacroDesk-History/1.0 (public quotes)",
                                "Cache-Control": "no-cache"})
    with build_opener(_DirectOnly()).open(req, timeout=timeout) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Oversize publisher response")
    return data


class _Reads:
    """Coalesce identical public files within this check only, never across runs."""

    def __init__(self, budget, fetch):
        self.fetch = fetch or _download
        self.deadline = monotonic() + budget
        self.blocked, self.files = set(), {}
        self.locks, self.next = defaultdict(Lock), defaultdict(float)
        # The last acquisition request may have just used one of SWEA's
        # five anonymous slots per minute. Space even the first reread.
        if self.fetch is _download:
            self.next["api.riksbank.se"] = monotonic() + 12.2

    def _one(self, url):
        host = urlsplit(url).hostname
        with self.locks[host]:
            if host in self.blocked:
                return None, "publisher_unavailable"
            delay = max(0, self.next[host] - monotonic())
            if monotonic() + delay >= self.deadline:
                return None, "sample_timeout"
            if delay:
                sleep(delay)
            left = self.deadline - monotonic()
            if host in self.blocked:
                return None, "publisher_unavailable"
            if left <= 0:
                return None, "sample_timeout"
            if self.fetch is _download:
                spacing = {"query1.finance.yahoo.com": 2, "api.riksbank.se": 12.2}
                self.next[host] = monotonic() + spacing.get(host, 1)
        try:
            return self.fetch(url, timeout=min(16, left)), ""
        except HTTPError as exc:
            if exc.code in (401, 403, 429, 503):
                self.blocked.add(host)
        except Exception:
            pass
        return None, "publisher_unavailable"

    def load(self, urls):
        pending = list(dict.fromkeys(url for url in urls if url not in self.files))
        # Separate hosts rather than consuming the worker pool on one publisher.
        groups = defaultdict(list)
        for url in pending:
            groups[urlsplit(url).hostname].append(url)

        def group(batch):
            return [(url, self._one(url)) for url in batch]

        lanes = []
        for host, batch in groups.items():
            n = 2 if host in ("query1.finance.yahoo.com", "api.nasdaq.com") else 1
            lanes.extend(batch[i::n] for i in range(n))
        with ThreadPoolExecutor(max_workers=6) as workers:
            for entries in workers.map(group, lanes):
                self.files.update(entries)


def _number(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        n = float(str(v).strip().replace(",", "").removeprefix("$"))
    except ValueError:
        return None
    return n if isfinite(n) else None


def _rows(pairs, *, scale=1, fmt="%Y-%m-%d"):
    rows = {}
    for stamp, raw in pairs:
        value = _number(raw)
        if not stamp or value is None:
            continue
        day = datetime.strptime(stamp.strip(), fmt).date().isoformat()
        if day in rows and rows[day] != scale * value:
            raise ValueError("Conflicting publisher records")
        rows[day] = scale * value
    return rows


def _csv(raw, delimiter=","):
    return csv.DictReader(StringIO(raw.decode("utf-8-sig")), delimiter=delimiter)


def _fred(raw, code, scale):
    rows = _csv(raw)
    if rows.fieldnames not in (["observation_date", code], ["DATE", code]):
        raise ValueError("Unexpected FRED series")
    return _rows(((r[rows.fieldnames[0]], r[code]) for r in rows), scale=scale)


def _treasury(raw, label, scale):
    return _rows(((r["date"], r[label]) for row in _csv(raw)
                  for r in [{k.strip().lower(): v for k, v in row.items()}]),
                 fmt="%m/%d/%Y", scale=scale)


def _h15(raw):
    """H.15 repeats '3-month' and '10-year'. Require the correct parent section."""
    heading = ""
    rates = {}
    dates = []
    for tr in re.findall(r"<tr\b.*?</tr>", raw.decode(), re.I | re.S):
        cells = [" ".join(unescape(re.sub("<[^>]+>", " ", cell)).split())
                 for cell in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", tr, re.I | re.S)]
        if not cells:
            continue
        label = cells[0]
        if label == "Instruments":
            dates = cells[1:]
            continue
        if label.startswith(("Financial", "Nonfinancial", "Treasury bills (secondary market)",
                             "Nominal", "Inflation indexed", "Bank prime loan")):
            heading = label
            continue
        key = None
        if label == "3-month":
            if heading == "Financial":
                key = "DCPF3M"
            elif heading.startswith("Treasury bills (secondary market)"):
                key = "DTB3"
        if heading.startswith("Nominal") and re.fullmatch(r"(2|5|10|30)-year", label):
            key = "US" + label.split("-")[0] + "Y"
        if key and dates:
            rates[key] = _rows(zip(dates, cells[1:], strict=True), fmt="%Y %b %d", scale=100)
    for key, (pos, neg) in market.SLOPES.items():
        a, b = rates.get(pos, {}), rates.get(neg, {})
        rates[key] = {d: a[d] - b[d] for d in a.keys() & b.keys()}
    return rates


def _nasdaq(raw, code):
    body = json.loads(raw)
    if body["status"]["rCode"] != 200 or body["data"]["symbol"] != code:
        raise ValueError("Wrong Nasdaq security")
    rows = body["data"]["tradesTable"]["rows"]
    return _rows(((r["date"], r["close"]) for r in rows), fmt="%m/%d/%Y")


def _china(raw, symbol, name):
    body = json.loads(raw)
    if body["success"] is not True or any(
            x["indexCode"] != symbol or x["indexNameEn"] != name for x in body["data"]):
        raise ValueError("Wrong CSI series")
    return _rows(((x["tradeDate"], x["close"]) for x in body["data"]), fmt="%Y%m%d")


def _taiwan(raw):
    payload = json.loads(raw)
    date_ix, close_ix = (payload["fields"].index(n) for n in ("Date", "TAIEX"))
    return _rows(((r[date_ix], r[close_ix]) for r in payload["data"]), fmt="%Y/%m/%d")


def _reference(key, spec, first, day):
    """Return only comparable, same-cut secondary publications in stored units."""
    feed, code = spec.get("feed"), spec.get("symbol")
    if feed == "yahoo" and spec.get("unit") == "price":
        if key in US_ETFS and code == key:
            kind, ticker = "etf", key
        elif key in US_INDICES and code == US_INDICES[key][0]:
            kind, ticker = "index", US_INDICES[key][1]
        else:
            kind = None
        if kind:
            url = f"{NAS}{ticker}/historical?assetclass={kind}&limit=20000&fromdate={first}&todate={day}"
            return "Nasdaq", url, lambda b: _nasdaq(b, ticker)
        if (key, code) == ("N225", "^N225"):
            return "Nikkei Indexes", NIKKEI, lambda b: _rows(
                ((r["Date of Data"], r["Close"]) for r in csv.DictReader(
                    StringIO(b.decode("cp932", "replace"))) if r["Date of Data"][:1].isdigit()),
                fmt="%Y/%m/%d")
        if (key, code) == ("TAIEX", "^TWII"):
            return "TWSE", f"{TWSE}?date={day:%Y%m}01&response=json", _taiwan
        if (key, code) == ("SSEC", "000001.SS"):
            url = f"{CSI}?indexCode=000001&startDate={first.replace('-', '')}&endDate={day:%Y%m%d}"
            return "China Securities Index", url, lambda b: _china(b, "000001", "SSE Index")
    if (key in FRED_REFS and (feed, code) == FRED_REFS[key][:2]
            and spec.get("unit") == ("bp" if key == "ESTR" else "price")):
        ticker = FRED_REFS[key][2]
        return "FRED", f"{FRED}/graph/fredgraph.csv?id={ticker}", lambda b: _fred(
            b, ticker, 100 if key == "ESTR" else 1)
    if code != key or spec.get("unit") != "bp":
        return None
    if feed == "fred" and key == "SOFR99":
        url = NYFED + f"?startDate={first}&endDate={day}"
        return "New York Fed", url, lambda b: _rows(
            ((r["effectiveDate"], r["percentPercentile99"]) for r in json.loads(b)["refRates"]
             if r["type"] == "SOFR"), scale=100)
    if feed == "fred" and key in ("DFII10", "T10YIE"):
        label = "Treasury real 10Y" if key == "DFII10" else "Treasury 10Y par less real"
        period = day.year if day.year > 2023 else "2003-2023"
        url = market.TREASURY + f"par-real-yield-curve-rates-{period}.csv"
        return label, url, lambda b: _treasury(b, "10 yr", 100)
    if key in H15_KEYS and feed == ("slope" if key in market.SLOPES else "fred"):
        return "Federal Reserve H.15", H15, lambda b: _h15(b).get(key, {})


def _windows(key, url, days):
    if key == "TAIEX":
        # Official exchange reports are monthly. Cover the previous session
        # and the review tail without hundreds of requests for a cold scan.
        months = sorted({day[:7].replace("-", "") for day in days}, reverse=True)
        return [f"{TWSE}?date={m}01&response=json" for m in months[:3]]
    if key not in ("DFII10", "T10YIE"):
        return [url]
    # Real rates start in 2003. Treasury supplies combined archives until
    # 2023 and annual files thereafter. Request both legs for breakevens.
    first, last = int(days[0][:4]), int(days[-1][:4])
    years = list(range(last, max(first - 1, 2023), -1))
    if first <= 2023:
        years.append("2003-2023")
    files = [market.TREASURY + f"par-real-yield-curve-rates-{y}.csv" for y in years]
    if key == "T10YIE":
        files += [u.replace("par-real-", "par-").replace("2003-2023", "1990-2023") for u in files]
    return files


def add_references(book, *, fetch=None):
    reads, pending = _Reads(90, fetch), {}
    for key, spec in sorted(book.specs.items()):
        if (not book.dates(key) or book.secondary.get(key)
                or spec.get("source") in ("Investing.com", "No active feed")
                or spec.get("second_feed") not in (None, "", "investing")):
            continue
        # The first scored jump needs the previous actual observation,
        # which can be more than one calendar day before the window.
        dates, stored = book.dates(key), book.data[key]["d"]
        before = max(0, bisect_left(stored, dates[0]) - 1)
        try:
            first = date.fromisoformat(stored[before]).isoformat()
            ref = _reference(key, spec, first, date.fromisoformat(dates[-1]))
        except (TypeError, ValueError):
            continue
        if ref:
            days = stored[before:]
            pending[key] = ref, days, _windows(key, ref[1], days)
    reads.load(url for _, _, files in pending.values() for url in files)
    for key, ((name, url, parse), days, files) in pending.items():
        spec = book.specs[key]
        spec["accuracy_reference"] = True
        spec["accuracy_link"] = name, url
        series, par = {}, {}
        for path in files:
            raw, _ = reads.files[path]
            if not raw:
                continue
            try:
                target = par if key == "T10YIE" and "par-real-" not in path else series
                target.update(parse(raw))
            except Exception:
                continue
        if key == "T10YIE":
            series = {d: par[d] - series[d] for d in par.keys() & series.keys()}
        book.secondary[key] = {d: series[d] for d in days if d in series}


def _yahoo(raw, ticker, day, hour=None):
    result, = json.loads(raw)["chart"]["result"]
    meta = result["meta"]
    if meta["symbol"] != ticker:
        raise ValueError("Wrong Yahoo symbol")
    if hour is not None:
        if meta["dataGranularity"] not in ("1h", "60m") or meta["instrumentType"] != "CURRENCY":
            raise ValueError("Expected hourly FX")
    else:
        typ = "FUTURE" if ticker.endswith("=F") else (
            "ETF" if ticker in US_ETFS or ticker == "510300.SS" else "INDEX")
        if meta["dataGranularity"] != "1d" or meta["instrumentType"] != typ:
            raise ValueError("Wrong frequency or security type")
        zone = ZoneInfo(meta["exchangeTimezoneName"])
    closes = result["indicators"]["quote"][0]["close"]
    for stamp, close in zip(result["timestamp"], closes, strict=True):
        if (stamp == hour if hour is not None else datetime.fromtimestamp(stamp, zone).date() == day):
            return _number(close)


def _eia(raw, day):
    import xlrd
    archive = xlrd.open_workbook(file_contents=raw)
    sheet = archive.sheet_by_name("Data 1")
    for i in reversed(range(sheet.nrows)):
        if (sheet.cell_type(i, 0) == xlrd.XL_CELL_DATE and
                xlrd.xldate_as_datetime(sheet.cell_value(i, 0), archive.datemode).date() == day):
            return _number(sheet.cell_value(i, 1))


def _adb(raw, label, day):
    root = ET.fromstring(raw)
    header = root.findall("head/column")[1].text
    if "Latest" in header and day in header:
        for row in root.findall("row"):
            if row.findtext("cell").strip() == label:
                return _number(row.findall("cell")[1].text)


def _curve(key, spec, stamp):
    """Read labelled official nodes directly. Never infer a node from its position."""
    match = re.fullmatch(r"CRV_([A-Z]{2})_GOV_(\d+)Y", key)
    if not match or spec.get("unit") != "%":
        return None
    cc, n = match.groups()
    source, symbol = spec.get("source"), spec.get("symbol")
    if source == "AsianBondsOnline" and symbol == f"{n} year":
        return ADB + "?economy=" + cc, lambda b: _adb(b, symbol, stamp)
    if cc == "US" and source == "US Treasury" and symbol == f"{n} yr":
        period = stamp[:4] if stamp >= "2024" else "1990-2023"
        url = market.TREASURY + f"par-yield-curve-rates-{period}.csv"
        return url, lambda b: _treasury(b, symbol, 1).get(stamp)
    if cc == "JP" and source == "Japan MoF" and symbol == n + "Y":
        return market.MOF + "jgbcme.csv", lambda b: _rows(
            ((r["Date"], r[symbol]) for r in csv.DictReader(b.decode("cp932", "replace").splitlines()[1:])
             if r.get("Date", "")[:1].isdigit()), fmt="%Y/%m/%d").get(stamp)
    if cc == "CA" and source == "Bank of Canada" and symbol == f"BD.CDN.{n}YR.DQ.YLD":
        return BOC + symbol + "/json?recent=30", lambda b: _rows(
            (r["d"], r[symbol]["v"]) for r in json.loads(b)["observations"] if symbol in r).get(stamp)
    if cc == "NO" and source == "Norges Bank" and symbol == n + "Y":
        return NORGES, lambda b: _rows((r["TIME_PERIOD"], r["OBS_VALUE"]) for r in _csv(b, ";")
                                       if r["INSTRUMENT_TYPE"] == "GBON" and r["TENOR"] == symbol).get(stamp)
    if cc == "SE" and source == "Sveriges Riksbank" and symbol == f"SEGVB{n}YC":
        return SWEA + f"{symbol}/{stamp}/{stamp}", lambda b: _rows(
            (r["date"], r["value"]) for r in json.loads(b)).get(stamp)
    if cc == "DE" and source == "Bundesbank":
        code = f"D.I.ZST.ZI.EUR.S1311.B.A604.R{int(n):02}XX.R.A.A._Z._Z.A"
        if symbol == "BBSIS." + code:
            url = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/" + code + "?format=csv"
            return url, lambda b: _rows((r[0], r[1].replace(",", ".")) for r in
                                        csv.reader(b.decode("utf-8-sig").splitlines(), delimiter=";")
                                        if len(r) > 1 and r[0] == stamp).get(stamp)
    if cc == "EU" and source == "ECB" and symbol == f"B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{n}Y":
        return ECB + symbol + "?lastNObservations=30&format=csvdata", lambda b: _rows(
            (r["TIME_PERIOD"], r["OBS_VALUE"]) for r in _csv(b) if r["KEY"] == "YC." + symbol).get(stamp)


def _primary(key, spec, stamp):
    """Closed routing table. No registry URL, fallback, comparator or credential is used."""
    feed, code = spec.get("feed"), spec.get("symbol", "")
    day = date.fromisoformat(stamp)
    if feed == "curve":
        return _curve(key, spec, stamp)
    if (feed == "listed" and key == "CSI300" and code == "000300"
            and spec.get("source") == "China Securities Index"):
        url = f"{CSI}?indexCode=000300&startDate={day:%Y%m%d}&endDate={day:%Y%m%d}"
        return url, lambda b: _china(b, "000300", "CSI 300").get(stamp)
    if (feed in ("yahoo", "listed") and spec.get("source") == "Yahoo Finance"
            and key not in {"MOVE", "SOFR3"} and re.fullmatch(r"\^?[A-Z0-9.-]+(?:=F)?", code)):
        url = market.YAHOO + quote(code, safe="") + "?range=1mo&interval=1d"
        return url, lambda b: _yahoo(b, code, day)
    if feed == "nyhour" and code == key + "=X" and re.fullmatch("[A-Z]{6}", key):
        # Only the real 16:00–17:00 NY hour. No daily FX, no carried close.
        hour = int(datetime.combine(day, time(16), ZoneInfo("America/New_York")).timestamp())
        url = market.YAHOO + quote(code, safe="") + f"?interval=60m&period1={hour}&period2={hour + 3600}"
        return url, lambda b: _yahoo(b, code, day, hour)
    if feed == "cboe" and code == key and code in {i.ticker for i in cboe.INDICES}:
        return cboe.HISTORY.format(code), lambda b: _rows(
            ((r["DATE"], r.get("CLOSE") or r.get(code)) for r in _csv(b)),
            fmt="%m/%d/%Y").get(stamp)
    if feed == "fred" and code == key and re.fullmatch("[A-Z0-9]+", code):
        scale = 100 if spec["unit"] == "bp" else 1
        return f"{FRED}/graph/fredgraph.csv?id={code}", lambda b: _fred(b, code, scale).get(stamp)
    if feed == "eia":
        energy = market.ENERGY.get(key.removesuffix("_SPOT"))
        if energy and key.endswith("_SPOT") and code == energy[2]:
            url = f"https://www.eia.gov/dnav/{energy[1]}/hist_xls/{code}d.xls"
            return url, lambda b: _eia(b, day)


def _candidates(book):
    groups = defaultdict(list)
    for key, spec in sorted(book.specs.items()):
        dates = book.dates(key)
        if not dates or spec.get("source") in ("No active feed", "Investing.com"):
            continue
        day = dates[-1]
        try:
            request = _primary(key, spec, day)
        except (ValueError, KeyError, TypeError):
            continue
        if request:
            groups[spec["asset_class"]].append((key, day, *request))
    # Stratify across available asset classes. Stable order before shuffling
    # makes the draw independent of the fetch workers' completion sequence.
    rng = Random(f"{SEED}:{book.asof}")
    buckets = list(groups.values())
    for bucket in buckets:
        rng.shuffle(bucket)
    sequence = []
    while any(buckets):
        rng.shuffle(buckets)
        sequence.extend(bucket.pop() for bucket in buckets if bucket)
    return sequence


def _compare(book, key, day, direct):
    expected = book.col(key).get(day)
    if (type(expected) not in (float, int) or not isfinite(expected)
            or direct is None or not isfinite(direct)):
        book.skip(key, CODE, "missing_observation")
        return False
    spec = book.specs[key]
    rates = spec["asset_class"] == "Rates" and spec["unit"] in ("bp", "%")
    if rates:
        gap, unit = (expected - direct) * (100 if spec["unit"] == "%" else 1), "bp"
    elif direct:
        gap, unit = (expected - direct) / abs(direct) * 100, "%"
    else:
        book.skip(key, CODE, "zero_denominator")
        return False
    # A re-read is the very same close, not a different venue's fixing.
    # Allow floating point conversions only, never a price or yield tolerance.
    if not isfinite(gap):
        book.skip(key, CODE, "invalid_observation")
        return False
    breach = None if isclose(expected, direct, rel_tol=1e-10, abs_tol=1e-10) else gap
    book.record(key, CODE, day, breach, unit, "publisher_difference")
    return True


def run(book, *, fetch=None):
    """Target 20 comparisons, including mismatches. A failed download never earns a pass."""
    reads, scored = _Reads(120, fetch), 0
    candidates = _candidates(book)[:MAX_ATTEMPTS]
    while candidates and scored < SAMPLE and monotonic() < reads.deadline:
        n = SAMPLE - scored
        batch, candidates = candidates[:n], candidates[n:]
        reads.load(url for _, _, url, _ in batch)
        for key, day, url, parse in batch:
            raw, reason = reads.files[url]
            if not raw:
                book.skip(key, CODE, reason or "publisher_unavailable")
                continue
            try:
                direct = parse(raw)
            except Exception:
                book.skip(key, CODE, "invalid_publisher_data")
                continue
            scored += _compare(book, key, day, direct)
